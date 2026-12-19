"""
WhatsApp Webhook Endpoints.

Two entry points:
- webhook        — direct mode: receives from Meta's WhatsApp Cloud API
- routed_webhook — routed mode: receives from our central WhatsApp Router

URL (direct): /api/method/whatsapp_gateway.api.webhook.webhook
URL (routed): /api/method/whatsapp_gateway.api.webhook.routed_webhook
"""

import hashlib
import hmac
import json

import frappe

from whatsapp_gateway.services import message_logger

# ── Direct mode (Meta → us) ──────────────────────────────────────────


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
def webhook():
    if frappe.request.method == "GET":
        return _handle_verification()
    elif frappe.request.method == "POST":
        return _handle_incoming()


def _handle_verification():
    mode = frappe.form_dict.get("hub.mode")
    token = frappe.form_dict.get("hub.verify_token")
    challenge = frappe.form_dict.get("hub.challenge")

    if mode != "subscribe":
        frappe.throw("Invalid mode", frappe.ValidationError)

    settings = frappe.get_single("WhatsApp Gateway Settings")
    if token != settings.verify_token:
        frappe.throw("Invalid verify token", frappe.AuthenticationError)

    frappe.response["type"] = "text"
    frappe.response["message"] = challenge
    return challenge


def _handle_incoming():
    signature_header = frappe.request.headers.get("X-Hub-Signature-256", "")
    raw_body = frappe.request.get_data(as_text=False)

    if not _verify_meta_signature(raw_body, signature_header):
        frappe.log_error(title="WhatsApp Invalid Signature", message=f"Header: {signature_header}")
        frappe.throw("Invalid signature", frappe.AuthenticationError)

    try:
        payload = json.loads(raw_body)
    except (json.JSONDecodeError, ValueError):
        frappe.throw("Invalid JSON", frappe.ValidationError)

    entries = payload.get("entry", [])
    for entry in entries:
        changes = entry.get("changes", [])
        for change in changes:
            value = change.get("value", {})

            statuses = value.get("statuses", [])
            for status in statuses:
                _handle_status_update(status)

            messages = value.get("messages", [])
            contacts = value.get("contacts", [])
            for message in messages:
                _process_message(message, contacts)

    return "OK"


# ── Routed mode (Router → us) ────────────────────────────────────────


@frappe.whitelist(allow_guest=True, methods=["POST"])
def routed_webhook():
    """Called by the WhatsApp Router with a forwarded message.

    Expected body: {"phone": str, "wa_name": str, "employee_name": str, "message": <meta msg obj>}
    Required headers: X-Router-Key, X-Router-Signature (HMAC-SHA256 of raw body)
    """
    settings = frappe.get_single("WhatsApp Gateway Settings")
    if getattr(settings, "router_mode", "direct") != "routed":
        frappe.local.response.http_status_code = 403
        return "Router mode not enabled"

    raw_body = frappe.request.get_data(as_text=False)

    api_key = frappe.request.headers.get("X-Router-Key", "")
    router_sig = frappe.request.headers.get("X-Router-Signature", "")

    expected_key = getattr(settings, "router_api_key", "") or ""
    if not expected_key or api_key != expected_key:
        frappe.local.response.http_status_code = 401
        return "Invalid key"

    router_secret = settings.get_password("router_api_secret") or ""
    if not router_secret:
        frappe.local.response.http_status_code = 500
        return "Router secret not configured"

    expected_sig = hmac.new(router_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_sig, router_sig or ""):
        frappe.local.response.http_status_code = 401
        return "Invalid signature"

    try:
        body = json.loads(raw_body)
    except (json.JSONDecodeError, ValueError):
        frappe.local.response.http_status_code = 400
        return "Invalid JSON"

    phone = body.get("phone")
    message = body.get("message") or {}
    wa_name = body.get("wa_name") or ""

    if not phone or not message:
        return "ok"

    message_id = message.get("id", "")
    message_type = message.get("type", "text")
    content = _extract_content(message, message_type)
    if content is None:
        return "ok"

    if isinstance(content, dict) and wa_name:
        content["profile"] = {"name": wa_name}

    if message_id and _is_duplicate(message_id):
        return "ok"
    if _is_rate_limited(phone):
        return "ok"

    frappe.enqueue(
        "whatsapp_gateway.services.conversation_manager.handle_message",
        queue="short",
        phone=phone,
        message_type=message_type,
        content=content,
        message_id=message_id,
        enqueue_after_commit=True,
    )
    return "ok"


# ── Shared helpers ───────────────────────────────────────────────────


def _process_message(message, contacts=None):
    try:
        phone = message.get("from", "")
        message_id = message.get("id", "")
        message_type = message.get("type", "text")

        content = _extract_content(message, message_type)
        if content is None:
            return

        if message_id and _is_duplicate(message_id):
            return

        if contacts:
            for c in contacts:
                if c.get("wa_id") == phone:
                    if isinstance(content, dict):
                        content["profile"] = c.get("profile", {})
                    break

        if _is_rate_limited(phone):
            return

        frappe.enqueue(
            "whatsapp_gateway.services.conversation_manager.handle_message",
            queue="short",
            phone=phone,
            message_type=message_type,
            content=content,
            message_id=message_id,
            enqueue_after_commit=True,
        )

    except Exception as e:
        frappe.log_error(
            title="WhatsApp Message Error",
            message=f"{json.dumps(message, default=str)}\n{e}",
        )


def _handle_status_update(status):
    try:
        wa_msg_id = status.get("id", "")
        new_status = status.get("status", "")
        status_map = {
            "sent": "sent",
            "delivered": "delivered",
            "read": "read",
            "failed": "failed",
        }
        mapped = status_map.get(new_status)
        if mapped and wa_msg_id:
            message_logger.update_status(wa_msg_id, mapped)
    except Exception:
        pass


def _extract_content(message, message_type):
    if message_type == "text":
        return message.get("text", {})
    elif message_type == "interactive":
        interactive = message.get("interactive", {})
        itype = interactive.get("type", "")
        if itype == "button_reply":
            return {"button_reply": interactive.get("button_reply", {})}
        elif itype == "list_reply":
            return {"list_reply": interactive.get("list_reply", {})}
        return interactive
    elif message_type == "audio":
        return message.get("audio", {})
    elif message_type == "image":
        return message.get("image", {})
    elif message_type == "document":
        return message.get("document", {})
    elif message_type == "location":
        return message.get("location", {})
    elif message_type == "reaction":
        return message.get("reaction", {})
    else:
        return {"body": f"[{message_type}]"}


def _verify_meta_signature(raw_body, signature_header):
    if not signature_header:
        return False

    settings = frappe.get_single("WhatsApp Gateway Settings")
    app_secret = settings.get_password("app_secret")

    if not app_secret:
        frappe.log_error(title="WhatsApp", message="App Secret not configured")
        return True  # Dev mode — allow

    if not signature_header.startswith("sha256="):
        return False

    expected_sig = signature_header[7:]
    computed = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed, expected_sig)


def _is_duplicate(message_id):
    cache_key = f"wa_dedup:{message_id}"
    if frappe.cache.get_value(cache_key):
        return True
    frappe.cache.set_value(cache_key, 1, expires_in_sec=300)
    return False


def _is_rate_limited(phone):
    settings = frappe.get_single("WhatsApp Gateway Settings")
    limit = settings.rate_limit_per_minute or 60
    cache_key = f"wa_rate:{phone}"
    count = frappe.cache.get_value(cache_key) or 0
    if count >= limit:
        return True
    frappe.cache.set_value(cache_key, count + 1, expires_in_sec=60)
    return False

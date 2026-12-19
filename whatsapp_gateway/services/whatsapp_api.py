"""
WhatsApp API service.

Supports two modes:
- direct: posts to Meta's Cloud API using this install's credentials
- routed: posts to the central WhatsApp Router (shared credentials)

Mode is picked per call from WhatsApp Gateway Settings.
"""

import hashlib
import hmac
import json
import os
import tempfile

import frappe
import requests

from whatsapp_gateway.services import message_logger

API_VERSION = "v21.0"
BASE_URL = f"https://graph.facebook.com/{API_VERSION}"


def _get_settings():
    return frappe.get_single("WhatsApp Gateway Settings")


def _is_routed():
    settings = _get_settings()
    return (getattr(settings, "router_mode", "direct") or "direct") == "routed"


# ── Direct-mode plumbing ─────────────────────────────────────────────


def _direct_headers():
    settings = _get_settings()
    return {
        "Authorization": f"Bearer {settings.get_password('access_token')}",
        "Content-Type": "application/json",
    }


def _send_direct(payload):
    settings = _get_settings()
    url = f"{BASE_URL}/{settings.phone_number_id}/messages"
    response = requests.post(url, json=payload, headers=_direct_headers(), timeout=30)
    if response.status_code != 200:
        frappe.log_error(
            title="WhatsApp API Error",
            message=f"Status: {response.status_code}\nBody: {response.text}",
        )
    response.raise_for_status()
    data = response.json()
    wa_msg_id = None
    msgs = data.get("messages", [])
    if msgs:
        wa_msg_id = msgs[0].get("id")
    return data, wa_msg_id


# ── Routed-mode plumbing ─────────────────────────────────────────────


def _router_cfg():
    settings = _get_settings()
    base = (getattr(settings, "router_url", "") or "").rstrip("/")
    key = getattr(settings, "router_api_key", "") or ""
    secret = settings.get_password("router_api_secret") or ""
    if not (base and key and secret):
        raise RuntimeError("Router mode enabled but router_url/api_key/api_secret are missing")
    return base, key, secret


def _send_via_router(msg_type, phone, content):
    base, key, secret = _router_cfg()
    body = json.dumps({"to": phone, "type": msg_type, "content": content}, ensure_ascii=False).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    url = f"{base}/api/method/whatsapp_router.api.send.send_message"
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "X-Client-Key": key,
        "X-Client-Signature": sig,
    }
    response = requests.post(url, data=body, headers=headers, timeout=30)
    if response.status_code != 200:
        frappe.log_error(
            title="WhatsApp Router Send Error",
            message=f"Status: {response.status_code}\nBody: {response.text}",
        )
    response.raise_for_status()
    data = response.json()
    return data, data.get("message_id")


# ── Public API: send_text_message ────────────────────────────────────


def send_text_message(phone, text, conversation_name=None):
    """Send a simple text message."""
    if _is_routed():
        data, wa_msg_id = _send_via_router("text", phone, {"body": text})
    else:
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
        data, wa_msg_id = _send_direct(payload)
    message_logger.log_outbound(
        phone=phone,
        message_type="text",
        content_text=text,
        conversation_name=conversation_name,
        wa_message_id=wa_msg_id,
    )
    return data


def send_interactive_buttons(phone, body_text, buttons, conversation_name=None):
    """Send interactive buttons (max 3)."""
    trimmed = buttons[:3]
    if _is_routed():
        content = {
            "body": body_text,
            "buttons": [{"id": str(b["id"]), "title": str(b["title"])[:20]} for b in trimmed],
        }
        data, wa_msg_id = _send_via_router("interactive_buttons", phone, content)
    else:
        action_buttons = [
            {
                "type": "reply",
                "reply": {"id": str(b["id"])[:256], "title": str(b["title"])[:20]},
            }
            for b in trimmed
        ]
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": body_text[:1024]},
                "action": {"buttons": action_buttons},
            },
        }
        data, wa_msg_id = _send_direct(payload)
    btn_labels = ", ".join(str(b["title"]) for b in trimmed)
    message_logger.log_outbound(
        phone=phone,
        message_type="interactive_button",
        content_text=f"{body_text}\n[Buttons: {btn_labels}]",
        conversation_name=conversation_name,
        wa_message_id=wa_msg_id,
    )
    return data


def send_reply_buttons(phone, context_message_id, body_text, buttons, conversation_name=None):
    """Send interactive buttons as a reply to a specific message. (Direct mode only.)"""
    if _is_routed():
        # Routed mode does not support quoted replies yet — fall back to plain buttons
        return send_interactive_buttons(phone, body_text, buttons, conversation_name)
    action_buttons = [
        {
            "type": "reply",
            "reply": {"id": str(b["id"])[:256], "title": str(b["title"])[:20]},
        }
        for b in buttons[:3]
    ]
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": phone,
        "type": "interactive",
        "context": {"message_id": context_message_id},
        "interactive": {
            "type": "button",
            "body": {"text": body_text[:1024]},
            "action": {"buttons": action_buttons},
        },
    }
    data, wa_msg_id = _send_direct(payload)
    btn_labels = ", ".join(str(b["title"]) for b in buttons[:3])
    message_logger.log_outbound(
        phone=phone,
        message_type="interactive_button",
        content_text=f"[Reply] {body_text}\n[Buttons: {btn_labels}]",
        conversation_name=conversation_name,
        wa_message_id=wa_msg_id,
    )
    return data


def send_interactive_list(phone, body_text, button_text, sections, conversation_name=None):
    """Send an interactive list message."""
    formatted_sections = []
    all_row_titles = []
    for section in sections:
        rows = []
        for row in section.get("rows", [])[:10]:
            rows.append(
                {
                    "id": str(row["id"])[:200],
                    "title": str(row["title"])[:24],
                    "description": str(row.get("description", ""))[:72],
                }
            )
            all_row_titles.append(row["title"])
        formatted_sections.append(
            {
                "title": str(section.get("title", ""))[:24],
                "rows": rows,
            }
        )

    if _is_routed():
        content = {
            "body": body_text,
            "button": str(button_text),
            "sections": formatted_sections,
        }
        data, wa_msg_id = _send_via_router("interactive_list", phone, content)
    else:
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone,
            "type": "interactive",
            "interactive": {
                "type": "list",
                "body": {"text": body_text[:1024]},
                "action": {
                    "button": str(button_text)[:20],
                    "sections": formatted_sections,
                },
            },
        }
        data, wa_msg_id = _send_direct(payload)

    list_labels = ", ".join(all_row_titles[:5])
    message_logger.log_outbound(
        phone=phone,
        message_type="interactive_list",
        content_text=f"{body_text}\n[List: {list_labels}...]",
        conversation_name=conversation_name,
        wa_message_id=wa_msg_id,
    )
    return data


def download_media(media_id):
    """Download a media file. Returns local file path."""
    if _is_routed():
        return _download_media_via_router(media_id)
    return _download_media_direct(media_id)


def _download_media_direct(media_id):
    headers = _direct_headers()
    url_resp = requests.get(f"{BASE_URL}/{media_id}", headers=headers, timeout=30)
    url_resp.raise_for_status()
    info = url_resp.json()
    media_url = info.get("url")
    mime_type = info.get("mime_type", "application/octet-stream")
    file_resp = requests.get(media_url, headers=headers, timeout=60)
    file_resp.raise_for_status()
    return _save_media(media_id, file_resp.content, mime_type)


def _download_media_via_router(media_id):
    import base64

    base, key, secret = _router_cfg()
    body = json.dumps({"media_id": media_id}).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    url = f"{base}/api/method/whatsapp_router.api.send.download_media"
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "X-Client-Key": key,
        "X-Client-Signature": sig,
    }
    r = requests.post(url, data=body, headers=headers, timeout=60)
    r.raise_for_status()
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"Router media download failed: {data.get('error')}")
    content = base64.b64decode(data["data_b64"])
    return _save_media(media_id, content, data.get("mime_type", "application/octet-stream"))


def _save_media(media_id, content_bytes, mime_type):
    ext_map = {
        "audio/ogg": ".ogg",
        "audio/mpeg": ".mp3",
        "audio/mp4": ".m4a",
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "application/pdf": ".pdf",
        "video/mp4": ".mp4",
    }
    ext = ext_map.get(mime_type, ".bin")
    temp_dir = os.path.join(tempfile.gettempdir(), "whatsapp_gateway")
    os.makedirs(temp_dir, exist_ok=True)
    file_path = os.path.join(temp_dir, f"{media_id}{ext}")
    with open(file_path, "wb") as f:
        f.write(content_bytes)
    return file_path


def mark_as_read(message_id):
    """Send read receipt."""
    try:
        if _is_routed():
            base, key, secret = _router_cfg()
            body = json.dumps({"message_id": message_id}).encode("utf-8")
            sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
            url = f"{base}/api/method/whatsapp_router.api.send.mark_read"
            headers = {
                "Content-Type": "application/json; charset=utf-8",
                "X-Client-Key": key,
                "X-Client-Signature": sig,
            }
            requests.post(url, data=body, headers=headers, timeout=10)
        else:
            settings = _get_settings()
            url = f"{BASE_URL}/{settings.phone_number_id}/messages"
            payload = {
                "messaging_product": "whatsapp",
                "status": "read",
                "message_id": message_id,
            }
            requests.post(url, json=payload, headers=_direct_headers(), timeout=10)
    except Exception:
        pass

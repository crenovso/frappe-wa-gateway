"""
Message Logger.
Creates a WhatsApp Message Log entry for every inbound and outbound message.
"""

import json

import frappe
from frappe.utils import now_datetime


def log_inbound(phone, message_type, content, wa_message_id=None, conversation_name=None):
    """Log an incoming message."""
    text = _extract_display_text(message_type, content)
    _create_log(
        direction="inbound",
        phone=phone,
        message_type=_normalize_type(message_type),
        content_text=text,
        content_json=content if isinstance(content, dict) else None,
        wa_message_id=wa_message_id,
        conversation=conversation_name,
        status="received",
    )


def log_outbound(
    phone,
    message_type,
    content_text,
    payload=None,
    conversation_name=None,
    wa_message_id=None,
):
    """Log an outgoing message."""
    _create_log(
        direction="outbound",
        phone=phone,
        message_type=message_type,
        content_text=content_text,
        content_json=payload,
        wa_message_id=wa_message_id,
        conversation=conversation_name,
        status="sent",
    )


def update_status(wa_message_id, status):
    """Update message status (delivered, read, failed)."""
    name = frappe.db.get_value("WhatsApp Message Log", {"wa_message_id": wa_message_id}, "name")
    if name:
        frappe.db.set_value("WhatsApp Message Log", name, "status", status, update_modified=False)


def _create_log(
    direction,
    phone,
    message_type,
    content_text,
    content_json=None,
    wa_message_id=None,
    conversation=None,
    status="sent",
):
    """Create a message log entry."""
    try:
        log = frappe.get_doc(
            {
                "doctype": "WhatsApp Message Log",
                "direction": direction,
                "phone_number": phone,
                "message_type": message_type,
                "content_text": (content_text or "")[:65535],
                "content_json": json.dumps(content_json, ensure_ascii=False, default=str) if content_json else None,
                "wa_message_id": wa_message_id,
                "conversation": conversation,
                "status": status,
                "timestamp": now_datetime(),
            }
        )
        log.flags.ignore_permissions = True
        log.insert()
        frappe.db.commit()
    except Exception as e:
        # Logging should never break the main flow
        frappe.log_error(title="Message Log Error", message=str(e))


def _normalize_type(message_type):
    """Normalize message type to our standard set."""
    type_map = {
        "text": "text",
        "interactive": "interactive_button",
        "audio": "audio",
        "image": "image",
        "document": "document",
        "location": "location",
        "sticker": "image",
        "video": "document",
    }
    return type_map.get(message_type, "text")


def _extract_display_text(message_type, content):
    """Extract human-readable text from message content."""
    if message_type == "text":
        if isinstance(content, dict):
            return content.get("body", "")
        return str(content)

    if message_type == "interactive":
        if isinstance(content, dict):
            br = content.get("button_reply", {})
            if br:
                return br.get("title", br.get("id", ""))
            lr = content.get("list_reply", {})
            if lr:
                return lr.get("title", lr.get("id", ""))
        return str(content)

    if message_type == "audio":
        return "[Voice Message 🎙️]"

    if message_type == "image":
        caption = content.get("caption", "") if isinstance(content, dict) else ""
        return f"[Image 📷] {caption}".strip()

    if message_type == "document":
        fname = content.get("filename", "") if isinstance(content, dict) else ""
        return f"[Document 📄] {fname}".strip()

    if message_type == "location":
        if isinstance(content, dict):
            lat = content.get("latitude", "")
            lng = content.get("longitude", "")
            return f"[Location 📍] {lat}, {lng}"
        return "[Location 📍]"

    return str(content) if content else ""

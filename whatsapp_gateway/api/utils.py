"""
API utilities for the Frappe frontend.
"""

import frappe

from whatsapp_gateway.services import auto_config


@frappe.whitelist()
def auto_generate_config(doctype_name):
    """Auto-generate WhatsApp field configs for a DocType. Called from client script."""
    frappe.only_for("System Manager")
    configs = auto_config.generate_field_configs(doctype_name)
    return configs


@frappe.whitelist()
def get_conversation_stats():
    """Get dashboard stats."""
    frappe.only_for("System Manager")

    total = frappe.db.count("WhatsApp Conversation")
    active = frappe.db.count("WhatsApp Conversation", {"status": "active"})
    completed = frappe.db.count("WhatsApp Conversation", {"status": "completed"})
    cancelled = frappe.db.count("WhatsApp Conversation", {"status": "cancelled"})
    expired = frappe.db.count("WhatsApp Conversation", {"status": "expired"})
    contacts = frappe.db.count("WhatsApp Contact")
    messages = frappe.db.count("WhatsApp Message Log")

    # Top DocTypes
    top_doctypes = frappe.db.sql(
        """
        SELECT target_doctype, COUNT(*) as count
        FROM `tabWhatsApp Conversation`
        WHERE target_doctype IS NOT NULL AND target_doctype != ''
        GROUP BY target_doctype
        ORDER BY count DESC
        LIMIT 5
    """,
        as_dict=True,
    )

    return {
        "total": total,
        "active": active,
        "completed": completed,
        "cancelled": cancelled,
        "expired": expired,
        "contacts": contacts,
        "messages": messages,
        "top_doctypes": top_doctypes,
    }


@frappe.whitelist()
def get_chat_messages(conversation_name):
    """Get messages for a conversation as chat format."""
    frappe.only_for("System Manager")
    messages = frappe.get_all(
        "WhatsApp Message Log",
        filters={"conversation": conversation_name},
        fields=[
            "direction",
            "content_text",
            "message_type",
            "timestamp",
            "status",
            "wa_message_id",
        ],
        order_by="timestamp asc",
        limit=500,
    )
    return messages


@frappe.whitelist()
def test_connection():
    """Test WhatsApp API connection."""
    frappe.only_for("System Manager")
    settings = frappe.get_single("WhatsApp Gateway Settings")

    import requests

    headers = {
        "Authorization": f"Bearer {settings.get_password('access_token')}",
        "Content-Type": "application/json",
    }
    url = f"https://graph.facebook.com/v21.0/{settings.phone_number_id}"

    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            return {
                "success": True,
                "phone": data.get("display_phone_number", ""),
                "name": data.get("verified_name", ""),
            }
        else:
            return {"success": False, "error": resp.text}
    except Exception as e:
        return {"success": False, "error": str(e)}

import json

import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime, time_diff_in_seconds


class WhatsAppConversation(Document):
    def before_save(self):
        if not self.started_at:
            self.started_at = now_datetime()
        if self.status in ("completed", "cancelled", "expired") and not self.completed_at:
            self.completed_at = now_datetime()
        if self.started_at and self.completed_at:
            self.duration_seconds = int(time_diff_in_seconds(self.completed_at, self.started_at))
        # Render chat HTML
        self.chat_html = self._render_chat()
        # Update contact name
        if self.phone_number and not self.contact_name:
            self.contact_name = frappe.db.get_value("WhatsApp Contact", self.phone_number, "wa_name") or ""

    def _render_chat(self):
        """Render conversation log as a chat-style HTML view."""
        messages = frappe.get_all(
            "WhatsApp Message Log",
            filters={"conversation": self.name},
            fields=["direction", "content_text", "message_type", "timestamp", "status"],
            order_by="timestamp asc",
            limit=200,
        )
        if not messages:
            # Fallback to conversation_log JSON
            try:
                log = json.loads(self.conversation_log or "[]")
            except (json.JSONDecodeError, TypeError):
                return "<p style='color:#888'>No messages yet</p>"
            messages = []
            for entry in log:
                messages.append(
                    frappe._dict(
                        {
                            "direction": "outbound" if entry.get("sender") == "bot" else "inbound",
                            "content_text": entry.get("message", ""),
                            "timestamp": entry.get("time", ""),
                            "status": "",
                            "message_type": "text",
                        }
                    )
                )

        if not messages:
            return "<p style='color:#888'>No messages yet</p>"

        html = [
            '<div style="background:#ECE5DD;padding:12px;border-radius:8px;max-height:500px;overflow-y:auto;font-family:sans-serif;">'
        ]
        for msg in messages:
            is_bot = msg.direction == "outbound"
            align = "left" if is_bot else "right"
            bg = "#FFFFFF" if is_bot else "#DCF8C6"
            margin = "margin-right:60px" if is_bot else "margin-left:60px"
            icon = "🤖" if is_bot else "👤"
            text = frappe.utils.escape_html(msg.content_text or f"[{msg.message_type}]")
            time_str = frappe.utils.format_datetime(msg.timestamp, "HH:mm") if msg.timestamp else ""
            status_icon = {
                "sent": "✓",
                "delivered": "✓✓",
                "read": '<span style="color:#53bdeb">✓✓</span>',
                "failed": "❌",
            }.get(msg.status, "")

            html.append(f"""<div style="text-align:{align};margin:4px 0;">
                <div style="display:inline-block;background:{bg};padding:6px 10px;border-radius:7px;max-width:80%;text-align:left;{margin};font-size:12px;box-shadow:0 1px 1px rgba(0,0,0,.1);">
                    <div style="white-space:pre-wrap;">{icon} {text}</div>
                    <div style="text-align:right;font-size:10px;color:#888;margin-top:2px;">{time_str} {status_icon}</div>
                </div>
            </div>""")
        html.append("</div>")
        return "\n".join(html)

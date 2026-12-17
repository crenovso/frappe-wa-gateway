app_name = "whatsapp_gateway"
app_title = "WhatsApp Gateway"
app_publisher = "Crenov Solution"
app_description = "Create Frappe/ERPNext records by sending WhatsApp messages (text + voice)."
app_email = "support@crenovso.com"
app_license = "AGPL-3.0-or-later"
app_icon = "octicon octicon-comment-discussion"
app_color = "#25D366"

# Scheduled Tasks
scheduler_events = {
    "hourly": [
        "whatsapp_gateway.services.conversation_manager.expire_stale_conversations"
    ],
    "daily": [
        "whatsapp_gateway.services.conversation_manager.cleanup_old_conversations"
    ],
}

# Document Events
doc_events = {
    "WhatsApp Conversation": {
        "on_update": "whatsapp_gateway.services.conversation_manager.on_conversation_update"
    }
}

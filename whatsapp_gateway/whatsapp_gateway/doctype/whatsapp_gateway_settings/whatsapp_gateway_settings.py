import frappe
from frappe.model.document import Document


class WhatsAppGatewaySettings(Document):
    def validate(self):
        if not self.verify_token:
            self.verify_token = frappe.generate_hash(length=20)
        if not self.conversation_timeout_hours:
            self.conversation_timeout_hours = 24
        if not self.max_retries_per_field:
            self.max_retries_per_field = 3
        if not self.rate_limit_per_minute:
            self.rate_limit_per_minute = 60

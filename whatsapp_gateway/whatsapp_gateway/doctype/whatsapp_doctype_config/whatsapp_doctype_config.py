import frappe
from frappe.model.document import Document


class WhatsAppDocTypeConfig(Document):
    def validate(self):
        self._validate_fields_exist()
        self._validate_field_order()

    def _validate_fields_exist(self):
        if not self.doctype_name:
            return
        meta = frappe.get_meta(self.doctype_name)
        valid_fields = {f.fieldname for f in meta.fields}
        for row in self.fields_config or []:
            if row.fieldname not in valid_fields:
                frappe.throw(f"Field '{row.fieldname}' does not exist in DocType '{self.doctype_name}'")

    def _validate_field_order(self):
        orders = [r.display_order for r in (self.fields_config or []) if not r.skip_field]
        if len(orders) != len(set(orders)):
            frappe.throw("Field display_order values must be unique")

    @frappe.whitelist()
    def auto_generate_fields(self):
        """Auto-generate field configs from the target DocType meta."""
        from whatsapp_gateway.services.auto_config import generate_field_configs

        if not self.doctype_name:
            frappe.throw("Please select a DocType first")
        configs = generate_field_configs(self.doctype_name)
        self.fields_config = []
        for cfg in configs:
            self.append("fields_config", cfg)
        # Auto-fill labels if empty
        if not self.label_ar:
            self.label_ar = _get_doctype_label_ar(self.doctype_name)
        if not self.label_en:
            self.label_en = self.doctype_name
        self.save()
        return len(configs)


def _get_doctype_label_ar(doctype_name):
    """Try to get Arabic translation of the DocType name."""
    # Check if translation exists
    translated = frappe._(doctype_name, lang="ar")
    if translated != doctype_name:
        return translated
    # Fallback: use English name
    return doctype_name

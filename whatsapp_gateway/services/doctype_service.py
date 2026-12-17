"""
DocType service.
Reads DocType metadata, fetches configs, creates records, expands defaults.
"""

import json
from datetime import datetime

import frappe
from frappe.utils import now_datetime, today


def get_available_doctypes(company=None):
    filters = {"enabled": 1}
    if company:
        filters["company"] = ["in", [company, "", None]]
    return frappe.get_all(
        "WhatsApp DocType Config",
        filters=filters,
        fields=["name", "doctype_name", "label_ar", "label_en", "company"],
    )


def get_doctype_config(doctype_name):
    config_name = frappe.db.get_value(
        "WhatsApp DocType Config",
        {"doctype_name": doctype_name, "enabled": 1},
        "name",
    )
    if not config_name:
        return None
    return frappe.get_doc("WhatsApp DocType Config", config_name)


def get_config_by_name(name):
    """Get a WhatsApp DocType Config by its record name."""
    if not name or not frappe.db.exists("WhatsApp DocType Config", name):
        return None
    return frappe.get_doc("WhatsApp DocType Config", name)


def get_fields_for_doctype(config):
    """Get ordered list of fields to ask (excluding skipped and auto-defaults)."""
    if isinstance(config, str):
        config = frappe.get_doc("WhatsApp DocType Config", config)
    fields = sorted(
        [f for f in config.fields_config if not f.skip_field],
        key=lambda f: f.display_order or 0,
    )
    # Fields with default values that aren't required → auto-fill, don't ask
    askable = []
    for f in fields:
        if f.default_value and not f.is_required:
            continue
        # If has default and is required: still ask but show default as hint
        askable.append(f)
    return askable


def get_default_fields(config, phone=None):
    """Get fields that have default values. Expands template variables."""
    if isinstance(config, str):
        config = frappe.get_doc("WhatsApp DocType Config", config)
    defaults = {}
    for f in config.fields_config:
        if f.default_value:
            defaults[f.fieldname] = _expand_default(f.default_value, phone)
    return defaults


def _expand_default(value, phone=None):
    """Expand template variables in default values."""
    replacements = {
        "{today}": str(today()),
        "{now}": str(now_datetime()),
        "{phone}": str(phone or ""),
        "{year}": str(datetime.now().year),
        "{month}": str(datetime.now().month),
    }
    for key, val in replacements.items():
        value = value.replace(key, val)
    return value


def get_field_meta(doctype, fieldname):
    meta = frappe.get_meta(doctype)
    for field in meta.fields:
        if field.fieldname == fieldname:
            return field
    return None


def get_common_link_values(doctype, search_term=None, filters=None, limit=10):
    """
    Get common/recent values for a Link field.
    Returns list of dicts: [{name, title}] where title is the display value.
    """
    try:
        meta = frappe.get_meta(doctype)
        title_field = meta.title_field or "name"
        fetch_fields = ["name"]
        if title_field != "name":
            fetch_fields.append(title_field)

        # Build search filters separately from link_filters to avoid conflicts
        search_filters = dict(filters) if filters else {}
        or_filters = {}

        if search_term:
            # If we have existing link_filters, we can't add name LIKE to the same dict
            # safely — use a combined approach
            search_filters["name"] = ["like", f"%{search_term}%"]
            if title_field != "name":
                or_filters = {title_field: ["like", f"%{search_term}%"]}

        results = frappe.get_list(
            doctype,
            filters=search_filters if search_filters else None,
            or_filters=or_filters if or_filters else None,
            fields=fetch_fields,
            order_by="modified desc",
            limit_page_length=limit,
        )

        output = []
        for r in results:
            title = r.get(title_field, r.name) if title_field != "name" else r.name
            output.append({"name": r.name, "title": title or r.name})
        return output
    except Exception:
        return []


def create_record(doctype, data, phone_number=None, company=None):
    """Create a new record in Frappe."""
    settings = frappe.get_single("WhatsApp Gateway Settings")

    # Clean data — sanitize all string values, strip HTML
    clean_data = {}
    for key, value in data.items():
        if isinstance(value, str):
            clean_data[key] = frappe.utils.strip_html_tags(frappe.utils.cstr(value)).strip()
        else:
            clean_data[key] = value

    # Auto-set company if the DocType has a company field
    resolved_company = company or (settings.default_company if hasattr(settings, "default_company") else None)
    if resolved_company and "company" not in clean_data:
        meta = frappe.get_meta(doctype)
        if meta.has_field("company"):
            clean_data["company"] = resolved_company

    doc_data = {"doctype": doctype}
    doc_data.update(clean_data)

    doc = frappe.get_doc(doc_data)

    # Use bot user if configured — with safe reset
    original_user = frappe.session.user
    try:
        if settings.bot_user:
            frappe.set_user(settings.bot_user)
            doc.insert()
        else:
            doc.flags.ignore_permissions = True
            doc.insert()
        frappe.db.commit()
    finally:
        if settings.bot_user:
            frappe.set_user(original_user)

    return doc.name


def get_record_display(doctype, record_name):
    """Get a human-readable display of the created record."""
    meta = frappe.get_meta(doctype)
    title_field = meta.title_field
    if title_field:
        title = frappe.db.get_value(doctype, record_name, title_field)
        return f"{record_name} ({title})" if title else record_name
    return record_name

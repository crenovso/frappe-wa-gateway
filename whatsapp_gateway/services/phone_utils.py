"""
Phone number utilities.
Normalization, access control, CRM lookup, contact management.
"""

import re

import frappe
from frappe.utils import now_datetime


def normalize_phone(phone):
    """Normalize a phone number. WhatsApp sends without + prefix."""
    if not phone:
        return ""
    phone = re.sub(r"[^\d+]", "", str(phone))
    phone = phone.lstrip("+")
    return phone


def check_access(phone):
    """Check if a phone is allowed to use the bot.
    Returns {allowed: bool, company: str|None, source: str}.
    """
    phone = normalize_phone(phone)
    settings = frappe.get_single("WhatsApp Gateway Settings")
    access_mode = getattr(settings, "access_mode", "open") or "open"
    default_company = getattr(settings, "default_company", None)

    if access_mode == "open":
        company = detect_company_from_crm(phone) or default_company
        return {"allowed": True, "company": company, "source": "open"}

    if access_mode == "crm_only":
        crm_result = detect_company_from_crm(phone)
        if crm_result is not None:
            return {
                "allowed": True,
                "company": crm_result or default_company,
                "source": "crm",
            }
        if frappe.db.exists("WhatsApp Contact", phone):
            wa = frappe.get_doc("WhatsApp Contact", phone)
            if not wa.is_blocked:
                return {
                    "allowed": True,
                    "company": wa.company or default_company,
                    "source": "wa_contact",
                }
        return {"allowed": False, "company": None, "source": "not_in_crm"}

    if access_mode == "whitelist":
        if _is_whitelisted(phone, settings):
            company = detect_company_from_crm(phone) or default_company
            return {"allowed": True, "company": company, "source": "whitelist"}
        return {"allowed": False, "company": None, "source": "not_whitelisted"}

    return {"allowed": True, "company": default_company, "source": "unknown_mode"}


def detect_company_from_crm(phone):
    """Search Lead/Contact by phone. Returns company str if found, None if not."""
    phone = normalize_phone(phone)
    if not phone:
        return None

    suffix = phone[-10:] if len(phone) > 10 else phone
    like_pattern = f"%{suffix}"

    try:
        for field in ("mobile_no", "phone"):
            lead = frappe.db.get_value(
                "Lead",
                {field: ["like", like_pattern]},
                ["name", "company"],
                as_dict=True,
            )
            if lead:
                return lead.company or ""
    except Exception:
        pass

    try:
        for field in ("mobile_no", "phone"):
            contact_name = frappe.db.get_value(
                "Contact",
                {field: ["like", like_pattern]},
                "name",
            )
            if contact_name:
                link = frappe.db.get_value(
                    "Dynamic Link",
                    {
                        "parent": contact_name,
                        "parenttype": "Contact",
                        "link_doctype": "Customer",
                    },
                    "link_name",
                )
                if link:
                    return frappe.db.get_value("Customer", link, "default_company") or ""
                return ""
    except Exception:
        pass

    return None


def is_whitelisted(phone):
    """Check if a phone number is in the whitelist (if enabled)."""
    settings = frappe.get_single("WhatsApp Gateway Settings")
    if not settings.enable_phone_whitelist:
        return True
    return _is_whitelisted(phone, settings)


def _is_whitelisted(phone, settings):
    whitelist_text = settings.phone_whitelist or ""
    allowed = {normalize_phone(n.strip()) for n in whitelist_text.split("\n") if n.strip()}
    return normalize_phone(phone) in allowed


def is_blocked(phone):
    """Check if a phone number is blocked."""
    phone = normalize_phone(phone)
    return frappe.db.get_value("WhatsApp Contact", phone, "is_blocked") or False


def get_or_create_contact(phone, wa_name=None, company=None):
    """Get or create a WhatsApp Contact record."""
    phone = normalize_phone(phone)
    if not phone:
        return None

    if frappe.db.exists("WhatsApp Contact", phone):
        contact = frappe.get_doc("WhatsApp Contact", phone)
        contact.last_active = now_datetime()
        if wa_name and not contact.wa_name:
            contact.wa_name = wa_name
        if company and not contact.company:
            contact.company = company
        contact.flags.ignore_permissions = True
        contact.save(ignore_version=True)
        frappe.db.commit()
        return contact
    else:
        contact = frappe.get_doc(
            {
                "doctype": "WhatsApp Contact",
                "phone_number": phone,
                "wa_name": wa_name or "",
                "company": company or "",
                "last_active": now_datetime(),
                "total_conversations": 0,
                "total_records_created": 0,
            }
        )
        contact.flags.ignore_permissions = True
        contact.insert()
        frappe.db.commit()
        return contact


def increment_contact_stat(phone, field):
    """Increment a counter on the contact record."""
    phone = normalize_phone(phone)
    if frappe.db.exists("WhatsApp Contact", phone):
        frappe.db.set_value(
            "WhatsApp Contact",
            phone,
            field,
            (frappe.db.get_value("WhatsApp Contact", phone, field) or 0) + 1,
            update_modified=False,
        )

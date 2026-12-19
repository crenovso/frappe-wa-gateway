"""
Smart message parser.
Extracts entities from free-text WhatsApp messages for auto-filling CRM fields.
"""

import re

# ── Field name mappings (WhatsApp context → common DocType fields) ────

PHONE_FIELDS = {"mobile_no", "phone", "contact_no", "mobile", "cell"}
NAME_FIELDS = {
    "lead_name",
    "customer_name",
    "patient_name",
    "first_name",
    "full_name",
    "employee_name",
    "lead_owner_name",
}
LAST_NAME_FIELDS = {
    "last_name",
}
EMAIL_FIELDS = {"email_id", "email_address", "email"}
COMPANY_FIELDS = {"company_name", "organization"}
NOTES_FIELDS = {"notes", "description", "remarks", "message", "subject", "content"}


def build_auto_fill(wa_name=None, phone=None, text=None):
    """Build a dict of auto-fillable field values from WhatsApp context.

    Returns a flat dict keyed by common Frappe fieldnames.
    Only includes fields where we have a value.
    """
    result = {}

    if wa_name:
        for fn in NAME_FIELDS:
            result[fn] = wa_name
        parts = wa_name.split()
        if len(parts) > 1:
            for fn in LAST_NAME_FIELDS:
                result[fn] = parts[-1]

    if phone:
        for fn in PHONE_FIELDS:
            result[fn] = phone

    if text:
        email = extract_email(text)
        if email:
            for fn in EMAIL_FIELDS:
                result[fn] = email

        company = extract_company(text)
        if company:
            for fn in COMPANY_FIELDS:
                result[fn] = company

        for fn in NOTES_FIELDS:
            result[fn] = text

    return result


def match_auto_fill(auto_fill, config_fields):
    """Match auto-fill values to actual configured field names.

    Args:
        auto_fill: dict from build_auto_fill()
        config_fields: list of WhatsApp Field Config rows

    Returns dict keyed by actual fieldname from the config.
    """
    matched = {}
    for field in config_fields:
        fn = field.fieldname
        if auto_fill.get(fn):
            matched[fn] = auto_fill[fn]
    return matched


# ── Entity extractors ────────────────────────────────────────────────


def extract_email(text):
    if not text:
        return None
    match = re.search(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", text)
    return match.group(0) if match else None


def extract_company(text):
    if not text:
        return None
    patterns = [
        r"(?:من\s+)?شركة\s+(.+?)(?:\s*[,،.\n]|\s+(?:و|عايز|عاوز|محتاج|بخصوص|انا|أنا)|\s*$)",
        r"(?:from|at|in|with)\s+(?:company\s+)?([A-Za-z][A-Za-z\s&.\-]+?)(?:\s*[,.\n]|\s+(?:and|want|need|looking|interested|I)|\s*$)",
        r"company[\s:]+([A-Za-z][A-Za-z\s&.\-]+?)(?:\s*[,.\n]|\s*$)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            company = match.group(1).strip().rstrip(".,،")
            if 1 < len(company) < 100:
                return company
    return None

"""
Setup API.
Auto-creates WhatsApp DocType Config for all supported CRM/ERP doctypes.
Supports both Frappe CRM and ERPNext — auto-detects what's installed.

Usage:
    bench --site <site> execute whatsapp_gateway.api.setup.auto_setup_all
    frappe.call({method: "whatsapp_gateway.api.setup.auto_setup_all"})
"""

import frappe

from whatsapp_gateway.services.auto_config import generate_field_configs

# ── DocType registry ─────────────────────────────────────────────────
# Each group tries doctypes in order; only the first existing one is used.
# This lets the same codebase work on Frappe CRM and ERPNext sites.

_REGISTRY = [
    {
        "key": "lead",
        "doctypes": ["CRM Lead", "Lead"],
        "label_ar": "عميل محتمل",
        "label_en": "Lead",
        "greeting_ar": "📝 هنسجل بيانات عميل محتمل جديد\nمحتاج منك شوية معلومات",
        "greeting_en": "📝 Let's register a new lead\nJust a few quick questions",
        "completion_ar": "✅ تم تسجيل العميل المحتمل بنجاح!\n📋 رقم التسجيل: {record_name}\nهنتواصل معاه في أقرب وقت 🤝",
        "completion_en": "✅ Lead registered!\n📋 Reference: {record_name}\nWe'll follow up soon 🤝",
        "source_value": "WhatsApp",
    },
    {
        "key": "deal",
        "doctypes": ["CRM Deal", "Opportunity"],
        "label_ar": "صفقة",
        "label_en": "Deal",
        "greeting_ar": "📊 هنسجل صفقة جديدة\nمحتاج منك تفاصيل الصفقة",
        "greeting_en": "📊 Let's create a new deal\nTell me the deal details",
        "completion_ar": "✅ تم تسجيل الصفقة!\n📋 {record_name}",
        "completion_en": "✅ Deal created!\n📋 {record_name}",
    },
    {
        "key": "contact",
        "doctypes": ["Contact"],
        "label_ar": "جهة اتصال",
        "label_en": "Contact",
        "greeting_ar": "📇 هنسجل جهة اتصال جديدة\nمحتاج منك البيانات الأساسية",
        "greeting_en": "📇 Let's add a new contact\nJust the basic info",
        "completion_ar": "✅ تم تسجيل جهة الاتصال!\n📋 {record_name}",
        "completion_en": "✅ Contact saved!\n📋 {record_name}",
    },
    {
        "key": "organization",
        "doctypes": ["CRM Organization"],
        "label_ar": "شركة / مؤسسة",
        "label_en": "Organization",
        "greeting_ar": "🏢 هنسجل شركة أو مؤسسة جديدة",
        "greeting_en": "🏢 Let's register a new organization",
        "completion_ar": "✅ تم تسجيل الشركة!\n📋 {record_name}",
        "completion_en": "✅ Organization registered!\n📋 {record_name}",
    },
    {
        "key": "customer",
        "doctypes": ["Customer"],
        "label_ar": "عميل",
        "label_en": "Customer",
        "greeting_ar": "🏢 هنسجل عميل جديد\nمحتاج منك بيانات العميل",
        "greeting_en": "🏢 Let's register a new customer",
        "completion_ar": "✅ تم تسجيل العميل!\n📋 {record_name}",
        "completion_en": "✅ Customer registered!\n📋 {record_name}",
    },
    {
        "key": "supplier",
        "doctypes": ["Supplier"],
        "label_ar": "مورد",
        "label_en": "Supplier",
        "greeting_ar": "📦 هنسجل مورد جديد",
        "greeting_en": "📦 Let's register a new supplier",
        "completion_ar": "✅ تم تسجيل المورد!\n📋 {record_name}",
        "completion_en": "✅ Supplier registered!\n📋 {record_name}",
    },
    {
        "key": "task",
        "doctypes": ["CRM Task", "Task", "ToDo"],
        "label_ar": "مهمة",
        "label_en": "Task",
        "greeting_ar": "📋 هنسجل مهمة جديدة",
        "greeting_en": "📋 Let's create a new task",
        "completion_ar": "✅ تم إنشاء المهمة!\n📋 {record_name}",
        "completion_en": "✅ Task created!\n📋 {record_name}",
    },
    {
        "key": "note",
        "doctypes": ["CRM Note", "Note"],
        "label_ar": "ملاحظة",
        "label_en": "Note",
        "greeting_ar": "📝 هنسجل ملاحظة",
        "greeting_en": "📝 Let's add a note",
        "completion_ar": "✅ تم حفظ الملاحظة!\n📋 {record_name}",
        "completion_en": "✅ Note saved!\n📋 {record_name}",
    },
    {
        "key": "issue",
        "doctypes": ["HD Ticket", "Issue"],
        "label_ar": "تذكرة دعم",
        "label_en": "Support Ticket",
        "greeting_ar": "🎫 هنسجل تذكرة دعم جديدة\nوصّفلي المشكلة",
        "greeting_en": "🎫 Let's log a support ticket\nDescribe the issue",
        "completion_ar": "✅ تم تسجيل التذكرة!\n📋 {record_name}\nفريق الدعم هيتواصل معاك",
        "completion_en": "✅ Ticket created!\n📋 {record_name}\nSupport will follow up",
    },
    {
        "key": "project",
        "doctypes": ["Project"],
        "label_ar": "مشروع",
        "label_en": "Project",
        "greeting_ar": "📁 هنسجل مشروع جديد",
        "greeting_en": "📁 Let's create a new project",
        "completion_ar": "✅ تم إنشاء المشروع!\n📋 {record_name}",
        "completion_en": "✅ Project created!\n📋 {record_name}",
    },
    {
        "key": "appointment",
        "doctypes": ["Appointment"],
        "label_ar": "موعد",
        "label_en": "Appointment",
        "greeting_ar": "📅 هنحجز موعد جديد",
        "greeting_en": "📅 Let's schedule an appointment",
        "completion_ar": "✅ تم حجز الموعد!\n📋 {record_name}",
        "completion_en": "✅ Appointment scheduled!\n📋 {record_name}",
    },
    {
        "key": "call_log",
        "doctypes": ["CRM Call Log", "Call Log"],
        "label_ar": "سجل مكالمة",
        "label_en": "Call Log",
        "greeting_ar": "📞 هنسجل مكالمة",
        "greeting_en": "📞 Let's log a call",
        "completion_ar": "✅ تم تسجيل المكالمة!\n📋 {record_name}",
        "completion_en": "✅ Call logged!\n📋 {record_name}",
    },
]


# ── Source doctype mapping ───────────────────────────────────────────
_SOURCE_DOCTYPES = {
    "CRM Lead": "CRM Lead Source",
    "Lead": "Lead Source",
}


# ── Public API ───────────────────────────────────────────────────────


@frappe.whitelist()
def auto_setup_all(company=None):
    """Setup configs for ALL available CRM/ERP doctypes on this site."""
    results = {}
    for group in _REGISTRY:
        try:
            result = _setup_group(group, company)
            if result:
                results[result["doctype"]] = result
        except Exception as e:
            results[group["key"]] = {"error": str(e)}
    return results


@frappe.whitelist()
def auto_setup_lead(company=None):
    """Setup config for Lead (CRM Lead or Lead)."""
    group = _get_group("lead")
    return _setup_group(group, company) if group else None


@frappe.whitelist()
def auto_setup_deal(company=None):
    """Setup config for Deal (CRM Deal or Opportunity)."""
    group = _get_group("deal")
    return _setup_group(group, company) if group else None


@frappe.whitelist()
def auto_setup_issue(company=None):
    """Setup config for Issue / Support Ticket."""
    group = _get_group("issue")
    return _setup_group(group, company) if group else None


# ── Core logic ───────────────────────────────────────────────────────


def _get_group(key):
    for g in _REGISTRY:
        if g["key"] == key:
            return g
    return None


def _setup_group(group, company=None):
    """Try each doctype in a group until one exists, then set it up."""
    for doctype_name in group["doctypes"]:
        if not frappe.db.exists("DocType", doctype_name):
            continue

        existing = frappe.db.get_value(
            "WhatsApp DocType Config",
            {"doctype_name": doctype_name, "company": company or ""},
            "name",
        )
        if existing:
            return {
                "doctype": doctype_name,
                "config": existing,
                "status": "already_exists",
            }

        source_value = group.get("source_value")
        if source_value and doctype_name in _SOURCE_DOCTYPES:
            _ensure_lead_source(source_value, doctype_name)

        configs = generate_field_configs(doctype_name)

        if source_value:
            for cfg in configs:
                if cfg["fieldname"] == "source":
                    cfg["default_value"] = source_value
                    cfg["skip_field"] = 1

        doc = frappe.get_doc(
            {
                "doctype": "WhatsApp DocType Config",
                "doctype_name": doctype_name,
                "enabled": 1,
                "company": company or "",
                "label_ar": group["label_ar"],
                "label_en": group["label_en"],
                "greeting_message_ar": group.get("greeting_ar", ""),
                "greeting_message_en": group.get("greeting_en", ""),
                "completion_message_ar": group.get("completion_ar", ""),
                "completion_message_en": group.get("completion_en", ""),
            }
        )

        for cfg in configs:
            doc.append("fields_config", cfg)

        doc.flags.ignore_permissions = True
        doc.insert()
        frappe.db.commit()

        return {
            "doctype": doctype_name,
            "config": doc.name,
            "status": "created",
            "fields": len(configs),
        }

    return None


def _ensure_lead_source(name, doctype_name="Lead"):
    """Create a Lead Source record if it doesn't exist."""
    source_doctype = _SOURCE_DOCTYPES.get(doctype_name)
    if not source_doctype or not frappe.db.exists("DocType", source_doctype):
        return
    if frappe.db.exists(source_doctype, name):
        return
    try:
        doc = frappe.get_doc({"doctype": source_doctype, "source_name": name})
        doc.flags.ignore_permissions = True
        doc.insert()
        frappe.db.commit()
    except Exception:
        pass

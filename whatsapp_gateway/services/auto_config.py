"""
Auto Config Generator.
Automatically generates WhatsApp field configurations from any DocType meta.
Generates smart Arabic and English questions for each field.
"""

import frappe

# ── Field types we SKIP (layout, system, hidden, internal) ────────────
SKIP_FIELDTYPES = {
    "Section Break",
    "Column Break",
    "Tab Break",
    "HTML",
    "HTML Editor",
    "Heading",
    "Button",
    "Fold",
    "Table",
    "Table MultiSelect",
    "Geolocation",
    "Barcode",
    "Signature",
    "Color",
    "Read Only",
    "Image",
    "Code",
}

# Fields that are auto-managed by Frappe — never ask
SKIP_FIELDNAMES = {
    "name",
    "owner",
    "creation",
    "modified",
    "modified_by",
    "docstatus",
    "idx",
    "parent",
    "parentfield",
    "parenttype",
    "amended_from",
    "naming_series",
    "company",
    "letter_head",
    "select_print_heading",
    "language",
    "status",
    "cost_center",
    "currency",
    "conversion_rate",
    "price_list",
    "selling_price_list",
    "buying_price_list",
    "set_warehouse",
}

# ── Smart Arabic question templates by fieldtype ──────────────────────
# {label} gets replaced with the field's translated label
QUESTION_TEMPLATES_AR = {
    "Data": "إيه {label}؟",
    "Small Text": "اكتب {label}",
    "Text": "اكتب {label}",
    "Long Text": "اكتب {label} (تقدر تبعت رسالة صوتية 🎙️)",
    "Text Editor": "اكتب {label}",
    "Int": "أدخل {label} (رقم)",
    "Float": "أدخل {label} (رقم)",
    "Currency": "أدخل المبلغ: {label}",
    "Percent": "أدخل النسبة: {label} (من 0 لـ 100)",
    "Check": "هل {label}؟",
    "Select": "اختار {label}",
    "Link": "اختار {label}",
    "Date": "أدخل تاريخ {label}",
    "Datetime": "أدخل تاريخ ووقت {label}",
    "Time": "أدخل وقت {label}",
    "Phone": "أدخل رقم التليفون: {label}",
    "Attach": "ابعت ملف {label} 📎",
    "Attach Image": "ابعت صورة {label} 📷",
    "Rating": "أدخل تقييم {label} (من 1 لـ 5)",
    "Duration": "أدخل المدة: {label}",
    "Password": "أدخل {label}",
    "Dynamic Link": "اكتب {label}",
}

QUESTION_TEMPLATES_EN = {
    "Data": "What is the {label}?",
    "Small Text": "Enter the {label}",
    "Text": "Enter the {label}",
    "Long Text": "Enter the {label} (you can send a voice message 🎙️)",
    "Text Editor": "Enter the {label}",
    "Int": "Enter {label} (number)",
    "Float": "Enter {label} (number)",
    "Currency": "Enter the amount for {label}",
    "Percent": "Enter percentage for {label} (0-100)",
    "Check": "Is {label}?",
    "Select": "Choose {label}",
    "Link": "Choose {label}",
    "Date": "Enter date for {label}",
    "Datetime": "Enter date and time for {label}",
    "Time": "Enter time for {label}",
    "Phone": "Enter phone number: {label}",
    "Attach": "Send a file for {label} 📎",
    "Attach Image": "Send an image for {label} 📷",
    "Rating": "Rate {label} (1-5)",
    "Duration": "Enter duration for {label}",
    "Password": "Enter {label}",
    "Dynamic Link": "Enter {label}",
}

# ── Common Frappe field label → Arabic translations ───────────────────
COMMON_LABELS_AR = {
    "first_name": "الاسم الأول",
    "last_name": "اسم العائلة",
    "full_name": "الاسم بالكامل",
    "customer_name": "اسم العميل",
    "customer": "العميل",
    "supplier": "المورد",
    "supplier_name": "اسم المورد",
    "patient": "المريض",
    "patient_name": "اسم المريض",
    "employee": "الموظف",
    "employee_name": "اسم الموظف",
    "email_address": "البريد الإلكتروني",
    "email": "الإيميل",
    "mobile_no": "رقم الموبايل",
    "phone": "رقم التليفون",
    "contact_no": "رقم التواصل",
    "date_of_birth": "تاريخ الميلاد",
    "dob": "تاريخ الميلاد",
    "gender": "النوع (ذكر/أنثى)",
    "blood_group": "فصيلة الدم",
    "nationality": "الجنسية",
    "address": "العنوان",
    "city": "المدينة",
    "state": "المحافظة",
    "country": "البلد",
    "description": "الوصف",
    "remarks": "ملاحظات",
    "notes": "ملاحظات",
    "subject": "الموضوع",
    "title": "العنوان",
    "posting_date": "تاريخ الترحيل",
    "transaction_date": "تاريخ المعاملة",
    "due_date": "تاريخ الاستحقاق",
    "start_date": "تاريخ البداية",
    "end_date": "تاريخ النهاية",
    "priority": "الأولوية",
    "type": "النوع",
    "category": "الفئة",
    "department": "القسم",
    "branch": "الفرع",
    "project": "المشروع",
    "cost_center": "مركز التكلفة",
    "item": "الصنف",
    "item_name": "اسم الصنف",
    "item_code": "كود الصنف",
    "qty": "الكمية",
    "quantity": "الكمية",
    "rate": "السعر",
    "amount": "المبلغ",
    "total": "الإجمالي",
    "grand_total": "الإجمالي الكلي",
    "currency": "العملة",
    "reference": "المرجع",
    "source": "المصدر",
    "status": "الحالة",
    "complaint": "الشكوى",
    "symptoms": "الأعراض",
    "diagnosis": "التشخيص",
    "medical_department": "القسم الطبي",
    "referred_to": "تم التحويل إلى",
    "age": "العمر",
    "weight": "الوزن",
    "height": "الطول",
    "territory": "المنطقة",
    "lead_name": "اسم العميل المحتمل",
    "company_name": "اسم الشركة",
    "designation": "المسمى الوظيفي",
    "industry": "القطاع",
    "website": "الموقع الإلكتروني",
    "image": "الصورة",
    "photo": "الصورة",
    "content": "المحتوى",
    "message": "الرسالة",
    "reason": "السبب",
    "expected_delivery_date": "تاريخ التسليم المتوقع",
    "delivery_date": "تاريخ التسليم",
}

# ── Common fieldname → English labels (nicer than auto-splitting) ─────
COMMON_LABELS_EN = {
    "mobile_no": "Mobile Number",
    "email_address": "Email Address",
    "dob": "Date of Birth",
    "qty": "Quantity",
    "grand_total": "Grand Total",
}

# ── Default values for auto-fill ──────────────────────────────────────
AUTO_DEFAULTS = {
    "posting_date": "{today}",
    "transaction_date": "{today}",
}


def generate_field_configs(doctype_name):
    """
    Auto-generate WhatsApp field configurations from a DocType's meta.
    Returns a list of dicts ready to be appended to the fields_config table.
    """
    meta = frappe.get_meta(doctype_name)
    configs = []

    # Collect all data fields, prioritizing required ones first
    data_fields = [
        f
        for f in meta.fields
        if f.fieldtype not in SKIP_FIELDTYPES
        and f.fieldname not in SKIP_FIELDNAMES
        and not f.hidden
        and not f.fieldname.startswith("_")
        and not f.fieldname.startswith("amended_")
    ]

    # Sort: required first, then by field position
    required_fields = [f for f in data_fields if f.reqd]
    optional_fields = [f for f in data_fields if not f.reqd and _is_useful_field(f)]

    all_fields = required_fields + optional_fields

    for order, field in enumerate(all_fields, start=1):
        label_ar = _get_arabic_label(field)
        label_en = _get_english_label(field)
        question_ar = _generate_question(field, label_ar, "ar")
        question_en = _generate_question(field, label_en, "en")

        config = {
            "fieldname": field.fieldname,
            "fieldtype_display": field.fieldtype,
            "label_ar": question_ar,
            "label_en": question_en,
            "display_order": order,
            "is_required": 1 if field.reqd else 0,
            "skip_field": 0,
            "default_value": AUTO_DEFAULTS.get(field.fieldname, ""),
            "hint_ar": _get_hint_ar(field),
            "hint_en": _get_hint_en(field),
        }

        # For optional fields that are less important, mark as skip
        if not field.reqd and not _is_important_field(field):
            config["skip_field"] = 1

        configs.append(config)

    return configs


def _is_useful_field(field):
    """Determine if a non-required field is still useful to collect."""
    # Important optional fields
    important_types = {"Link", "Select", "Date", "Phone"}
    if field.fieldtype in important_types:
        return True
    # Fields with common important names
    important_names = {
        "email",
        "email_address",
        "mobile_no",
        "phone",
        "contact_no",
        "description",
        "remarks",
        "notes",
        "address",
        "city",
        "priority",
        "source",
        "gender",
    }
    return field.fieldname in important_names


def _is_important_field(field):
    """Higher bar — only truly important optional fields stay unskipped."""
    names = {
        "email",
        "email_address",
        "mobile_no",
        "phone",
        "description",
        "priority",
        "gender",
        "source",
    }
    return field.fieldname in names or field.fieldtype in {"Link", "Select"}


def _get_arabic_label(field):
    """Get the best Arabic label for a field."""
    # 1. Check our dictionary
    if field.fieldname in COMMON_LABELS_AR:
        return COMMON_LABELS_AR[field.fieldname]
    # 2. Try Frappe translation (field.label can be None)
    label = field.label or field.fieldname
    translated = frappe._(label, lang="ar")
    if translated and translated != label:
        return translated
    # 3. Fallback: use English label or fieldname
    return label


def _get_english_label(field):
    """Get the best English label."""
    if field.fieldname in COMMON_LABELS_EN:
        return COMMON_LABELS_EN[field.fieldname]
    return field.label or field.fieldname


def _generate_question(field, label, lang):
    """Generate a natural question for a field."""
    templates = QUESTION_TEMPLATES_AR if lang == "ar" else QUESTION_TEMPLATES_EN
    template = templates.get(field.fieldtype, templates.get("Data", "{label}?"))
    return template.format(label=label)


def _get_hint_ar(field):
    """Generate an Arabic hint based on field type."""
    if field.fieldtype == "Date":
        return "مثال: 2024-01-15 أو اكتب النهارده أو بكره"
    if field.fieldtype == "Phone":
        return "مثال: 01012345678"
    if field.fieldtype == "Int":
        return "أدخل رقم صحيح فقط"
    if field.fieldtype == "Currency":
        return "أدخل المبلغ بالأرقام فقط"
    if field.fieldtype in ("Text", "Long Text", "Small Text"):
        return "تقدر تبعت رسالة صوتية بدل الكتابة 🎙️"
    if field.fieldtype == "Select" and field.options:
        opts = [o for o in (field.options or "").split("\n") if o.strip()][:5]
        if opts:
            return "الخيارات: " + " / ".join(opts)
    return ""


def _get_hint_en(field):
    """Generate an English hint based on field type."""
    if field.fieldtype == "Date":
        return "e.g. 2024-01-15 or type today/tomorrow"
    if field.fieldtype == "Phone":
        return "e.g. +201012345678"
    if field.fieldtype == "Int":
        return "Enter a whole number"
    if field.fieldtype == "Currency":
        return "Enter amount (numbers only)"
    if field.fieldtype in ("Text", "Long Text", "Small Text"):
        return "You can send a voice message instead 🎙️"
    if field.fieldtype == "Select" and field.options:
        opts = [o for o in (field.options or "").split("\n") if o.strip()][:5]
        if opts:
            return "Options: " + " / ".join(opts)
    return ""

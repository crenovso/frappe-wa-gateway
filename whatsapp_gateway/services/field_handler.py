"""
Field handler.
Maps Frappe field types to WhatsApp question formats and validates answers.
Supports: Data, Int, Float, Currency, Percent, Select, Link, Check, Date,
           Datetime, Time, Phone, Rating, Duration, Attach, Attach Image,
           Small Text, Text, Long Text, Text Editor, Dynamic Link, Password.
"""

import contextlib
import json
import re
from datetime import datetime, timedelta

import frappe

from whatsapp_gateway.services import doctype_service, whatsapp_api

# ── Ask questions ─────────────────────────────────────────────────────


def ask_field_question(phone, config_row, doctype_name, language, conversation_name=None):
    """Send the appropriate WhatsApp message to ask the user for a field value."""
    field_meta = doctype_service.get_field_meta(doctype_name, config_row.fieldname)
    label = _get_label(config_row, language)
    hint = _get_hint(config_row, language)

    question = label
    if hint:
        question = f"{label}\n💡 {hint}"

    if not field_meta:
        whatsapp_api.send_text_message(phone, question, conversation_name)
        return

    ft = field_meta.fieldtype

    if ft == "Select":
        _ask_select(phone, label, field_meta, language, conversation_name)
    elif ft == "Link":
        _ask_link(phone, label, field_meta, config_row, language, conversation_name)
    elif ft == "Check":
        _ask_check(phone, label, language, conversation_name)
    elif ft in ("Int", "Float", "Currency", "Percent"):
        whatsapp_api.send_text_message(phone, question, conversation_name)
    elif ft == "Rating":
        buttons = [
            {"id": "1", "title": "⭐"},
            {"id": "3", "title": "⭐⭐⭐"},
            {"id": "5", "title": "⭐⭐⭐⭐⭐"},
        ]
        whatsapp_api.send_interactive_buttons(phone, label, buttons, conversation_name)
    elif ft in ("Date", "Datetime", "Time") or ft == "Phone":
        whatsapp_api.send_text_message(phone, question, conversation_name)
    elif ft in ("Attach", "Attach Image"):
        icon = "📷" if ft == "Attach Image" else "📎"
        whatsapp_api.send_text_message(
            phone,
            f"{label}\n{icon} {_t(language, 'ابعت الملف', 'Send the file')}",
            conversation_name,
        )
    elif ft == "Duration":
        whatsapp_api.send_text_message(phone, question, conversation_name)
    else:
        voice_hint = _t(language, "🎙️ تقدر تبعت رسالة صوتية", "🎙️ You can send a voice message")
        whatsapp_api.send_text_message(phone, f"{question}\n{voice_hint}", conversation_name)


def _ask_select(phone, label, field_meta, language, conv):
    options = [o.strip() for o in (field_meta.options or "").split("\n") if o.strip()]
    if not options:
        whatsapp_api.send_text_message(phone, label, conv)
        return
    if len(options) <= 3:
        buttons = [{"id": opt, "title": opt[:20]} for opt in options]
        whatsapp_api.send_interactive_buttons(phone, label, buttons, conv)
    else:
        rows = [{"id": opt, "title": opt[:24]} for opt in options[:10]]
        sections = [{"title": _t(language, "الخيارات", "Options"), "rows": rows}]
        whatsapp_api.send_interactive_list(phone, label, _t(language, "اختار", "Choose"), sections, conv)


def _ask_link(phone, label, field_meta, config_row, language, conv):
    # Parse optional filters
    link_filters = None
    if config_row.link_filters_json:
        with contextlib.suppress(json.JSONDecodeError, TypeError):
            link_filters = json.loads(config_row.link_filters_json)

    values = doctype_service.get_common_link_values(field_meta.options, filters=link_filters, limit=9)
    if values:
        rows = []
        for v in values:
            display = v["title"] if v["title"] != v["name"] else v["name"]
            rows.append(
                {
                    "id": v["name"],
                    "title": display[:24],
                    "description": v["name"][:72] if display != v["name"] else "",
                }
            )
        other_label = _t(language, "أخرى (اكتب)", "Other (type)")
        rows.append({"id": "__other__", "title": other_label[:24]})
        sections = [{"title": field_meta.options[:24], "rows": rows}]
        whatsapp_api.send_interactive_list(phone, label, _t(language, "اختار", "Choose"), sections, conv)
    else:
        whatsapp_api.send_text_message(phone, f"{label}\n💡 {_t(language, 'اكتب القيمة', 'Type the value')}", conv)


def _ask_check(phone, label, language, conv):
    buttons = [
        {"id": "1", "title": _t(language, "نعم ✅", "Yes ✅")},
        {"id": "0", "title": _t(language, "لا ❌", "No ❌")},
    ]
    whatsapp_api.send_interactive_buttons(phone, label, buttons, conv)


# ── Validate answers ──────────────────────────────────────────────────


def validate_answer(doctype_name, config_row, answer, language):
    """
    Validate a user's answer. Returns (is_valid, cleaned_value, error_or_options).
    error_or_options: None | str | dict(type=options, matches=[]) | dict(type=reask_text, message=str)
    """
    field_meta = doctype_service.get_field_meta(doctype_name, config_row.fieldname)
    if not field_meta:
        return True, answer, None

    ft = field_meta.fieldtype
    answer = str(answer).strip() if answer else ""

    # ── Check ──
    if ft == "Check":
        lower = answer.lower()
        if lower in ("1", "نعم", "yes", "true", "صح", "اه", "أيوه", "ايوه"):
            return True, 1, None
        if lower in ("0", "لا", "no", "false", "غلط"):
            return True, 0, None
        return False, None, _t(language, "اختار نعم أو لا", "Choose Yes or No")

    # ── Int ──
    if ft == "Int":
        try:
            return True, int(float(answer)), None
        except (ValueError, TypeError):
            return False, None, _t(language, "أدخل رقم صحيح", "Enter a valid integer")

    # ── Float / Currency / Percent ──
    if ft in ("Float", "Currency", "Percent"):
        # Remove common currency symbols and commas
        cleaned = re.sub(r"[,$€£¥٫،]", "", answer)
        try:
            val = float(cleaned)
            if ft == "Percent" and (val < 0 or val > 100):
                return (
                    False,
                    None,
                    _t(language, "أدخل نسبة من 0 لـ 100", "Enter a percentage 0-100"),
                )
            return True, val, None
        except (ValueError, TypeError):
            return False, None, _t(language, "أدخل رقم صحيح", "Enter a valid number")

    # ── Rating ──
    if ft == "Rating":
        try:
            val = float(answer)
            if 0 <= val <= 5:
                return True, val / 5.0, None  # Frappe stores rating as 0-1
        except (ValueError, TypeError):
            pass
        return (
            False,
            None,
            _t(language, "أدخل تقييم من 1 لـ 5", "Enter a rating from 1 to 5"),
        )

    # ── Select ──
    if ft == "Select":
        options = [o.strip() for o in (field_meta.options or "").split("\n") if o.strip()]
        if answer in options:
            return True, answer, None
        for opt in options:
            if opt.lower() == answer.lower():
                return True, opt, None
        return (
            False,
            None,
            _t(language, "اختار من القيم المتاحة", "Choose from the available options"),
        )

    # ── Link ──
    if ft == "Link":
        linked_dt = field_meta.options
        if answer == "__other__":
            return (
                False,
                None,
                {
                    "type": "reask_text",
                    "message": _t(language, "اكتب القيمة", "Type the value"),
                },
            )
        if frappe.db.exists(linked_dt, answer):
            return True, answer, None
        # Parse optional filters from config
        link_filters = None
        if config_row.link_filters_json:
            with contextlib.suppress(json.JSONDecodeError, TypeError):
                link_filters = json.loads(config_row.link_filters_json)
        matches = doctype_service.get_common_link_values(linked_dt, search_term=answer, filters=link_filters, limit=5)
        if len(matches) == 1:
            return True, matches[0]["name"], None
        if matches:
            # Return names for the options display
            match_names = [m["name"] for m in matches]
            return False, None, {"type": "options", "matches": match_names}
        return (
            False,
            None,
            _t(language, "مش لاقي القيمة دي، حاول تاني", "Value not found, try again"),
        )

    # ── Date ──
    if ft == "Date":
        parsed = _parse_date(answer)
        if parsed:
            return True, parsed, None
        return (
            False,
            None,
            _t(
                language,
                "أدخل تاريخ صحيح (مثال: 2024-01-15 أو النهارده)",
                "Enter a valid date (e.g. 2024-01-15 or today)",
            ),
        )

    # ── Datetime ──
    if ft == "Datetime":
        parsed = _parse_datetime(answer)
        if parsed:
            return True, parsed, None
        return (
            False,
            None,
            _t(
                language,
                "أدخل تاريخ ووقت (مثال: 2024-01-15 14:30)",
                "Enter date and time (e.g. 2024-01-15 14:30)",
            ),
        )

    # ── Time ──
    if ft == "Time":
        parsed = _parse_time(answer)
        if parsed:
            return True, parsed, None
        return (
            False,
            None,
            _t(
                language,
                "أدخل وقت صحيح (مثال: 14:30 أو 2:30 PM)",
                "Enter a valid time (e.g. 14:30 or 2:30 PM)",
            ),
        )

    # ── Phone ──
    if ft == "Phone":
        cleaned = re.sub(r"[^\d+\-\s()]", "", answer).strip()
        if len(re.sub(r"\D", "", cleaned)) >= 7:
            return True, cleaned, None
        return (
            False,
            None,
            _t(language, "أدخل رقم تليفون صحيح", "Enter a valid phone number"),
        )

    # ── Duration ──
    if ft == "Duration":
        parsed = _parse_duration(answer)
        if parsed is not None:
            return True, parsed, None
        return (
            False,
            None,
            _t(
                language,
                "أدخل المدة (مثال: 1:30 أو 90 دقيقة)",
                "Enter duration (e.g. 1:30 or 90 minutes)",
            ),
        )

    # ── Attach / Attach Image ──
    if ft in ("Attach", "Attach Image"):
        if answer:
            return True, answer, None
        return False, None, _t(language, "ابعت صورة أو ملف", "Send an image or file")

    # ── Custom regex ──
    if config_row.validation_regex and not re.match(config_row.validation_regex, answer):
        err = config_row.validation_message_ar if language == "ar" else config_row.validation_message_en
        return False, None, err or _t(language, "القيمة مش صحيحة", "Invalid value")

    # ── Required check ──
    if config_row.is_required and not answer:
        return False, None, _t(language, "الحقل ده مطلوب", "This field is required")

    return True, answer, None


def send_validation_error(phone, error, doctype_name, config_row, language, conversation_name=None):
    """Send the appropriate error message."""
    if isinstance(error, dict):
        if error.get("type") == "options":
            matches = error["matches"]
            msg = _t(language, "هل تقصد واحد من دول؟", "Did you mean one of these?")
            if len(matches) <= 3:
                buttons = [{"id": m, "title": m[:20]} for m in matches]
                whatsapp_api.send_interactive_buttons(phone, msg, buttons, conversation_name)
            else:
                rows = [{"id": m, "title": m[:24]} for m in matches[:10]]
                sections = [{"title": _t(language, "نتائج", "Results"), "rows": rows}]
                whatsapp_api.send_interactive_list(
                    phone,
                    msg,
                    _t(language, "اختار", "Choose"),
                    sections,
                    conversation_name,
                )
        elif error.get("type") == "reask_text":
            whatsapp_api.send_text_message(phone, error["message"], conversation_name)
    else:
        whatsapp_api.send_text_message(phone, f"⚠️ {error}", conversation_name)


# ── Helpers ───────────────────────────────────────────────────────────


def _get_label(config_row, language):
    if language == "ar":
        return config_row.label_ar or config_row.label_en or config_row.fieldname
    return config_row.label_en or config_row.label_ar or config_row.fieldname


def _get_hint(config_row, language):
    if language == "ar":
        return config_row.hint_ar or ""
    return config_row.hint_en or ""


def _t(language, ar_text, en_text):
    return ar_text if language == "ar" else en_text


def _parse_date(text):
    text = text.strip().lower()
    today_d = datetime.now().date()
    keywords = {
        "النهارده": today_d,
        "اليوم": today_d,
        "today": today_d,
        "بكره": today_d + timedelta(days=1),
        "بكرة": today_d + timedelta(days=1),
        "غدا": today_d + timedelta(days=1),
        "غداً": today_d + timedelta(days=1),
        "tomorrow": today_d + timedelta(days=1),
        "أمس": today_d - timedelta(days=1),
        "امبارح": today_d - timedelta(days=1),
        "yesterday": today_d - timedelta(days=1),
    }
    if text in keywords:
        return str(keywords[text])
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%m/%d/%Y", "%d.%m.%Y"):
        try:
            return str(datetime.strptime(text, fmt).date())
        except ValueError:
            continue
    return None


def _parse_datetime(text):
    text = text.strip()
    for fmt in (
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%d-%m-%Y %H:%M",
        "%d/%m/%Y %H:%M",
    ):
        try:
            return str(datetime.strptime(text, fmt))
        except ValueError:
            continue
    # Try date only → midnight
    d = _parse_date(text)
    if d:
        return f"{d} 00:00:00"
    return None


def _parse_time(text):
    text = text.strip().upper()
    # Handle AM/PM
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p", "%I %p"):
        try:
            return datetime.strptime(text, fmt).strftime("%H:%M:%S")
        except ValueError:
            continue
    return None


def _parse_duration(text):
    """Parse duration text to seconds."""
    text = text.strip().lower()
    # Format: HH:MM or H:MM
    m = re.match(r"^(\d+):(\d+)$", text)
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60
    # Format: N minutes / N hours
    m = re.match(r"^(\d+)\s*(دقيقة|دقائق|minutes?|mins?|m)$", text)
    if m:
        return int(m.group(1)) * 60
    m = re.match(r"^(\d+)\s*(ساعة|ساعات|hours?|hrs?|h)$", text)
    if m:
        return int(m.group(1)) * 3600
    # Plain number → minutes
    try:
        return int(float(text)) * 60
    except (ValueError, TypeError):
        return None

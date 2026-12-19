"""
Conversation Manager.
Complete state machine with message logging, contact management,
retry limits, attachment handling, and status tracking.

Flow: START → DOCTYPE_SELECTION → COLLECTING_FIELDS → CONFIRMATION → COMPLETED
"""

import contextlib
import json
import time

import frappe
from frappe.utils import add_to_date, now_datetime

from whatsapp_gateway.services import (
    attachment_handler,
    doctype_service,
    field_handler,
    message_logger,
    phone_utils,
    smart_parser,
    voice_handler,
    whatsapp_api,
)

# ── Special commands ──────────────────────────────────────────────────

CANCEL_COMMANDS = {"إلغاء", "الغاء", "cancel", "stop", "الغي"}
BACK_COMMANDS = {"رجوع", "back", "ارجع"}
START_COMMANDS = {
    "بداية",
    "start",
    "ابدأ",
    "menu",
    "ابدا",
    "hi",
    "hello",
    "مرحبا",
    "السلام عليكم",
}
HELP_COMMANDS = {"مساعدة", "help", "؟", "?"}
SKIP_COMMANDS = {"تخطي", "skip", "تجاوز", "اتخطى", "تخطى"}
EDIT_PATTERN_AR = "تعديل"
EDIT_PATTERN_EN = "edit"


# ── Main entry point ──────────────────────────────────────────────────


def handle_message(phone, message_type, content, message_id=None):
    """Main handler — called by webhook for every incoming message."""
    phone = phone_utils.normalize_phone(phone)

    lock_key = f"wa_lock:{phone}"
    max_wait = 30
    waited = 0
    while frappe.cache.get_value(lock_key) and waited < max_wait:
        time.sleep(0.5)
        waited += 0.5
    frappe.cache.set_value(lock_key, 1, expires_in_sec=60)

    try:
        _process_message_locked(phone, message_type, content, message_id)
    except Exception as e:
        frappe.log_error(
            title="WhatsApp Message Handler Error",
            message=f"Phone: {phone}\nType: {message_type}\nError: {e!s}\n\n{frappe.get_traceback()}",
        )
        with contextlib.suppress(Exception):
            whatsapp_api.send_text_message(
                phone,
                "⚠️ حدث خطأ، يرجى المحاولة مرة أخرى\n⚠️ An error occurred, please try again",
            )
    finally:
        frappe.cache.delete_value(lock_key)


def _process_message_locked(phone, message_type, content, message_id):
    """Actual message processing — runs under a per-phone lock."""
    if message_id:
        whatsapp_api.mark_as_read(message_id)

    wa_name = _extract_wa_name(content)
    contact = phone_utils.get_or_create_contact(phone, wa_name)

    # Check blocked
    if contact and contact.is_blocked:
        return

    # Access control — verify this phone is allowed
    access = phone_utils.check_access(phone)
    if not access["allowed"]:
        settings = frappe.get_single("WhatsApp Gateway Settings")
        lang = settings.default_language or "ar"
        msg_ar = getattr(settings, "unknown_number_message_ar", "") or "عذراً، رقمك مش مسجل في السيستم."
        msg_en = getattr(settings, "unknown_number_message_en", "") or "Sorry, your number is not registered."
        whatsapp_api.send_text_message(phone, msg_ar if lang == "ar" else msg_en)
        return

    detected_company = access.get("company")
    if detected_company and contact and not contact.company:
        frappe.db.set_value(
            "WhatsApp Contact",
            phone,
            "company",
            detected_company,
            update_modified=False,
        )

    settings = frappe.get_single("WhatsApp Gateway Settings")

    conversation = _get_active_conversation(phone)
    conv_name = conversation.name if conversation else None

    message_logger.log_inbound(
        phone=phone,
        message_type=message_type,
        content=content,
        wa_message_id=message_id,
        conversation_name=conv_name,
    )

    # ── Handle voice messages ──
    conv_lang = conversation.language if conversation else None
    if message_type == "audio":
        if not settings.enable_voice:
            _send(
                phone,
                conv_name,
                conv_lang,
                "⚠️ الرسائل الصوتية مش متاحة، ابعت رسالة نصية",
                "⚠️ Voice messages are not enabled, please type your message",
            )
            return
        media_id = content.get("id") if isinstance(content, dict) else content
        try:
            text = voice_handler.handle_voice_message(media_id)
            if not text:
                _send(
                    phone,
                    conv_name,
                    conv_lang,
                    "🎙️ لم أتمكن من فهم الرسالة الصوتية، حاول مرة أخرى",
                    "🎙️ Could not understand the voice message, please try again",
                )
                return
            _send(phone, conv_name, conv_lang, f'🎙️ سمعت: "{text}"', f'🎙️ I heard: "{text}"')
            content = text
            message_type = "text"
        except Exception as e:
            frappe.log_error(title="Voice Transcription Error", message=str(e))
            _send(
                phone,
                conv_name,
                conv_lang,
                "⚠️ حصل مشكلة في تحويل الصوت، ابعت رسالة نصية",
                "⚠️ Error transcribing voice, please send a text message",
            )
            return

    # ── Handle image/document (for Attach fields) ──
    if message_type in ("image", "document") and conversation and conversation.state == "COLLECTING_FIELDS":
        media_id = content.get("id") if isinstance(content, dict) else None
        if media_id:
            file_url = attachment_handler.save_media_to_frappe(media_id, filename_prefix="wa")
            if file_url:
                content = file_url
                message_type = "text"

    text_content = _extract_text(message_type, content)

    # ── Special commands ──
    text_lower = (text_content or "").strip().lower()

    if text_lower in CANCEL_COMMANDS:
        _handle_cancel(phone)
        return
    if text_lower in START_COMMANDS:
        _handle_start(phone)
        return
    if text_lower in HELP_COMMANDS:
        _handle_help(phone, conversation)
        return
    if text_lower in BACK_COMMANDS and conversation and conversation.state == "COLLECTING_FIELDS":
        _handle_back(conversation)
        return
    if text_lower in SKIP_COMMANDS and conversation and conversation.state == "COLLECTING_FIELDS":
        _handle_skip(conversation)
        return
    if conversation and conversation.state == "AWAITING_CONFIRMATION":
        edit_field = _check_edit_command(text_lower, conversation)
        if edit_field is not None:
            _handle_edit_field(conversation, edit_field)
            return

    # ── Route by state ──
    if not conversation:
        _start_new_conversation(phone, text_content, company=detected_company)
        return

    state = conversation.state

    if state == "AWAITING_DOCTYPE_SELECTION":
        _handle_doctype_selection(conversation, text_content, message_type, content)
    elif state == "COLLECTING_FIELDS":
        _handle_field_answer(conversation, text_content, message_type, content)
    elif state == "AWAITING_CONFIRMATION":
        _handle_confirmation(conversation, text_content, message_type, content)
    else:
        _start_new_conversation(phone, text_content, company=detected_company)


# ── State handlers ────────────────────────────────────────────────────


def _start_new_conversation(phone, text_content=None, company=None):
    """Send welcome message and DocType list — or auto-capture if enabled."""
    settings = frappe.get_single("WhatsApp Gateway Settings")
    lang = _detect_language(text_content) if text_content else settings.default_language
    contact = phone_utils.get_or_create_contact(phone, company=company)

    if contact and contact.language:
        lang = contact.language

    wa_name = contact.wa_name if contact else ""

    # ── Auto-capture mode ──
    if getattr(settings, "enable_auto_capture", False):
        config_name = getattr(settings, "auto_capture_config", None)
        if config_name:
            captured = _try_auto_capture(
                phone,
                text_content,
                config_name,
                wa_name,
                lang,
                company,
                settings,
            )
            if captured:
                return

    # ── Normal flow ──
    contact_company = company or (contact.company if contact else None)
    available = doctype_service.get_available_doctypes(company=contact_company)
    if not available:
        whatsapp_api.send_text_message(
            phone,
            _t(
                lang,
                "عذراً، لا توجد نماذج متاحة حالياً",
                "Sorry, no forms are available right now",
            ),
        )
        return

    # ── Single-form auto-select ──
    if len(available) == 1 and getattr(settings, "single_form_auto_select", True):
        _auto_start_form(phone, available[0].name, text_content, wa_name, lang, company, settings)
        return

    # ── Show form menu ──
    conv = _create_conversation(phone, wa_name, lang)
    phone_utils.increment_contact_stat(phone, "total_conversations")

    welcome = settings.welcome_message_ar if lang == "ar" else settings.welcome_message_en
    rows = []
    for dt in available:
        label = dt.label_ar if lang == "ar" else dt.label_en
        label = label or dt.doctype_name
        rows.append({"id": dt.name, "title": label[:24], "description": dt.doctype_name[:72]})

    sections = [{"title": _t(lang, "النماذج المتاحة", "Available Forms"), "rows": rows}]
    whatsapp_api.send_interactive_list(phone, welcome, _t(lang, "اختار", "Choose"), sections, conv.name)
    _log(conv, "bot", f"Welcome sent ({len(available)} forms)")


def _create_conversation(phone, wa_name, lang):
    """Create a new WhatsApp Conversation record."""
    conv = frappe.get_doc(
        {
            "doctype": "WhatsApp Conversation",
            "phone_number": phone,
            "contact_name": wa_name,
            "status": "active",
            "state": "AWAITING_DOCTYPE_SELECTION",
            "language": lang,
            "collected_data": json.dumps({}),
            "conversation_log": json.dumps([]),
            "started_at": now_datetime(),
        }
    )
    conv.flags.ignore_permissions = True
    conv.insert()
    frappe.db.commit()
    return conv


def _compute_auto_fill(config, phone, wa_name, text_content, settings):
    """Compute auto-fill values from WhatsApp context + message parsing."""
    defaults = doctype_service.get_default_fields(config, phone)

    if not getattr(settings, "auto_fill_from_whatsapp", True):
        return defaults

    auto_values = smart_parser.build_auto_fill(
        wa_name=wa_name,
        phone=phone,
        text=text_content,
    )
    fields = doctype_service.get_fields_for_doctype(config)
    matched = smart_parser.match_auto_fill(auto_values, fields)

    merged = dict(defaults)
    merged.update(matched)
    return merged


def _try_auto_capture(phone, text_content, config_name, wa_name, lang, company, settings):
    """Try auto-capture: create a record immediately if all required fields can be filled.

    Returns True if handled (record created or guided flow started with pre-fill).
    """
    config = doctype_service.get_config_by_name(config_name)
    if not config or not config.enabled:
        return False

    # Don't auto-capture again if we recently created a record for this phone
    recent_cutoff = add_to_date(now_datetime(), hours=-24)
    recent = frappe.db.get_value(
        "WhatsApp Conversation",
        {
            "phone_number": phone,
            "status": "completed",
            "config_name": config_name,
            "completed_at": [">", recent_cutoff],
        },
        "name",
    )
    if recent:
        return False

    collected = _compute_auto_fill(config, phone, wa_name, text_content, settings)
    fields = doctype_service.get_fields_for_doctype(config)
    required = [f for f in fields if f.is_required]
    all_filled = all(f.fieldname in collected and collected[f.fieldname] for f in required)

    if all_filled:
        return _instant_create(phone, config, collected, lang, company, text_content, settings)

    # Not all required fields filled — start guided flow with pre-fill
    _auto_start_form(phone, config_name, text_content, wa_name, lang, company, settings)
    return True


def _instant_create(phone, config, collected, lang, company, text_content, settings):
    """Create a record immediately (all required fields are filled)."""
    conv = _create_conversation(phone, "", lang)
    conv.target_doctype = config.doctype_name
    conv.config_name = config.name
    conv.company = company or ""
    conv.state = "COMPLETED"
    conv.status = "completed"
    conv.collected_data = json.dumps(collected, ensure_ascii=False, default=str)
    conv.completed_at = now_datetime()

    phone_utils.increment_contact_stat(phone, "total_conversations")
    _log(conv, "system", f"Auto-capture: {config.doctype_name}")
    if text_content:
        _log(conv, "user", text_content)

    try:
        record_name = doctype_service.create_record(
            config.doctype_name,
            collected,
            phone,
            company=company,
        )
        conv.created_record_doctype = config.doctype_name
        conv.created_record = record_name
        conv.flags.ignore_permissions = True
        conv.save()
        frappe.db.commit()

        phone_utils.increment_contact_stat(phone, "total_records_created")

        completion = config.completion_message_ar if lang == "ar" else config.completion_message_en
        if completion:
            completion = completion.replace("{record_name}", str(record_name)).replace("{record_id}", str(record_name))
        else:
            dt_label = config.label_ar if lang == "ar" else config.label_en or config.doctype_name
            completion = _t(
                lang,
                f"✅ تم تسجيل بياناتك تلقائياً كـ {dt_label}\n📋 {record_name}",
                f"✅ Auto-registered as {dt_label}\n📋 {record_name}",
            )

        whatsapp_api.send_text_message(phone, completion, conv.name)
        whatsapp_api.send_text_message(
            phone,
            _t(
                lang,
                "ابعت أي رسالة لو عايز تضيف معلومات أكتر أو تعمل حاجة تانية 👋",
                "Send any message to add more details or do something else 👋",
            ),
            conv.name,
        )
        _log(conv, "bot", f"Auto-created: {record_name}")
        return True

    except Exception as e:
        frappe.log_error(title="WhatsApp Auto-Capture Error", message=str(e))
        conv.status = "error"
        conv.flags.ignore_permissions = True
        conv.save()
        frappe.db.commit()
        return False


def _auto_start_form(phone, config_name, text_content, wa_name, lang, company, settings):
    """Start a form directly (skipping the menu), with auto-filled data."""
    config = doctype_service.get_config_by_name(config_name)
    if not config or not config.enabled:
        return

    fields = doctype_service.get_fields_for_doctype(config)
    if not fields:
        return

    collected = _compute_auto_fill(config, phone, wa_name, text_content, settings)
    config_company = config.company if hasattr(config, "company") else None

    conv = _create_conversation(phone, wa_name, lang)
    conv.target_doctype = config.doctype_name
    conv.config_name = config.name
    conv.company = config_company or company or ""
    conv.current_field_index = 0
    conv.retry_count = 0
    conv.state = "COLLECTING_FIELDS"
    conv.collected_data = json.dumps(collected, ensure_ascii=False, default=str)
    conv.flags.ignore_permissions = True
    conv.save()
    frappe.db.commit()

    phone_utils.increment_contact_stat(phone, "total_conversations")

    dt_label = config.label_ar if lang == "ar" else config.label_en or config.doctype_name
    greeting = (config.greeting_message_ar if lang == "ar" else config.greeting_message_en) or ""
    if greeting:
        greeting = greeting.replace("{doctype_label}", dt_label)
    else:
        unfilled = sum(1 for f in fields if f.fieldname not in collected)
        greeting = _t(
            lang,
            f"أهلاً! 📝 {dt_label}\nمحتاج منك {unfilled} معلومة بس",
            f"Hi! 📝 {dt_label}\nJust {unfilled} questions to fill",
        )

    whatsapp_api.send_text_message(phone, greeting, conv.name)
    _log(
        conv,
        "system",
        f"Auto-started: {config.doctype_name} (pre-filled {len(collected)} fields)",
    )
    _ask_current_field(conv, config)


def _handle_doctype_selection(conversation, text_content, message_type, content):
    phone = conversation.phone_number
    lang = conversation.language

    selected = text_content
    if message_type == "interactive":
        selected = _extract_interactive_id(content)

    if not selected:
        whatsapp_api.send_text_message(
            phone,
            _t(lang, "اختار من القائمة من فضلك", "Please choose from the list"),
            conversation.name,
        )
        return

    # Try by config name first, then by doctype_name for backward compat
    config = doctype_service.get_config_by_name(selected)
    if not config:
        config = doctype_service.get_doctype_config(selected)
    if not config:
        whatsapp_api.send_text_message(
            phone,
            _t(
                lang,
                "النموذج ده مش متاح، اختار من القائمة",
                "This form is not available",
            ),
            conversation.name,
        )
        return

    fields = doctype_service.get_fields_for_doctype(config)
    if not fields:
        whatsapp_api.send_text_message(
            phone,
            _t(
                lang,
                "النموذج ده مفيهوش حقول مضبوطة",
                "This form has no configured fields",
            ),
            conversation.name,
        )
        return

    settings = frappe.get_single("WhatsApp Gateway Settings")
    wa_name = conversation.contact_name or ""
    collected = _compute_auto_fill(config, phone, wa_name, None, settings)
    config_company = config.company if hasattr(config, "company") else None

    conversation.target_doctype = config.doctype_name
    conversation.config_name = config.name
    conversation.company = config_company or ""
    conversation.current_field_index = 0
    conversation.retry_count = 0
    conversation.state = "COLLECTING_FIELDS"
    conversation.collected_data = json.dumps(collected, ensure_ascii=False, default=str)
    conversation.flags.ignore_permissions = True
    conversation.save()
    frappe.db.commit()

    _log(conversation, "user", f"Selected: {config.doctype_name} (config: {config.name})")

    dt_label = config.label_ar if lang == "ar" else config.label_en or config.doctype_name
    greeting = (config.greeting_message_ar if lang == "ar" else config.greeting_message_en) or ""
    if greeting:
        greeting = greeting.replace("{doctype_label}", dt_label)
    else:
        greeting = _t(
            lang,
            f"تمام! هنملي نموذج: {dt_label} 📝\nعدد الأسئلة: {len(fields)}",
            f"Great! Let's fill in: {dt_label} 📝\nQuestions: {len(fields)}",
        )

    whatsapp_api.send_text_message(phone, greeting, conversation.name)
    _ask_current_field(conversation, config)


def _handle_field_answer(conversation, text_content, message_type, content):
    phone = conversation.phone_number
    lang = conversation.language
    doctype_name = conversation.target_doctype
    settings = frappe.get_single("WhatsApp Gateway Settings")

    config = _get_config(conversation)
    if not config:
        whatsapp_api.send_text_message(
            phone,
            _t(
                lang,
                "⚠️ النموذج مش متاح، ابعت 'بداية' لاختيار نموذج تاني",
                "⚠️ Form no longer available, send 'start' to choose another",
            ),
            conversation.name,
        )
        conversation.status = "error"
        conversation.flags.ignore_permissions = True
        conversation.save()
        frappe.db.commit()
        return

    fields = doctype_service.get_fields_for_doctype(config)

    idx = conversation.current_field_index or 0
    if idx >= len(fields):
        _show_summary(conversation, config)
        return

    current_field = fields[idx]

    answer = text_content
    if message_type == "interactive":
        answer = _extract_interactive_id(content) or text_content

    if not answer and current_field.is_required:
        field_handler.ask_field_question(phone, current_field, doctype_name, lang, conversation.name)
        return

    if not answer and not current_field.is_required:
        _advance_field(conversation, config, fields, idx, None)
        return

    is_valid, cleaned, error = field_handler.validate_answer(doctype_name, current_field, answer, lang)

    if not is_valid:
        _log(conversation, "user", f"Invalid: {current_field.fieldname} = {answer}")

        is_edit_mode = (conversation.retry_count or 0) == -1
        actual_retries = max(0, conversation.retry_count or 0) + 1
        max_retries = settings.max_retries_per_field or 3

        if actual_retries >= max_retries and not current_field.is_required:
            whatsapp_api.send_text_message(
                phone,
                _t(lang, "⏭️ تم تخطي هذا السؤال", "⏭️ Skipping this question"),
                conversation.name,
            )
            _advance_field(conversation, config, fields, idx, None)
            return

        conversation.retry_count = -actual_retries if is_edit_mode else actual_retries
        conversation.flags.ignore_permissions = True
        conversation.save()
        frappe.db.commit()

        field_handler.send_validation_error(phone, error, doctype_name, current_field, lang, conversation.name)
        return

    _advance_field(conversation, config, fields, idx, cleaned)


def _advance_field(conversation, config, fields, current_idx, value):
    """Store value and move to next field."""
    collected = json.loads(conversation.collected_data or "{}")

    if value is not None:
        current_field = fields[current_idx]
        collected[current_field.fieldname] = value
        _log(conversation, "user", f"{current_field.fieldname} = {value}")

    is_edit_mode = (conversation.retry_count or 0) < 0

    next_idx = current_idx + 1
    conversation.current_field_index = next_idx
    conversation.retry_count = 0
    conversation.collected_data = json.dumps(collected, ensure_ascii=False, default=str)
    conversation.flags.ignore_permissions = True
    conversation.save()
    frappe.db.commit()

    if is_edit_mode:
        _show_summary(conversation, config)
    elif next_idx < len(fields):
        _ask_current_field(conversation, config)
    else:
        _show_summary(conversation, config)


def _handle_confirmation(conversation, text_content, message_type, content):
    phone = conversation.phone_number
    lang = conversation.language

    answer = text_content
    if message_type == "interactive":
        answer = _extract_interactive_id(content) or text_content

    answer_lower = (answer or "").strip().lower()

    if answer_lower in (
        "confirm",
        "تأكيد",
        "yes",
        "نعم",
        "1",
        "اه",
        "أيوه",
        "ايوه",
        "تمام",
        "ok",
    ):
        _create_record(conversation)
    elif answer_lower in ("cancel", "إلغاء", "الغاء", "no", "لا", "0"):
        _handle_cancel(phone)
    else:
        msg = _t(
            lang,
            "اختار تأكيد أو إلغاء، أو اكتب 'تعديل' + اسم الحقل لتعديل قيمة",
            "Choose Confirm or Cancel, or type 'edit' + field name to change a value",
        )
        buttons = [
            {"id": "confirm", "title": _t(lang, "✅ تأكيد", "✅ Confirm")},
            {"id": "cancel", "title": _t(lang, "❌ إلغاء", "❌ Cancel")},
        ]
        whatsapp_api.send_interactive_buttons(phone, msg, buttons, conversation.name)


def _create_record(conversation):
    phone = conversation.phone_number
    lang = conversation.language
    doctype_name = conversation.target_doctype
    settings = frappe.get_single("WhatsApp Gateway Settings")
    config = _get_config(conversation)

    collected = json.loads(conversation.collected_data or "{}")

    try:
        conv_company = conversation.company if hasattr(conversation, "company") else None
        record_name = doctype_service.create_record(doctype_name, collected, phone, company=conv_company)

        conversation.status = "completed"
        conversation.state = "COMPLETED"
        conversation.created_record_doctype = doctype_name
        conversation.created_record = record_name
        conversation.completed_at = now_datetime()
        conversation.flags.ignore_permissions = True
        conversation.save()
        frappe.db.commit()

        phone_utils.increment_contact_stat(phone, "total_records_created")

        completion_msg = None
        if config:
            completion_msg = config.completion_message_ar if lang == "ar" else config.completion_message_en
        if completion_msg:
            completion_msg = completion_msg.replace("{record_name}", str(record_name))
            completion_msg = completion_msg.replace("{record_id}", str(record_name))
        else:
            success = settings.success_message_ar if lang == "ar" else settings.success_message_en
            display = doctype_service.get_record_display(doctype_name, record_name)
            completion_msg = f"{success}\n\n📋 {doctype_name}: {display}"

        whatsapp_api.send_text_message(phone, completion_msg, conversation.name)

        another_msg = _t(
            lang,
            "ابعت أي رسالة لو عايز تعمل حاجة تانية 👋",
            "Send any message if you'd like to do something else 👋",
        )
        whatsapp_api.send_text_message(phone, another_msg, conversation.name)

        _log(conversation, "bot", f"Record created: {record_name}")

    except Exception as e:
        frappe.log_error(title="WhatsApp Record Creation Error", message=str(e))
        conversation.status = "error"
        conversation.flags.ignore_permissions = True
        conversation.save()
        frappe.db.commit()

        err_msg = settings.error_message_ar if lang == "ar" else settings.error_message_en
        whatsapp_api.send_text_message(phone, f"{err_msg}\n\n{str(e)[:200]}", conversation.name)


# ── Helper commands ───────────────────────────────────────────────────


def _handle_cancel(phone):
    conv = _get_active_conversation(phone)
    lang = "ar"
    if conv:
        lang = conv.language
        conv.status = "cancelled"
        conv.state = "CANCELLED"
        conv.completed_at = now_datetime()
        conv.flags.ignore_permissions = True
        conv.save()
        frappe.db.commit()
        _log(conv, "user", "Cancelled")

    whatsapp_api.send_text_message(
        phone,
        _t(
            lang,
            "تم الإلغاء ❌\nابعت أي رسالة لو عايز تبدأ من جديد",
            "Cancelled ❌\nSend any message to start again",
        ),
    )


def _handle_start(phone):
    conv = _get_active_conversation(phone)
    if conv:
        conv.status = "cancelled"
        conv.state = "CANCELLED"
        conv.completed_at = now_datetime()
        conv.flags.ignore_permissions = True
        conv.save()
        frappe.db.commit()
    _start_new_conversation(phone)


def _handle_back(conversation):
    phone = conversation.phone_number
    lang = conversation.language
    idx = conversation.current_field_index or 0

    if idx <= 0:
        whatsapp_api.send_text_message(
            phone,
            _t(
                lang,
                "انت في أول سؤال، مفيش رجوع",
                "You're at the first question, can't go back",
            ),
            conversation.name,
        )
        return

    config = _get_config(conversation)
    fields = doctype_service.get_fields_for_doctype(config)
    prev_field = fields[idx - 1]

    collected = json.loads(conversation.collected_data or "{}")
    collected.pop(prev_field.fieldname, None)

    conversation.current_field_index = idx - 1
    conversation.retry_count = 0
    conversation.collected_data = json.dumps(collected, ensure_ascii=False, default=str)
    conversation.flags.ignore_permissions = True
    conversation.save()
    frappe.db.commit()

    whatsapp_api.send_text_message(phone, _t(lang, "⬅️ رجعنا للسؤال السابق", "⬅️ Going back"), conversation.name)
    _ask_current_field(conversation, config)


def _handle_help(phone, conversation):
    lang = conversation.language if conversation else "ar"
    help_text = _t(
        lang,
        "📖 الأوامر المتاحة:\n"
        "• إلغاء — إلغاء المحادثة\n"
        "• رجوع — رجوع للسؤال السابق\n"
        "• تخطي — تخطي السؤال الاختياري\n"
        "• بداية — بداية من الأول\n"
        "• مساعدة — عرض الأوامر\n"
        "• تعديل [اسم الحقل] — تعديل حقل معين (في صفحة التأكيد)\n\n"
        "🎙️ تقدر تبعت رسالة صوتية بدل الكتابة",
        "📖 Available commands:\n"
        "• cancel — cancel conversation\n"
        "• back — go to previous question\n"
        "• skip — skip optional question\n"
        "• start — restart from beginning\n"
        "• help — show commands\n"
        "• edit [field] — edit a field (on confirmation page)\n\n"
        "🎙️ You can send voice messages instead of typing",
    )
    conv_name = conversation.name if conversation else None
    whatsapp_api.send_text_message(phone, help_text, conv_name)


def _check_edit_command(text_lower, conversation):
    """Check if user is trying to edit a specific field. Returns field index or None."""
    if EDIT_PATTERN_AR not in text_lower and EDIT_PATTERN_EN not in text_lower:
        return None

    for pattern in (EDIT_PATTERN_AR, EDIT_PATTERN_EN):
        if pattern in text_lower:
            field_hint = text_lower.replace(pattern, "").strip()
            break

    if not field_hint:
        return None

    config = _get_config(conversation)
    fields = doctype_service.get_fields_for_doctype(config)

    for i, f in enumerate(fields):
        if (
            field_hint in (f.fieldname or "").lower()
            or field_hint in (f.label_ar or "").lower()
            or field_hint in (f.label_en or "").lower()
        ):
            return i

    return None


def _handle_edit_field(conversation, field_index):
    """Jump back to a specific field for editing."""
    phone = conversation.phone_number
    lang = conversation.language

    config = _get_config(conversation)
    fields = doctype_service.get_fields_for_doctype(config)

    if field_index < 0 or field_index >= len(fields):
        return

    target_field = fields[field_index]

    collected = json.loads(conversation.collected_data or "{}")
    collected.pop(target_field.fieldname, None)

    conversation.current_field_index = field_index
    conversation.retry_count = -1
    conversation.state = "COLLECTING_FIELDS"
    conversation.collected_data = json.dumps(collected, ensure_ascii=False, default=str)
    conversation.flags.ignore_permissions = True
    conversation.save()
    frappe.db.commit()

    label = target_field.label_ar if lang == "ar" else target_field.label_en or target_field.fieldname
    whatsapp_api.send_text_message(phone, _t(lang, f"✏️ تعديل: {label}", f"✏️ Editing: {label}"), conversation.name)
    _ask_current_field(conversation, config)


def _get_config(conversation):
    """Get the WhatsApp DocType Config for a conversation."""
    config_name = getattr(conversation, "config_name", None)
    if config_name:
        try:
            return frappe.get_doc("WhatsApp DocType Config", config_name)
        except frappe.DoesNotExistError:
            pass
    return doctype_service.get_doctype_config(conversation.target_doctype)


def _handle_skip(conversation):
    """Skip the current optional field."""
    phone = conversation.phone_number
    lang = conversation.language
    config = _get_config(conversation)
    fields = doctype_service.get_fields_for_doctype(config)
    idx = conversation.current_field_index or 0

    if idx >= len(fields):
        _show_summary(conversation, config)
        return

    current_field = fields[idx]
    if current_field.is_required:
        whatsapp_api.send_text_message(
            phone,
            _t(
                lang,
                "⚠️ الحقل ده مطلوب، مينفعش تتخطاه",
                "⚠️ This field is required and cannot be skipped",
            ),
            conversation.name,
        )
        return

    _log(conversation, "user", f"Skipped: {current_field.fieldname}")
    whatsapp_api.send_text_message(phone, _t(lang, "⏭️ تم تخطي السؤال", "⏭️ Question skipped"), conversation.name)
    _advance_field(conversation, config, fields, idx, None)


# ── Field questioning ─────────────────────────────────────────────────


def _ask_current_field(conversation, config=None):
    phone = conversation.phone_number
    lang = conversation.language
    doctype_name = conversation.target_doctype

    if not config:
        config = _get_config(conversation)

    fields = doctype_service.get_fields_for_doctype(config)
    idx = conversation.current_field_index or 0
    collected = json.loads(conversation.collected_data or "{}")

    # Skip fields that are already auto-filled
    while idx < len(fields) and fields[idx].fieldname in collected and collected[fields[idx].fieldname]:
        idx += 1

    if idx != (conversation.current_field_index or 0):
        conversation.current_field_index = idx
        conversation.flags.ignore_permissions = True
        conversation.save()
        frappe.db.commit()

    if idx >= len(fields):
        _show_summary(conversation, config)
        return

    current_field = fields[idx]

    progress = _t(lang, f"📝 ({idx + 1}/{len(fields)})", f"📝 ({idx + 1}/{len(fields)})")
    if not current_field.is_required:
        progress += _t(lang, " — اختياري، اكتب 'تخطي' للتخطي", " — optional, type 'skip' to skip")
    whatsapp_api.send_text_message(phone, progress, conversation.name)

    field_handler.ask_field_question(phone, current_field, doctype_name, lang, conversation.name)
    _log(
        conversation,
        "bot",
        f"Asked: {current_field.fieldname} [{idx + 1}/{len(fields)}]",
    )


def _show_summary(conversation, config=None):
    phone = conversation.phone_number
    lang = conversation.language
    doctype_name = conversation.target_doctype

    if not config:
        config = _get_config(conversation)

    collected = json.loads(conversation.collected_data or "{}")
    fields = doctype_service.get_fields_for_doctype(config)

    dt_label = config.label_ar if lang == "ar" else config.label_en or doctype_name
    header = _t(lang, f"📋 ملخص بيانات: {dt_label}", f"📋 Summary: {dt_label}")
    lines = [header, "─" * 20]

    for f in fields:
        label = f.label_ar if lang == "ar" else f.label_en or f.fieldname
        label = label.rstrip("؟?").strip()
        for prefix in (
            "إيه ",
            "ما هو ",
            "ما هي ",
            "أدخل ",
            "اكتب ",
            "اختار ",
            "What is the ",
            "Enter the ",
            "Enter ",
            "Choose ",
        ):
            if label.startswith(prefix):
                label = label[len(prefix) :]
                break

        value = collected.get(f.fieldname, "-")
        if value == 1:
            value = _t(lang, "نعم ✅", "Yes ✅")
        elif value == 0 and f.fieldtype_display == "Check":
            value = _t(lang, "لا ❌", "No ❌")

        lines.append(f"• {label}: {value}")

    summary_text = "\n".join(lines)
    whatsapp_api.send_text_message(phone, summary_text, conversation.name)

    confirm_msg = _t(
        lang,
        "هل البيانات صحيحة؟\n💡 تقدر تكتب 'تعديل [اسم الحقل]' لتعديل حقل معين",
        "Is the data correct?\n💡 You can type 'edit [field name]' to change a value",
    )
    buttons = [
        {"id": "confirm", "title": _t(lang, "✅ تأكيد", "✅ Confirm")},
        {"id": "cancel", "title": _t(lang, "❌ إلغاء", "❌ Cancel")},
    ]
    whatsapp_api.send_interactive_buttons(phone, confirm_msg, buttons, conversation.name)

    conversation.state = "AWAITING_CONFIRMATION"
    conversation.flags.ignore_permissions = True
    conversation.save()
    frappe.db.commit()
    _log(conversation, "bot", "Summary shown")


# ── Utility functions ─────────────────────────────────────────────────


def _get_active_conversation(phone):
    phone = phone_utils.normalize_phone(phone)
    name = frappe.db.get_value(
        "WhatsApp Conversation",
        {"phone_number": phone, "status": "active"},
        "name",
        order_by="creation desc",
    )
    return frappe.get_doc("WhatsApp Conversation", name) if name else None


def _extract_text(message_type, content):
    if message_type == "text":
        if isinstance(content, dict):
            return content.get("body", "")
        return str(content)
    if message_type == "interactive":
        return _extract_interactive_id(content)
    return str(content) if content else ""


def _extract_interactive_id(content):
    if isinstance(content, dict):
        br = content.get("button_reply", {})
        if br:
            return br.get("id", "")
        lr = content.get("list_reply", {})
        if lr:
            return lr.get("id", "")
        return content.get("id", content.get("title", ""))
    return str(content) if content else ""


def _extract_wa_name(content):
    """Try to extract WhatsApp profile name from the message context."""
    if isinstance(content, dict):
        return content.get("profile", {}).get("name", "") if "profile" in content else ""
    return ""


def _detect_language(text):
    if not text:
        settings = frappe.get_single("WhatsApp Gateway Settings")
        return settings.default_language or "ar"
    arabic_count = sum(1 for c in text if "؀" <= c <= "ۿ")
    return "ar" if arabic_count > len(text) * 0.3 else "en"


def _t(lang, ar, en):
    return ar if lang == "ar" else en


def _send(phone, conv_name, lang, ar, en):
    if lang is None:
        settings = frappe.get_single("WhatsApp Gateway Settings")
        lang = settings.default_language or "ar"
    whatsapp_api.send_text_message(phone, ar if lang == "ar" else en, conv_name)


def _log(conversation, sender, message):
    try:
        log = json.loads(conversation.conversation_log or "[]")
        log.append({"time": str(now_datetime()), "sender": sender, "message": message})
        conversation.conversation_log = json.dumps(log, ensure_ascii=False, default=str)
        conversation.flags.ignore_permissions = True
        conversation.save()
        frappe.db.commit()
    except Exception:
        pass


def on_conversation_update(doc, method):
    """Doc event handler — triggered on conversation update."""


# ── Scheduled tasks ───────────────────────────────────────────────────


def expire_stale_conversations():
    """Expire active conversations past the timeout. Runs hourly."""
    settings = frappe.get_single("WhatsApp Gateway Settings")
    timeout = settings.conversation_timeout_hours or 24
    cutoff = add_to_date(now_datetime(), hours=-timeout)

    stale = frappe.get_all(
        "WhatsApp Conversation",
        filters={"status": "active", "creation": ["<", cutoff]},
        pluck="name",
    )
    for name in stale:
        try:
            conv = frappe.get_doc("WhatsApp Conversation", name)
            conv.status = "expired"
            conv.state = "CANCELLED"
            conv.completed_at = now_datetime()
            conv.flags.ignore_permissions = True
            conv.save()
            whatsapp_api.send_text_message(
                conv.phone_number,
                _t(
                    conv.language,
                    "⏰ انتهت المحادثة لعدم النشاط. ابعت أي رسالة لبدء محادثة جديدة.",
                    "⏰ Conversation expired. Send any message to start a new one.",
                ),
            )
        except Exception as e:
            frappe.log_error(title="WhatsApp Expire Error", message=f"{name}: {e}")
    if stale:
        frappe.db.commit()


def cleanup_old_conversations():
    """Clean up very old conversation logs (90+ days). Runs daily."""
    cutoff = add_to_date(now_datetime(), days=-90)
    old = frappe.get_all(
        "WhatsApp Conversation",
        filters={
            "status": ["in", ["completed", "cancelled", "expired"]],
            "creation": ["<", cutoff],
        },
        pluck="name",
        limit=500,
    )
    for name in old:
        with contextlib.suppress(Exception):
            frappe.db.set_value(
                "WhatsApp Conversation",
                name,
                "conversation_log",
                "[]",
                update_modified=False,
            )
    if old:
        frappe.db.commit()

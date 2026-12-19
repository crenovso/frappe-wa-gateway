"""
Comprehensive tests for WhatsApp Gateway.
Run: bench --site your-site run-tests --app whatsapp_gateway
"""

import hashlib
import hmac
from unittest.mock import MagicMock, patch

from frappe.tests.utils import FrappeTestCase

# ── Auto Config Tests ─────────────────────────────────────────────────


class TestAutoConfig(FrappeTestCase):
    """Test auto-generation of field configurations."""

    def test_generate_for_doctype(self):
        from whatsapp_gateway.services.auto_config import generate_field_configs

        # Use a built-in DocType
        configs = generate_field_configs("ToDo")
        self.assertIsInstance(configs, list)
        self.assertGreater(len(configs), 0)
        # Each config should have required keys
        for cfg in configs:
            self.assertIn("fieldname", cfg)
            self.assertIn("label_ar", cfg)
            self.assertIn("label_en", cfg)
            self.assertIn("field_order", cfg)

    def test_skips_system_fields(self):
        from whatsapp_gateway.services.auto_config import generate_field_configs

        configs = generate_field_configs("ToDo")
        fieldnames = {c["fieldname"] for c in configs}
        # Should NOT include system fields
        self.assertNotIn("owner", fieldnames)
        self.assertNotIn("creation", fieldnames)
        self.assertNotIn("modified_by", fieldnames)

    def test_skips_layout_fields(self):
        from whatsapp_gateway.services.auto_config import generate_field_configs

        configs = generate_field_configs("ToDo")
        fieldtypes = {c.get("fieldtype_display", "") for c in configs}
        self.assertNotIn("Section Break", fieldtypes)
        self.assertNotIn("Column Break", fieldtypes)

    def test_arabic_labels_generated(self):
        from whatsapp_gateway.services.auto_config import generate_field_configs

        configs = generate_field_configs("ToDo")
        for cfg in configs:
            self.assertTrue(cfg["label_ar"], f"Missing Arabic label for {cfg['fieldname']}")

    def test_field_order_unique(self):
        from whatsapp_gateway.services.auto_config import generate_field_configs

        configs = generate_field_configs("ToDo")
        orders = [c["field_order"] for c in configs]
        self.assertEqual(len(orders), len(set(orders)))


# ── Field Validation Tests ────────────────────────────────────────────


class TestFieldValidation(FrappeTestCase):
    def _row(self, **kw):
        row = MagicMock()
        row.fieldname = kw.get("fieldname", "test")
        row.is_required = kw.get("is_required", True)
        row.validation_regex = kw.get("validation_regex", "")
        row.validation_message_ar = kw.get("validation_message_ar", "")
        row.validation_message_en = kw.get("validation_message_en", "")
        row.link_filters_json = kw.get("link_filters_json", "")
        row.hint_ar = ""
        row.hint_en = ""
        return row

    def _meta(self, fieldtype, options=""):
        m = MagicMock()
        m.fieldtype = fieldtype
        m.options = options
        return m

    @patch("whatsapp_gateway.services.doctype_service.get_field_meta")
    def test_int(self, mock):
        mock.return_value = self._meta("Int")
        from whatsapp_gateway.services.field_handler import validate_answer

        ok, val, _ = validate_answer("T", self._row(), "42", "en")
        self.assertTrue(ok)
        self.assertEqual(val, 42)
        ok, _, _ = validate_answer("T", self._row(), "abc", "en")
        self.assertFalse(ok)

    @patch("whatsapp_gateway.services.doctype_service.get_field_meta")
    def test_float_with_comma(self, mock):
        mock.return_value = self._meta("Currency")
        from whatsapp_gateway.services.field_handler import validate_answer

        ok, val, _ = validate_answer("T", self._row(), "$1,500.50", "en")
        self.assertTrue(ok)
        self.assertAlmostEqual(val, 1500.50)

    @patch("whatsapp_gateway.services.doctype_service.get_field_meta")
    def test_percent_bounds(self, mock):
        mock.return_value = self._meta("Percent")
        from whatsapp_gateway.services.field_handler import validate_answer

        ok, _, _ = validate_answer("T", self._row(), "150", "en")
        self.assertFalse(ok)
        ok, val, _ = validate_answer("T", self._row(), "75", "en")
        self.assertTrue(ok)

    @patch("whatsapp_gateway.services.doctype_service.get_field_meta")
    def test_rating(self, mock):
        mock.return_value = self._meta("Rating")
        from whatsapp_gateway.services.field_handler import validate_answer

        ok, val, _ = validate_answer("T", self._row(), "5", "en")
        self.assertTrue(ok)
        self.assertAlmostEqual(val, 1.0)  # 5/5
        ok, _, _ = validate_answer("T", self._row(), "7", "en")
        self.assertFalse(ok)

    @patch("whatsapp_gateway.services.doctype_service.get_field_meta")
    def test_check(self, mock):
        mock.return_value = self._meta("Check")
        from whatsapp_gateway.services.field_handler import validate_answer

        for yes in ("1", "نعم", "yes", "اه", "أيوه"):
            ok, val, _ = validate_answer("T", self._row(), yes, "ar")
            self.assertTrue(ok)
            self.assertEqual(val, 1)
        for no in ("0", "لا", "no"):
            ok, val, _ = validate_answer("T", self._row(), no, "ar")
            self.assertTrue(ok)
            self.assertEqual(val, 0)

    @patch("whatsapp_gateway.services.doctype_service.get_field_meta")
    def test_phone(self, mock):
        mock.return_value = self._meta("Phone")
        from whatsapp_gateway.services.field_handler import validate_answer

        ok, _, _ = validate_answer("T", self._row(), "+201012345678", "en")
        self.assertTrue(ok)
        ok, _, _ = validate_answer("T", self._row(), "123", "en")
        self.assertFalse(ok)

    def test_date_arabic(self):
        from datetime import datetime

        from whatsapp_gateway.services.field_handler import _parse_date

        self.assertEqual(_parse_date("النهارده"), str(datetime.now().date()))
        self.assertIsNotNone(_parse_date("بكره"))
        self.assertIsNotNone(_parse_date("امبارح"))
        self.assertIsNone(_parse_date("not a date"))

    def test_time_parsing(self):
        from whatsapp_gateway.services.field_handler import _parse_time

        self.assertEqual(_parse_time("14:30"), "14:30:00")
        self.assertEqual(_parse_time("2:30 PM"), "14:30:00")
        self.assertIsNone(_parse_time("not a time"))

    def test_duration_parsing(self):
        from whatsapp_gateway.services.field_handler import _parse_duration

        self.assertEqual(_parse_duration("1:30"), 5400)
        self.assertEqual(_parse_duration("90 minutes"), 5400)
        self.assertEqual(_parse_duration("2 hours"), 7200)
        self.assertIsNone(_parse_duration("not"))

    def test_regex_validation(self):
        from whatsapp_gateway.services.field_handler import validate_answer

        with patch("whatsapp_gateway.services.doctype_service.get_field_meta") as mock:
            mock.return_value = self._meta("Data")
            row = self._row(validation_regex=r"^\d{11}$", validation_message_en="Must be 11 digits")
            ok, _, _ = validate_answer("T", row, "01234567890", "en")
            self.assertTrue(ok)
            ok, _, _ = validate_answer("T", row, "abc", "en")
            self.assertFalse(ok)


# ── Conversation Manager Tests ────────────────────────────────────────


class TestConversationHelpers(FrappeTestCase):
    def test_language_detection(self):
        from whatsapp_gateway.services.conversation_manager import _detect_language

        self.assertEqual(_detect_language("أهلا بيك"), "ar")
        self.assertEqual(_detect_language("hello there"), "en")

    def test_extract_text(self):
        from whatsapp_gateway.services.conversation_manager import _extract_text

        self.assertEqual(_extract_text("text", {"body": "hello"}), "hello")
        self.assertEqual(_extract_text("text", "hello"), "hello")

    def test_extract_interactive(self):
        from whatsapp_gateway.services.conversation_manager import (
            _extract_interactive_id,
        )

        self.assertEqual(_extract_interactive_id({"button_reply": {"id": "opt1"}}), "opt1")
        self.assertEqual(_extract_interactive_id({"list_reply": {"id": "dt1"}}), "dt1")

    def test_edit_command_detection(self):
        from whatsapp_gateway.services.conversation_manager import _check_edit_command

        # Mock conversation
        conv = MagicMock()
        conv.target_doctype = "ToDo"
        conv.state = "AWAITING_CONFIRMATION"
        with (
            patch("whatsapp_gateway.services.doctype_service.get_doctype_config") as mc,
            patch("whatsapp_gateway.services.doctype_service.get_fields_for_doctype") as mf,
        ):
            field = MagicMock()
            field.fieldname = "description"
            field.label_ar = "الوصف"
            field.label_en = "Description"
            mf.return_value = [field]
            mc.return_value = MagicMock()
            result = _check_edit_command("تعديل الوصف", conv)
            self.assertEqual(result, 0)
            result = _check_edit_command("edit description", conv)
            self.assertEqual(result, 0)
            result = _check_edit_command("hello", conv)
            self.assertIsNone(result)


# ── Phone Utils Tests ─────────────────────────────────────────────────


class TestPhoneUtils(FrappeTestCase):
    def test_normalize(self):
        from whatsapp_gateway.services.phone_utils import normalize_phone

        self.assertEqual(normalize_phone("+201234567890"), "201234567890")
        self.assertEqual(normalize_phone("201234567890"), "201234567890")
        self.assertEqual(normalize_phone("+20-123-456-7890"), "201234567890")


# ── Webhook Tests ─────────────────────────────────────────────────────


class TestWebhookSignature(FrappeTestCase):
    def test_valid_signature(self):
        from whatsapp_gateway.api.webhook import _verify_signature

        secret = "test_secret"
        body = b'{"test": "data"}'
        sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        with patch("frappe.get_single") as ms:
            s = MagicMock()
            s.get_password.return_value = secret
            ms.return_value = s
            self.assertTrue(_verify_signature(body, f"sha256={sig}"))

    def test_invalid_signature(self):
        from whatsapp_gateway.api.webhook import _verify_signature

        with patch("frappe.get_single") as ms:
            s = MagicMock()
            s.get_password.return_value = "real"
            ms.return_value = s
            self.assertFalse(_verify_signature(b"body", "sha256=fake"))

    def test_empty_signature(self):
        from whatsapp_gateway.api.webhook import _verify_signature

        self.assertFalse(_verify_signature(b"body", ""))


# ── Message Logger Tests ──────────────────────────────────────────────


class TestMessageLogger(FrappeTestCase):
    def test_extract_display_text(self):
        from whatsapp_gateway.services.message_logger import _extract_display_text

        self.assertEqual(_extract_display_text("text", {"body": "hello"}), "hello")
        self.assertIn("🎙️", _extract_display_text("audio", {}))
        self.assertIn("📷", _extract_display_text("image", {}))
        self.assertIn("📄", _extract_display_text("document", {"filename": "test.pdf"}))

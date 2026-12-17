# Configuration reference

Every setting lives in two DocTypes:
- **WhatsApp Gateway Settings** — one single-doc record, system-wide
- **WhatsApp DocType Config** — one record per DocType you want to expose

This page explains every field in both.

---

## WhatsApp Gateway Settings

### Deployment mode
| Field | Values | Purpose |
|-------|--------|---------|
| `router_mode` | `direct` / `routed` | `direct`: this site owns its Meta WhatsApp number. `routed`: the site is behind a central Router (Pro feature). |
| `router_url` | URL | Only if `routed` — the Router's base URL. |
| `router_api_key` / `router_api_secret` | string | Credentials issued by the Router per client. |

### WhatsApp API configuration (direct mode)
| Field | From Meta |
|-------|-----------|
| `phone_number_id` | API Setup → Phone number ID |
| `access_token` | System User permanent token (see [meta-setup.md](meta-setup.md)) |
| `verify_token` | Any string — must match Meta's webhook config exactly |
| `app_secret` | App Dashboard → Settings → Basic → App Secret |

### Bot configuration
| Field | Default | Purpose |
|-------|---------|---------|
| `default_company` | — | Company stamped on records when the DocType has a Company field. Per-DocType config can override. |
| `bot_user` | — | Frappe user that owns created records. Give it *minimum* needed permissions on target DocTypes. |
| `conversation_timeout_hours` | `24` | A conversation with no reply for this long is auto-expired. |
| `max_retries_per_field` | `3` | Skip an optional field after this many invalid answers. |
| `rate_limit_per_minute` | `60` | Hard cap on messages per minute per sender. |

### Voice
| Field | Default | Purpose |
|-------|---------|---------|
| `enable_voice` | `1` | Turn voice-note handling on/off. Needs `ffmpeg` + `faster-whisper` installed. |
| `whisper_model_size` | `base` | `tiny` / `base` / `small` / `medium`. Bigger = better accuracy, more RAM & slower. `base` is a good default (~75 MB, Arabic works well). |

### Language
| Field | Default | Purpose |
|-------|---------|---------|
| `default_language` | `ar` | First-contact language. The bot switches per user based on their replies. |

### Messages (all have sensible defaults — edit to match your brand)
- `welcome_message_ar` / `welcome_message_en`
- `success_message_ar` / `success_message_en`
- `error_message_ar` / `error_message_en`

### Smart auto-capture
| Field | Purpose |
|-------|---------|
| `enable_auto_capture` | On the first message from an unknown sender, auto-create a record (usually a Lead) with their name/phone and the message body as notes. No menu is shown. |
| `auto_capture_config` | Which `WhatsApp DocType Config` to use for the auto-create (e.g. your Lead config). |
| `single_form_auto_select` | If only one DocType Config is enabled, skip the menu entirely and go straight into it. |
| `auto_fill_from_whatsapp` | Pull sender's display name + phone from the WhatsApp profile; skip asking for fields already filled. |

### Access control
| Field | Values | Purpose |
|-------|--------|---------|
| `access_mode` | `open` / `crm_only` / `whitelist` | `open`: anyone. `crm_only`: number must exist on a Lead/Contact. `whitelist`: only numbers in `phone_whitelist`. |
| `unknown_number_message_ar` / `_en` | — | What the bot replies when a rejected number tries to use it. |
| `enable_phone_whitelist` | `1`/`0` | Toggle the whitelist (only meaningful in `whitelist` mode). |
| `phone_whitelist` | multi-line | One E.164-ish number per line (e.g. `201234567890`). |

---

## WhatsApp DocType Config

One record per DocType you want to expose through WhatsApp.

| Field | Purpose |
|-------|---------|
| `doctype_name` | The Frappe DocType to create records of (e.g. `Lead`, `Customer`, `ToDo`, `CRM Lead`). |
| `enabled` | Hide this form from the WhatsApp menu without deleting it. |
| `company` | If set, this config is only active for that company — and the created record is stamped with it. |
| `label_ar` / `label_en` | The button/menu label the user sees on WhatsApp. |
| `greeting_message_ar` / `_en` | Sent as soon as the user picks this form. Supports `{doctype_label}`. |
| `completion_message_ar` / `_en` | Sent after the record is created. Supports `{record_name}` and `{record_id}`. |
| `fields_config` | Child table of `WhatsApp Field Config` — one row per field you want to ask. |

### Auto-generate
The **Auto-Generate Fields from DocType** button reads the DocType meta and fills `fields_config` with smart defaults — Arabic and English questions, order (required first), hints for date and link fields, etc. Then you tweak.

---

## WhatsApp Field Config (child table)

One row per question the bot asks.

| Field | Purpose |
|-------|---------|
| `fieldname` | Target DocType fieldname (e.g. `lead_name`, `mobile_no`). |
| `fieldtype_display` | Read-only — the detected Frappe field type. |
| `label_ar` / `label_en` | The question text. |
| `display_order` | Order the bot asks fields in (ascending). |
| `is_required` | If off, the field is optional and can be skipped. |
| `skip_field` | Permanently skip — the bot never asks. Useful for fields with a default. |
| `default_value` | Auto-fill. Supports `{phone}`, `{today}`, `{now}`. |
| `hint_ar` / `hint_en` | Extra hint shown under the question (e.g. "Format: YYYY-MM-DD"). |
| `validation_regex` | Optional regex the answer must match. |
| `validation_message_ar` / `_en` | Shown when validation fails. |
| `link_filters_json` | For Link fields, filter the choices. Example: `{"status": "Active"}`. |

---

## Webhook URL (not a setting, a reminder)

Always:
```
https://your-site.com/api/method/whatsapp_gateway.api.webhook.webhook
```

Point Meta's app webhook here and subscribe to the `messages` field.

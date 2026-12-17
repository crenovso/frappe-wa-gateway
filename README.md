# frappe-wa-gateway

> Create Frappe/ERPNext records by sending WhatsApp messages. No web UI needed. **Frappe v15 & v16.**

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)
[![Frappe](https://img.shields.io/badge/Frappe-v15%20%7C%20v16-blue)](https://frappeframework.com/)
[![Status](https://img.shields.io/badge/status-beta-orange)]()

A Frappe **v15 / v16** app that turns any DocType into a conversational WhatsApp form. Users reply to a message, the bot asks each field with buttons or text, and a Frappe record is created at the end.

---

## Demo

<!-- TODO: add 30-second demo GIF here -->

```
User                         Bot
 │  hi                        │
 │                            │  📋 Which form?
 │                            │  [Lead] [Customer] [ToDo]
 │  Lead                      │
 │                            │  👤 Lead name?
 │  Ahmed Mostafa             │
 │                            │  📱 Mobile?
 │  01000000000               │
 │                            │  ✅ Confirm?
 │                            │  [Yes] [Edit] [Cancel]
 │  Yes                       │
 │                            │  ✅ Lead CRM-LEAD-00042 created
```

---

## Why

Field teams, drivers, clinic staff, and salespeople rarely open ERP screens. They already live in WhatsApp. This app lets them create a Lead, log a Visit, open a ToDo, register a Patient — by replying to a message.

- **Zero training.** If they can WhatsApp, they can use the ERP.
- **Zero lock-in.** AGPL-licensed, self-hosted, you own the data.
- **Zero per-message cost** beyond Meta's own Cloud API tier.

---

## Features

- 📥 Meta WhatsApp Cloud API webhook (verify + receive)
- 🧾 Interactive lists & reply buttons
- 🧠 Auto-generated questions from any DocType (Arabic + English)
- 🎙️ Optional voice-note transcription (faster-whisper, self-hosted)
- 📎 Attachments saved to Frappe File system
- 💬 Chat view inside Frappe (WhatsApp-style bubbles)
- 📊 Message log with delivery/read status
- 🛡️ Signature verification (X-Hub-Signature-256), phone whitelist, rate limit
- ⏱️ Configurable conversation timeout, retries, and skip-on-fail

### Special commands

| English      | Arabic     | Action                            |
|--------------|------------|-----------------------------------|
| `cancel`     | `إلغاء`    | Cancel current conversation       |
| `back`       | `رجوع`     | Go to previous question           |
| `start`      | `بداية`    | Show main menu                    |
| `help`       | `مساعدة`   | Show commands                     |
| `edit <field>` | `تعديل <حقل>` | Edit a field at confirmation |

---

## Requirements

- Frappe **v15 or v16** (ERPNext optional, Frappe CRM optional — the app detects both)
- Python 3.10+
- A Meta Business account with a WhatsApp Cloud API app
- `ffmpeg` on the server (only if voice is enabled)

---

## Installation

```bash
cd ~/frappe-bench
bench get-app https://github.com/crenovso/frappe-wa-gateway
bench --site your-site install-app whatsapp_gateway

# Voice support (optional)
./env/bin/pip install faster-whisper pydub
sudo apt install ffmpeg

bench --site your-site migrate
bench restart
```

Then go to **Desk → WhatsApp Gateway Settings** and fill in:

- Phone Number ID
- Access Token (permanent)
- Verify Token (any string — must match Meta's webhook config)
- App Secret

Set your Meta webhook URL to:

```
https://your-site.com/api/method/whatsapp_gateway.api.webhook.webhook
```

Subscribe to the **`messages`** field.

Full step-by-step Meta setup → [docs/meta-setup.md](docs/meta-setup.md).

---

## Quick start

1. Install the app (above).
2. Create a **WhatsApp DocType Config** for the DocType you want (e.g. `Lead`).
3. Click **Auto-Generate Fields** — the app reads the DocType and creates the question flow for you.
4. Message your WhatsApp Business number → say `hi` → pick the form from the list → answer the questions → confirm.

See [docs/examples/](docs/examples/) for Lead, Customer, and ToDo configs you can import.

---

## Architecture

```
whatsapp_gateway/
├── api/
│   ├── webhook.py              # Meta webhook: GET verify, POST receive
│   └── utils.py                # Desk helpers (test, stats, auto-config)
├── services/
│   ├── whatsapp_api.py         # Cloud API client
│   ├── conversation_manager.py # State machine
│   ├── field_handler.py        # Field type → WA format + validation
│   ├── voice_handler.py        # Whisper transcription
│   ├── doctype_service.py      # DocType meta + record creation
│   ├── auto_config.py          # Auto-generate field questions
│   ├── phone_utils.py          # Phone normalization
│   ├── attachment_handler.py   # Media → Frappe File
│   └── message_logger.py       # Every in/out message
└── whatsapp_gateway/doctype/
    ├── whatsapp_gateway_settings/
    ├── whatsapp_doctype_config/
    ├── whatsapp_field_config/
    ├── whatsapp_conversation/
    ├── whatsapp_message_log/
    └── whatsapp_contact/
```

---

## Roadmap

- [x] v1.0 — Core: text conversations, auto-config, voice, chat view
- [ ] v1.1 — Media (image/file) field types, button templates editor
- [ ] v1.2 — Multi-language per-conversation
- [ ] v1.3 — Approval flows before record creation
- [ ] v2.0 — Plug-in architecture for custom message handlers

Issues and feature requests → [GitHub Issues](https://github.com/crenovso/frappe-wa-gateway/issues).

---

## Pro version

A hosted and extended version is available with:

- Managed multi-tenant router (one Meta app, many client sites)
- Meta Embedded Signup (one-click onboarding for your customers)
- Analytics dashboard
- No-code mapping UI
- White-label
- Priority support & SLA

→ [crenovso.com](https://crenovso.com) *(landing page coming soon — contact support@crenovso.com in the meantime)*

---

## Security

If you discover a vulnerability, please read [SECURITY.md](SECURITY.md) and report privately. Do not open a public issue.

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports, docs improvements, and new DocType examples are especially welcome.

All contributors are expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

Version history: [CHANGELOG.md](CHANGELOG.md).

---

## License

[AGPL-3.0](LICENSE) © Crenov Solution.

Using this in a hosted/SaaS product? AGPL requires you to open-source your modifications. If that doesn't fit, a commercial license is available — contact support@crenovso.com.

---

## Trademark

WhatsApp is a trademark of Meta Platforms, Inc. This project is **not** affiliated with, endorsed by, or sponsored by Meta or WhatsApp. It is an independent integration built on top of the public Meta WhatsApp Cloud API.

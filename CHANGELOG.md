# Changelog

All notable changes to `whatsapp_gateway` are documented here.
Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.3.2] — 2026-12-19

### Fixed
- Resolved all ruff lint errors across the codebase
- Replaced `try/except/pass` blocks with `contextlib.suppress()` for clearer intent
- Removed unused imports and dead variables
- Flattened nested conditionals in `field_handler`

### Changed
- Added `[tool.ruff]` configuration to `pyproject.toml` (ignores Arabic char warnings, Frappe-standard module naming)
- Applied consistent code formatting via `ruff format`

## [1.3.1] — 2025-11-06

### Added
- Auto-setup of all CRM/ERP DocType configs with one command
- Smart auto-capture mode — single-message record creation from Arabic/English free text
- Support for Frappe CRM DocTypes (`CRM Lead`, `CRM Deal`)
- Full Frappe v16 compatibility alongside v15
- Multi-company awareness on created records
- Phone whitelist and CRM-based access control
- Routed mode hook for central multi-tenant Router (Pro)

### Changed
- `WhatsApp Field Config.field_order` renamed to `display_order` for clarity
- Smart parser extended with Frappe CRM field names (`organization`, `last_name`)

### Fixed
- Production edge cases in multi-company record creation

## [1.1.0] — 2025-10-15

### Added
- Frappe v16 support
- Multi-company awareness

### Fixed
- Several production fixes reported by early users

## [1.0.0] — 2025-10-01

### Added
- Initial public-ready release
- Meta WhatsApp Cloud API webhook (verify + receive)
- Interactive lists & reply buttons
- Auto-generated questions from any DocType (AR + EN, 120+ field dictionary)
- Voice-note transcription via faster-whisper
- Attachment handling → Frappe File system
- Chat view inside Frappe (WhatsApp-style bubbles)
- Message log with delivery/read status
- X-Hub-Signature-256 verification
- Phone whitelist, rate limit, configurable timeouts & retries
- Six DocTypes:
  - `WhatsApp Gateway Settings`
  - `WhatsApp DocType Config` + `WhatsApp Field Config`
  - `WhatsApp Conversation`
  - `WhatsApp Message Log`
  - `WhatsApp Contact`
- Special commands: `cancel`, `back`, `start`, `help`, `edit <field>` (AR + EN)

[Unreleased]: https://github.com/crenovso/frappe-wa-gateway/compare/v1.3.2...HEAD
[1.3.2]: https://github.com/crenovso/frappe-wa-gateway/releases/tag/v1.3.2
[1.3.1]: https://github.com/crenovso/frappe-wa-gateway/releases/tag/v1.3.1
[1.1.0]: https://github.com/crenovso/frappe-wa-gateway/releases/tag/v1.1.0
[1.0.0]: https://github.com/crenovso/frappe-wa-gateway/releases/tag/v1.0.0

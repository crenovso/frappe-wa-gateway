# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 1.x     | ✅        |
| < 1.0   | ❌        |

## Reporting a vulnerability

**Please do not open a public GitHub issue for security problems.**

Email: **support@crenovso.com** (subject prefix: `[SECURITY]` — PGP key on request)

Include, if you can:
- A short description of the issue and impact
- Affected version / commit SHA
- Steps to reproduce (minimal case)
- Your name/handle if you'd like credit

We aim to:
- Acknowledge within **48 hours**
- Share a triage plan within **7 days**
- Ship a fix or workaround within **30 days** for high-severity issues

## Scope

In scope:
- The `whatsapp_gateway` Frappe app and its public HTTP endpoints
- Webhook signature validation, authentication, authorization
- Secret handling inside DocType Settings

Out of scope:
- Vulnerabilities in Frappe Framework itself (report upstream)
- Vulnerabilities in Meta's Cloud API
- Social engineering, physical attacks, DoS against your own site

## Hardening checklist for operators

If you run this app in production:

- Serve only over HTTPS with a valid cert
- Keep Frappe and this app on the latest patch release
- Rotate the Meta **App Secret** and **Access Token** periodically
- Give the "Bot User" the minimum permissions needed
- Enable **Phone Whitelist** if you only expect a known set of numbers
- Enable rate limits in the Settings DocType
- Monitor `WhatsApp Message Log` for abuse patterns

# Contributing to frappe-wa-gateway

Thanks for taking the time! This app is open-source because real users will find edge cases we haven't thought of. Every well-formed issue or PR helps.

## Ways to help

- 🐛 **Bug reports** with a minimal reproduction
- 📝 **Docs fixes** — typos, unclear steps, outdated screenshots
- 🌍 **Translations** of auto-config question templates (currently AR + EN)
- 🧩 **DocType examples** — share your working config JSON for a DocType you use
- ✨ **Features** — please open an issue first so we can agree on scope before you code

## Dev setup

```bash
cd ~/frappe-bench
bench get-app https://github.com/<your-fork>/frappe-wa-gateway
bench --site test-site install-app whatsapp_gateway
bench --site test-site run-tests --app whatsapp_gateway
```

A ngrok tunnel is useful for receiving real Meta webhooks against your local bench:

```bash
ngrok http 8000
# then paste the https URL into Meta's webhook configuration
```

## Code style

- Python: follow the existing style in the repo. Keep functions small and single-purpose.
- No new runtime dependencies without discussion — `requirements.txt` stays minimal.
- Public functions touched by the webhook must validate input; never trust the payload.
- Secrets go in Settings (password field), never in code, never in logs.

## Commit messages

Short, imperative, one line:

```
fix: handle empty message body from Meta
feat: add date range validator
docs: clarify webhook URL in meta-setup
```

## Pull requests

1. Fork → feature branch → PR against `main`.
2. Fill in the PR template (what / why / how tested).
3. Add or update a test if you changed behavior.
4. One concern per PR. Refactors go separately from feature changes.

## License

By contributing, you agree your contribution is licensed under the project's [AGPL-3.0](LICENSE).

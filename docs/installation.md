# Installation

## Prerequisites

- Frappe Bench with **Frappe v15 or v16** installed
- Python 3.10+ in the bench env
- A Meta Business account (free) with a WhatsApp Business Cloud API app

## 1. Install the app

```bash
cd ~/frappe-bench
bench get-app https://github.com/crenovso/frappe-wa-gateway
bench --site your-site install-app whatsapp_gateway
bench --site your-site migrate
bench restart
```

## 2. (Optional) enable voice notes

```bash
./env/bin/pip install faster-whisper pydub
sudo apt install ffmpeg
bench restart
```

The first voice note will download the Whisper model (~75 MB for `base`).

## 3. Configure the app

Go to **Desk → WhatsApp Gateway Settings** and fill in every field marked required.
See [configuration.md](configuration.md) for what each field means.

## 4. Point Meta at your webhook

See [meta-setup.md](meta-setup.md).

## 5. Test

In the Settings page click **Test Connection**. You should see a ✅ with your WhatsApp Business account display name.

Send `hi` from your personal WhatsApp to the business number — you should get the main menu back.

## Troubleshooting

| Symptom                               | Likely cause                                           |
|---------------------------------------|--------------------------------------------------------|
| Webhook verification fails in Meta UI | Verify Token mismatch — must be identical both sides   |
| 403 on incoming messages              | App Secret wrong — signature can't be verified         |
| Bot never replies                     | Phone whitelist is set and your number isn't in it     |
| Voice note ignored                    | `ffmpeg` not installed or `Enable Voice` is off        |
| Record created but owner is wrong     | Bot User not set, falling back to Administrator        |

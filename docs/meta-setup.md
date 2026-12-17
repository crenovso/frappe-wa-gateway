# Meta WhatsApp Cloud API — step-by-step

This is the part most people get stuck on. Do it once, correctly, and never again.

## 0. What you need before you start

- A Meta Business account ([business.facebook.com](https://business.facebook.com/))
- A phone number that is **not** currently registered on the WhatsApp or WhatsApp Business app (if it is, delete the account from the app first)
- Your Frappe site reachable at an HTTPS URL (Let's Encrypt is fine). Localhost won't work — use [ngrok](https://ngrok.com/) for dev.

## 1. Create a Meta app

1. Go to [developers.facebook.com/apps](https://developers.facebook.com/apps)
2. **Create App** → choose **Business** type → name it something like `Acme WA Gateway`
3. On the app dashboard, **Add product → WhatsApp → Set up**

## 2. Get your credentials

You now have a test app with a free test phone number. In the left sidebar under **WhatsApp**, open **API Setup**.

Copy:

- **Phone Number ID** — a long number near the top
- **WhatsApp Business Account ID** — just below
- **Temporary access token** — valid 24 hours (we'll replace this)

Paste these into **WhatsApp Gateway Settings** in Frappe:

| Frappe field       | Meta source                        |
|--------------------|------------------------------------|
| Phone Number ID    | API Setup → Phone number ID        |
| Access Token       | API Setup → Temporary access token |
| App Secret         | App Dashboard → App settings → Basic → App Secret |

## 3. Replace the temporary token with a permanent one

The 24-hour token is only for testing. For production:

**Option A — System User (recommended):**
1. [business.facebook.com](https://business.facebook.com/) → Settings → Users → **System Users** → Add
2. Give them **Admin** role
3. **Assign Assets** → pick your WhatsApp Business Account → full control
4. Click **Generate New Token** → select your app → tick `whatsapp_business_messaging` and `whatsapp_business_management` → **Never Expire**
5. Copy the token into Frappe's **Access Token** field

**Option B — App token:**
Works, but expires after 60 days and must be rotated.

## 4. Configure the webhook

In Meta's app dashboard → **WhatsApp → Configuration → Webhook → Edit**:

- **Callback URL:**
  ```
  https://your-site.com/api/method/whatsapp_gateway.api.webhook.webhook
  ```
- **Verify Token:** any string you like — paste the **same** string into Frappe's **Verify Token** field first, save, then click **Verify and Save** in Meta

If verification fails:
- The Verify Token must be identical on both sides (whitespace matters)
- Your site must respond to GET within 10s
- The URL must be HTTPS with a valid cert (self-signed won't work)

Once verified, under **Webhook fields** subscribe to: **`messages`** ✅

## 5. Register your business number

If you want to receive on your own number (not Meta's test number):

1. **API Setup → Add phone number**
2. Verify ownership by SMS or voice call
3. Set a display name (Meta will review it — 1–3 days)

## 6. Try it

Send `hi` from your personal WhatsApp to the business number.
Watch Frappe's **WhatsApp Message Log** list view — you should see the message arrive.

## Common failure modes

| Error in Meta logs                                         | Cause                                              |
|------------------------------------------------------------|----------------------------------------------------|
| `Webhook verification failed`                              | Verify Token mismatch, or endpoint not HTTPS       |
| `Signature validation failed`                              | App Secret missing or wrong                        |
| `(#100) The parameter messaging_product is required`       | Access Token missing / wrong Phone Number ID       |
| `Recipient phone number not in allowed list`               | On test number, you must whitelist each test recipient first |

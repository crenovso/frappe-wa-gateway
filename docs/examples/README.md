# Example DocType configurations

Ready-to-import `WhatsApp DocType Config` records for the most common use cases.

## How to import

```bash
cd ~/frappe-bench
bench --site your-site import-doc apps/whatsapp_gateway/docs/examples/lead_config.json
```

Or in Frappe Desk:
**Menu → Settings → File → Upload → import-doc** → pick the JSON file.

After import, open the record in Desk and click **Auto-Generate Fields from DocType** to refresh the field list against your actual (possibly customized) DocType.

## Included examples

| File | DocType | Use case |
|------|---------|----------|
| [lead_config.json](lead_config.json) | `Lead` | Sales team logging a new lead from the field |
| [customer_config.json](customer_config.json) | `Customer` | Walk-in customer self-registration |
| [todo_config.json](todo_config.json) | `ToDo` | Anyone creating a task for themselves |

## Customizing

Each example only covers the most common fields. After import:
1. Open the record
2. Click **Auto-Generate Fields from DocType** to detect every available field on *your* DocType (including custom fields)
3. Edit questions, add `validation_regex`, or `skip_field` what you don't need

## Contributing your own

Have a working config for `Patient`, `Sales Invoice`, `Service Request` or any other DocType? Open a PR against this folder. Good examples are the fastest way for new users to see the value.

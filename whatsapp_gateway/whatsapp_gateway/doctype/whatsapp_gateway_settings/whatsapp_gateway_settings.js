frappe.ui.form.on('WhatsApp Gateway Settings', {
    refresh(frm) {
        frm.add_custom_button(__('Test Connection'), function() {
            frappe.call({
                method: 'whatsapp_gateway.api.utils.test_connection',
                freeze: true,
                freeze_message: __('Testing WhatsApp API connection...'),
                callback: function(r) {
                    if (r.message && r.message.success) {
                        frappe.msgprint({
                            title: __('Connection Successful ✅'),
                            message: __('Phone: {0}<br>Name: {1}', [r.message.phone, r.message.name]),
                            indicator: 'green'
                        });
                    } else {
                        frappe.msgprint({
                            title: __('Connection Failed ❌'),
                            message: r.message ? r.message.error : __('Unknown error'),
                            indicator: 'red'
                        });
                    }
                }
            });
        });

        frm.add_custom_button(__('View Dashboard'), function() {
            frappe.call({
                method: 'whatsapp_gateway.api.utils.get_conversation_stats',
                callback: function(r) {
                    if (r.message) {
                        let d = r.message;
                        let top_dt = (d.top_doctypes || []).map(t => `${t.target_doctype}: ${t.count}`).join('<br>');
                        frappe.msgprint({
                            title: __('WhatsApp Gateway Dashboard'),
                            message: `
                                <div style="font-size:14px;">
                                <b>${__('Conversations')}</b><br>
                                📊 ${__('Total')}: ${d.total}<br>
                                🟢 ${__('Active')}: ${d.active}<br>
                                ✅ ${__('Completed')}: ${d.completed}<br>
                                ❌ ${__('Cancelled')}: ${d.cancelled}<br>
                                ⏰ ${__('Expired')}: ${d.expired}<br><br>
                                <b>${__('Other')}</b><br>
                                👥 ${__('Contacts')}: ${d.contacts}<br>
                                💬 ${__('Messages')}: ${d.messages}<br><br>
                                <b>${__('Top DocTypes')}</b><br>
                                ${top_dt || __('None yet')}
                                </div>
                            `,
                            wide: true
                        });
                    }
                }
            });
        });

        // Webhook URL info
        let site = window.location.origin;
        frm.set_intro(__('Webhook URL: {0}/api/method/whatsapp_gateway.api.webhook.webhook', [site]));
    }
});

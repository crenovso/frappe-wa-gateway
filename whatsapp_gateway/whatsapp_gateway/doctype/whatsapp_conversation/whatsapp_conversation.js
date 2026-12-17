frappe.ui.form.on('WhatsApp Conversation', {
    refresh(frm) {
        // Auto-refresh active conversations every 10 seconds
        if (frm.doc.status === 'active') {
            frm.add_custom_button(__('Cancel Conversation'), function() {
                frappe.confirm(__('Cancel this active conversation?'), function() {
                    frm.set_value('status', 'cancelled');
                    frm.set_value('state', 'CANCELLED');
                    frm.save();
                });
            }, __('Actions'));

            // Auto-refresh
            if (frm._chat_interval) clearInterval(frm._chat_interval);
            frm._chat_interval = setInterval(function() {
                if (frm.doc.status === 'active') {
                    frm.reload_doc();
                } else {
                    clearInterval(frm._chat_interval);
                }
            }, 10000);
        }

        // Show message count
        frappe.call({
            method: 'frappe.client.get_count',
            args: {
                doctype: 'WhatsApp Message Log',
                filters: { conversation: frm.doc.name }
            },
            callback: function(r) {
                if (r.message) {
                    frm.dashboard.add_indicator(
                        __('Messages: {0}', [r.message]),
                        r.message > 0 ? 'blue' : 'grey'
                    );
                }
            }
        });

        // Duration display
        if (frm.doc.duration_seconds) {
            let mins = Math.floor(frm.doc.duration_seconds / 60);
            let secs = frm.doc.duration_seconds % 60;
            frm.dashboard.add_indicator(
                __('Duration: {0}m {1}s', [mins, secs]),
                'green'
            );
        }

        // Status color
        let colors = {
            'active': 'blue',
            'completed': 'green',
            'cancelled': 'orange',
            'expired': 'grey',
            'error': 'red'
        };
        frm.dashboard.add_indicator(
            frm.doc.status.toUpperCase(),
            colors[frm.doc.status] || 'grey'
        );
    },

    onload(frm) {
        // Open chat section by default
        frm.toggle_display('sb_chat', true);
    },

    before_unload(frm) {
        if (frm._chat_interval) {
            clearInterval(frm._chat_interval);
        }
    }
});

// List View
frappe.listview_settings['WhatsApp Conversation'] = {
    get_indicator(doc) {
        const colors = {
            'active': [__('Active'), 'blue'],
            'completed': [__('Completed'), 'green'],
            'cancelled': [__('Cancelled'), 'orange'],
            'expired': [__('Expired'), 'grey'],
            'error': [__('Error'), 'red'],
        };
        return colors[doc.status] || [doc.status, 'grey'];
    }
};

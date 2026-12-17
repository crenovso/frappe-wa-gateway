frappe.ui.form.on('WhatsApp Contact', {
    refresh(frm) {
        if (!frm.is_new()) {
            // Button: View Conversations
            frm.add_custom_button(__('View Conversations'), function() {
                frappe.set_route('List', 'WhatsApp Conversation', {
                    phone_number: frm.doc.phone_number
                });
            });

            // Button: View Messages
            frm.add_custom_button(__('View Messages'), function() {
                frappe.set_route('List', 'WhatsApp Message Log', {
                    phone_number: frm.doc.phone_number
                });
            });

            // Button: Block/Unblock
            if (frm.doc.is_blocked) {
                frm.add_custom_button(__('Unblock'), function() {
                    frm.set_value('is_blocked', 0);
                    frm.save();
                }, __('Actions'));
            } else {
                frm.add_custom_button(__('Block'), function() {
                    frappe.confirm(__('Block this contact from using the bot?'), function() {
                        frm.set_value('is_blocked', 1);
                        frm.save();
                    });
                }, __('Actions'));
            }
        }
    }
});

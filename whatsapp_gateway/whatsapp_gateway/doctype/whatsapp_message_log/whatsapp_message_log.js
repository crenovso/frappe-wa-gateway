frappe.listview_settings['WhatsApp Message Log'] = {
    get_indicator(doc) {
        const colors = {
            'sent': [__('Sent'), 'blue'],
            'delivered': [__('Delivered'), 'blue'],
            'read': [__('Read'), 'green'],
            'failed': [__('Failed'), 'red'],
            'received': [__('Received'), 'orange'],
        };
        return colors[doc.status] || [doc.status, 'grey'];
    },

    formatters: {
        direction(val) {
            return val === 'inbound' ? '📥 ' + val : '📤 ' + val;
        }
    }
};

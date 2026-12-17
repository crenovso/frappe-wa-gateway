frappe.ui.form.on('WhatsApp DocType Config', {
    refresh(frm) {
        // Add auto-generate button
        if (frm.doc.doctype_name) {
            frm.add_custom_button(__('Auto-Generate Fields'), function() {
                if (frm.doc.fields_config && frm.doc.fields_config.length > 0) {
                    frappe.confirm(
                        __('This will replace all existing field configurations. Continue?'),
                        function() {
                            _auto_generate(frm);
                        }
                    );
                } else {
                    _auto_generate(frm);
                }
            }, __('Actions'));

            frm.add_custom_button(__('Preview Flow'), function() {
                _preview_flow(frm);
            }, __('Actions'));
        }
    },

    auto_generate_btn(frm) {
        if (!frm.doc.doctype_name) {
            frappe.msgprint(__('Please select a DocType first'));
            return;
        }
        _auto_generate(frm);
    },

    doctype_name(frm) {
        if (frm.doc.doctype_name && (!frm.doc.fields_config || frm.doc.fields_config.length === 0)) {
            frappe.confirm(
                __('Auto-generate field configurations for {0}?', [frm.doc.doctype_name]),
                function() {
                    _auto_generate(frm);
                }
            );
        }
    }
});

function _auto_generate(frm) {
    frappe.call({
        method: 'auto_generate_fields',
        doc: frm.doc,
        freeze: true,
        freeze_message: __('Generating field configurations...'),
        callback: function(r) {
            frm.reload_doc();
            frappe.show_alert({
                message: __('Generated {0} field configurations', [r.message]),
                indicator: 'green'
            });
        }
    });
}

function _preview_flow(frm) {
    if (!frm.doc.fields_config || frm.doc.fields_config.length === 0) {
        frappe.msgprint(__('No fields configured yet'));
        return;
    }

    let lang = 'ar';
    let fields = frm.doc.fields_config
        .filter(f => !f.skip_field)
        .sort((a, b) => (a.display_order || 0) - (b.display_order || 0));

    let html = '<div style="max-width:400px; margin:auto; font-family:sans-serif;">';
    html += '<div style="background:#25D366;color:white;padding:12px;border-radius:8px 8px 0 0;text-align:center;">';
    html += '<strong>📱 WhatsApp Flow Preview</strong></div>';
    html += '<div style="background:#ECE5DD;padding:12px;min-height:200px;">';

    // Welcome
    html += _bubble('bot', frm.doc.greeting_message_ar || frm.doc.greeting_message_en || '👋 مرحباً');

    fields.forEach(function(f, i) {
        let question = f.label_ar || f.label_en || f.fieldname;
        let hint = f.hint_ar || f.hint_en || '';
        let msg = `(${i+1}/${fields.length}) ${question}`;
        if (hint) msg += `\n💡 ${hint}`;
        html += _bubble('bot', msg);

        if (f.default_value) {
            html += _bubble('user', `[Auto: ${f.default_value}]`);
        } else {
            html += _bubble('user', `[${f.fieldtype_display || 'text'} input]`);
        }
    });

    html += _bubble('bot', '📋 ملخص البيانات...');
    html += _bubble('bot', '✅ تأكيد / ❌ إلغاء');
    html += _bubble('user', '✅ تأكيد');
    html += _bubble('bot', frm.doc.completion_message_ar || '✅ تم التسجيل بنجاح!');

    html += '</div></div>';

    frappe.msgprint({
        title: __('Flow Preview: {0}', [frm.doc.label_ar || frm.doc.doctype_name]),
        message: html,
        wide: true
    });
}

function _bubble(who, text) {
    let align = who === 'bot' ? 'left' : 'right';
    let bg = who === 'bot' ? '#FFFFFF' : '#DCF8C6';
    let margin = who === 'bot' ? 'margin-right:40px' : 'margin-left:40px';
    return `<div style="text-align:${align};margin:6px 0;">
        <div style="display:inline-block;background:${bg};padding:8px 12px;border-radius:8px;max-width:85%;text-align:left;${margin};white-space:pre-wrap;font-size:13px;">
            ${frappe.utils.escape_html(text)}
        </div>
    </div>`;
}

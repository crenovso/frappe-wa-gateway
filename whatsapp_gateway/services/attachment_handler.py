"""
Attachment handler.
Downloads WhatsApp media (images, files) and saves them to Frappe's file system.
"""

import contextlib
import os

import frappe

from whatsapp_gateway.services import whatsapp_api

MIME_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "application/pdf": ".pdf",
    "audio/ogg": ".ogg",
    "audio/mpeg": ".mp3",
    "video/mp4": ".mp4",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
}


def save_media_to_frappe(
    media_id,
    filename_prefix="wa_upload",
    attached_to_doctype=None,
    attached_to_name=None,
):
    """
    Download media from WhatsApp and save it as a Frappe File.
    Returns the file URL (e.g. /files/wa_upload_abc123.jpg)
    """
    # Download from WhatsApp
    local_path = whatsapp_api.download_media(media_id)
    if not local_path or not os.path.exists(local_path):
        return None

    # Determine filename
    ext = os.path.splitext(local_path)[1] or ".bin"
    fname = f"{filename_prefix}_{media_id[:12]}{ext}"

    try:
        with open(local_path, "rb") as f:
            content = f.read()

        file_doc = frappe.get_doc(
            {
                "doctype": "File",
                "file_name": fname,
                "content": content,
                "is_private": 0,
                "attached_to_doctype": attached_to_doctype,
                "attached_to_name": attached_to_name,
            }
        )
        file_doc.flags.ignore_permissions = True
        file_doc.save()
        frappe.db.commit()

        return file_doc.file_url

    except Exception as e:
        frappe.log_error(title="WhatsApp Attachment Error", message=str(e))
        return None

    finally:
        # Cleanup temp file
        if local_path and os.path.exists(local_path):
            with contextlib.suppress(OSError):
                os.remove(local_path)

"""
Voice handler.
Downloads WhatsApp voice messages and transcribes them using faster-whisper.
"""

import contextlib
import os
import subprocess

import frappe

from whatsapp_gateway.services import whatsapp_api

_model = None


def get_model():
    global _model
    if _model is None:
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            frappe.throw("faster-whisper is not installed. Run: ./env/bin/pip install faster-whisper")
        settings = frappe.get_single("WhatsApp Gateway Settings")
        model_size = settings.whisper_model_size or "base"
        cache_dir = os.path.join(frappe.get_site_path(), "private", "whatsapp_whisper_cache")
        os.makedirs(cache_dir, exist_ok=True)
        _model = WhisperModel(model_size, device="cpu", compute_type="int8", download_root=cache_dir)
    return _model


def transcribe_voice(audio_file_path):
    model = get_model()
    segments, info = model.transcribe(audio_file_path, beam_size=5)
    text = " ".join([segment.text for segment in segments]).strip()
    return {
        "text": text,
        "language": info.language,
        "confidence": info.language_probability,
    }


def convert_to_wav(input_path):
    wav_path = input_path.rsplit(".", 1)[0] + ".wav"
    try:
        subprocess.run(
            ["ffmpeg", "-i", input_path, "-ar", "16000", "-ac", "1", "-y", wav_path],
            capture_output=True,
            check=True,
            timeout=60,
        )
    except FileNotFoundError:
        frappe.throw("ffmpeg is not installed. Run: sudo apt install ffmpeg")
    except subprocess.CalledProcessError as e:
        frappe.log_error(title="FFmpeg Error", message=e.stderr.decode())
        frappe.throw("Failed to convert audio file")
    return wav_path


def handle_voice_message(media_id):
    """Download and transcribe a WhatsApp voice message. Returns the text."""
    file_path = None
    wav_path = None
    try:
        file_path = whatsapp_api.download_media(media_id)
        wav_path = convert_to_wav(file_path)
        result = transcribe_voice(wav_path)
        return result["text"]
    finally:
        for path in (file_path, wav_path):
            if path and os.path.exists(path):
                with contextlib.suppress(OSError):
                    os.remove(path)

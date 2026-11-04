import io
import re
import os
import base64
import secrets
import hashlib
from datetime import timedelta
from django.utils import timezone
from django.conf import settings
import qrcode
from apps.uploads.models import MobileUploadSession

def generate_upload_token() -> tuple[str, str]:
    """Generates a secure 32-byte URL-safe raw token and its SHA-256 hash."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
    return raw_token, token_hash

def hash_token(raw_token: str) -> str:
    """Computes SHA-256 hash of a raw token."""
    return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()

def generate_qr_data_url(url: str) -> str:
    """Generates a base64 encoded PNG data URL for a given URL."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=3,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#104E49", back_color="#FFFFFF") # Deep brand teal color!
    
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    b64_str = base64.b64encode(buffer.getvalue()).decode('utf-8')
    return f"data:image/png;base64,{b64_str}"

def sanitize_filename(filename: str) -> str:
    """Sanitizes filename against path traversal and unsafe characters."""
    base = os.path.basename(filename)
    clean = re.sub(r'[^a-zA-Z0-9_\-\. ]', '_', base)
    return clean[:120] if len(clean) > 120 else clean


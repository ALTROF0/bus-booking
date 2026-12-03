import os
import secrets

from flask import current_app
from werkzeug.datastructures import FileStorage


MAX_PRIVATE_UPLOAD_SIZE = 5 * 1024 * 1024
SIGNATURES = {
    ".pdf": lambda data: data.startswith(b"%PDF-"),
    ".jpg": lambda data: data.startswith(b"\xff\xd8\xff"),
    ".jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
    ".png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
}


def save_private_upload(upload: FileStorage) -> str:
    extension = os.path.splitext(upload.filename or "")[1].lower()
    signature = SIGNATURES.get(extension)
    if signature is None:
        raise ValueError("Upload a PDF, JPG, or PNG document.")
    data = upload.stream.read(MAX_PRIVATE_UPLOAD_SIZE + 1)
    if len(data) > MAX_PRIVATE_UPLOAD_SIZE:
        raise ValueError("Documents must be 5 MB or smaller.")
    if not data or not signature(data):
        raise ValueError("The uploaded file does not match its file type.")

    filename = f"{secrets.token_hex(16)}{extension}"
    directory = current_app.config["PRIVATE_UPLOAD_FOLDER"]
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, filename), "xb") as document:
        document.write(data)
    return filename

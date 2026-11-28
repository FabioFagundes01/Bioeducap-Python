"""Decodificacao de QR Code a partir de bytes de imagem (JPEG/PNG)."""
from __future__ import annotations


def decode_qr(image_bytes: bytes) -> str | None:
    """Retorna o texto do QR Code encontrado na imagem, ou None."""
    try:
        import cv2
        import numpy as np
    except ImportError:  # opencv indisponivel: o app oferece entrada manual do codigo
        return None
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return None
    text, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
    return text or None


def is_available() -> bool:
    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
        return True
    except ImportError:
        return False

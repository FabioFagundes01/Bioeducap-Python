"""Decodificacao de QR Code a partir de bytes de imagem (JPEG/PNG)."""
from __future__ import annotations

_MAX_SIDE = 720  # reduzir acelera a deteccao sem perder QR de tamanho normal
_detector = None


def decode_qr(image_bytes: bytes) -> str | None:
    """Retorna o texto do QR Code encontrado na imagem, ou None."""
    global _detector
    try:
        import cv2
        import numpy as np
    except ImportError:  # opencv indisponivel: o app oferece entrada manual do codigo
        return None
    if not image_bytes:
        return None
    try:
        img = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        if img is None:
            return None
        side = max(img.shape)
        if side > _MAX_SIDE:
            scale = _MAX_SIDE / side
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        if _detector is None:
            _detector = cv2.QRCodeDetector()
        text, _, _ = _detector.detectAndDecode(img)
    except cv2.error:  # frame corrompido/parcial da camera: ignora e tenta o proximo
        return None
    return text or None


def is_available() -> bool:
    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
        return True
    except ImportError:
        return False

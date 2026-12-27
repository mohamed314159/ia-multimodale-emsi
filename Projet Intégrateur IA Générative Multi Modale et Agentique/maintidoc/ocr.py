"""OCR local (RapidOCR, ONNX) : lit le texte des scans, schémas et photos."""

import threading
from functools import lru_cache

import numpy as np
from PIL import Image

_verrou = threading.Lock()


@lru_cache(maxsize=1)
def _moteur():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR()


def liberer() -> None:
    with _verrou:
        _moteur.cache_clear()


def lire(image: Image.Image, confiance: float = 0.5) -> str:
    """Texte de l'image, une ligne par zone détectée ; les zones douteuses sont ignorées."""
    with _verrou:
        resultat, _ = _moteur()(np.asarray(image.convert("RGB"))[:, :, ::-1])
    return "\n".join(texte for _, texte, score in resultat or [] if float(score) >= confiance)

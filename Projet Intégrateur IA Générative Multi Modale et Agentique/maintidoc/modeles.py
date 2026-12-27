"""Modèles locaux en ONNX quantifié (int8), sans torch, chargés au premier usage.

- BGE-M3 : embeddings du texte, multilingue, 1024 dimensions
- CLIP ViT-B/32 : embeddings des images, 512 dimensions
- CLIP multilingue : place une question en français dans l'espace des images
- mMiniLM multilingue : reranker (note une paire question / passage)
"""

import gc
import json
import struct
import threading
from functools import lru_cache

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from PIL import Image
from tokenizers import Tokenizer

_verrou = threading.Lock()


def _session(depot: str, fichier: str) -> ort.InferenceSession:
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    options.enable_cpu_mem_arena = False  # rend la mémoire après chaque appel
    return ort.InferenceSession(hf_hub_download(depot, fichier), options, providers=["CPUExecutionProvider"])


def _tokeniseur(depot: str, longueur: int) -> Tokenizer:
    t = Tokenizer.from_file(hf_hub_download(depot, "tokenizer.json"))
    t.enable_truncation(longueur)
    t.enable_padding()
    return t


def _entrees(session, encodages) -> dict:
    toutes = {
        "input_ids": np.array([e.ids for e in encodages], dtype=np.int64),
        "attention_mask": np.array([e.attention_mask for e in encodages], dtype=np.int64),
        "token_type_ids": np.array([e.type_ids for e in encodages], dtype=np.int64),
    }
    return {i.name: toutes[i.name] for i in session.get_inputs()}


def _normer(v: np.ndarray) -> np.ndarray:
    return v / np.clip(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9, None)


@lru_cache(maxsize=1)
def _bge():
    return _session("Xenova/bge-m3", "onnx/model_int8.onnx"), _tokeniseur("Xenova/bge-m3", 1024)


def vecteurs_texte(textes: list[str], lot: int = 4) -> list[list[float]]:
    """BGE-M3 : le vecteur est celui du premier jeton (CLS), normalisé."""
    with _verrou:
        session, tok = _bge()
        sorties: list = [None] * len(textes)
        ordre = sorted(range(len(textes)), key=lambda i: len(textes[i]))  # longueurs voisines ensemble : moins de remplissage
        for i in range(0, len(ordre), lot):
            groupe = ordre[i:i + lot]
            y = session.run(None, _entrees(session, tok.encode_batch([textes[j] for j in groupe])))[0]
            for j, v in zip(groupe, _normer(y[:, 0] if y.ndim == 3 else y).tolist()):
                sorties[j] = v
    return sorties


@lru_cache(maxsize=1)
def _clip_image():
    return _session("Qdrant/clip-ViT-B-32-vision", "model.onnx")


def _pixels(image: Image.Image) -> np.ndarray:
    image = image.convert("RGB")
    r = 224 / min(image.size)
    image = image.resize((max(224, round(image.width * r)), max(224, round(image.height * r))), Image.BICUBIC)
    g, h = (image.width - 224) // 2, (image.height - 224) // 2
    x = np.asarray(image.crop((g, h, g + 224, h + 224)), dtype=np.float32) / 255
    x = (x - [0.48145466, 0.4578275, 0.40821073]) / [0.26862954, 0.26130258, 0.27577711]
    return x.transpose(2, 0, 1).astype(np.float32)


def vecteur_image(image: Image.Image) -> list[float]:
    with _verrou:
        session = _clip_image()
        y = session.run(None, {session.get_inputs()[0].name: _pixels(image)[None]})[0]
    return _normer(y)[0].tolist()


CLIP_TEXTE = "sentence-transformers/clip-ViT-B-32-multilingual-v1"


def _safetensors(chemin: str) -> dict[str, np.ndarray]:
    donnees = open(chemin, "rb").read()
    n = struct.unpack("<Q", donnees[:8])[0]
    entete = json.loads(donnees[8:8 + n])
    return {k: np.frombuffer(donnees[8 + n:][slice(*v["data_offsets"])], dtype=np.float32).reshape(v["shape"])
            for k, v in entete.items() if k != "__metadata__"}


@lru_cache(maxsize=1)
def _clip_texte():
    projection = _safetensors(hf_hub_download(CLIP_TEXTE, "2_Dense/model.safetensors"))["linear.weight"]
    return _session(CLIP_TEXTE, "onnx/model_quint8_avx2.onnx"), _tokeniseur(CLIP_TEXTE, 128), projection


def vecteur_texte_clip(texte: str) -> list[float]:
    """Moyenne des jetons puis projection vers les 512 dimensions de CLIP."""
    with _verrou:
        session, tok, projection = _clip_texte()
        entrees = _entrees(session, tok.encode_batch([texte]))
        y = session.run(None, entrees)[0]
    masque = entrees["attention_mask"][..., None]
    return _normer(((y * masque).sum(1) / masque.sum(1)) @ projection.T)[0].tolist()


RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"


@lru_cache(maxsize=1)
def _reranker():
    return _session(RERANKER, "onnx/model_quint8_avx2.onnx"), _tokeniseur(RERANKER, 384)


def liberer(*noms: str) -> None:
    """Décharge des modèles : pendant l'indexation, un seul gros modèle reste en mémoire."""
    connus = {"bge": _bge, "clip_image": _clip_image, "clip_texte": _clip_texte, "reranker": _reranker}
    with _verrou:
        for nom in noms:
            connus[nom].cache_clear()
    gc.collect()


def scores_reranker(question: str, passages: list[str]) -> list[float]:
    if not passages:
        return []
    with _verrou:
        session, tok = _reranker()
        y = session.run(None, _entrees(session, tok.encode_batch([(question, p) for p in passages])))[0]
    return y.reshape(-1).tolist()

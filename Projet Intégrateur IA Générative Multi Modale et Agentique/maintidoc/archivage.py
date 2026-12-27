"""Copie des documents initiaux et des images dans MinIO, si MINIO_ENDPOINT est défini (profil « suivi »)."""

import logging
import os
from pathlib import Path

from . import config

journal = logging.getLogger("maintidoc")


def archiver(fichiers: list[Path]) -> int:
    adresse = os.getenv("MINIO_ENDPOINT")
    if not adresse or not fichiers:
        return 0
    try:
        from minio import Minio
        client = Minio(adresse, os.getenv("MINIO_USER", "maintidoc"), os.getenv("MINIO_PASSWORD", ""), secure=False)
        if not client.bucket_exists("maintidoc"):
            client.make_bucket("maintidoc")
        for f in fichiers:
            client.fput_object("maintidoc", f.relative_to(config.DATA).as_posix(), str(f))
        return len(fichiers)
    except Exception as erreur:
        journal.warning("MinIO non joint : %s", type(erreur).__name__)
        return 0

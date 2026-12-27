"""PostgreSQL : historique, problèmes, tickets, documents indexés, corrections de labels, sessions."""

import json
from functools import lru_cache

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from . import config
from .catalogue import EQUIPEMENTS

SCHEMA = """
CREATE TABLE IF NOT EXISTS equipements(
  id TEXT PRIMARY KEY, modele TEXT NOT NULL, famille TEXT NOT NULL, zone TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS historique(
  id SERIAL PRIMARY KEY, equipement_id TEXT NOT NULL REFERENCES equipements(id), jour DATE NOT NULL,
  intervention TEXT NOT NULL, UNIQUE(equipement_id, jour, intervention));
CREATE TABLE IF NOT EXISTS problemes(
  id SERIAL PRIMARY KEY, origine TEXT NOT NULL CHECK(origine IN ('ia','technicien')), equipement_id TEXT,
  titre TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', sources JSONB NOT NULL DEFAULT '[]',
  cree_le TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS tickets(
  id SERIAL PRIMARY KEY, equipement_id TEXT NOT NULL REFERENCES equipements(id), titre TEXT NOT NULL,
  description TEXT NOT NULL, priorite TEXT NOT NULL DEFAULT 'moyenne', statut TEXT NOT NULL DEFAULT 'ouvert',
  probleme_id INTEGER REFERENCES problemes(id) ON DELETE SET NULL, cle_idempotence TEXT UNIQUE NOT NULL,
  approuve_par TEXT NOT NULL, cree_le TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS documents(
  famille TEXT, nom TEXT, empreinte TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1, morceaux INTEGER NOT NULL,
  indexe_le TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY(famille, nom));
CREATE TABLE IF NOT EXISTS labels_corriges(
  element_id TEXT PRIMARY KEY, labels JSONB NOT NULL, corrige_le TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS sessions(
  jeton TEXT PRIMARY KEY, utilisateur TEXT NOT NULL, expire_le TIMESTAMPTZ NOT NULL);
CREATE TABLE IF NOT EXISTS conversations(
  id SERIAL PRIMARY KEY, fil TEXT NOT NULL, canal TEXT NOT NULL, question TEXT NOT NULL, reponse JSONB NOT NULL,
  duree_ms INTEGER NOT NULL, cree_le TIMESTAMPTZ NOT NULL DEFAULT now());
"""


@lru_cache(maxsize=1)
def pool() -> ConnectionPool:
    p = ConnectionPool(config.PG_DSN, min_size=1, max_size=6, kwargs={"row_factory": dict_row, "autocommit": True}, open=True)
    p.wait(timeout=20)
    return p


def lire(sql: str, *valeurs) -> list[dict]:
    with pool().connection() as c:
        return c.execute(sql, valeurs).fetchall()


def ecrire(sql: str, *valeurs) -> dict | None:
    """Exécute et renvoie la première ligne s'il y a un RETURNING."""
    with pool().connection() as c:
        curseur = c.execute(sql, valeurs)
        return curseur.fetchone() if curseur.description else None


def initialiser() -> None:
    """Crée les tables et remplit les équipements et l'historique de démonstration (sans doublon)."""
    with pool().connection() as c, c.transaction():
        c.execute("SELECT pg_advisory_xact_lock(4242)")
        c.execute(SCHEMA)
        for n, e in enumerate(EQUIPEMENTS):
            c.execute("INSERT INTO equipements VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                      (e["id"], e["modele"], e["famille"], e["zone"]))
            _, _, symptome, _, action, piece = e["pannes"][0]
            for jour, texte in [(f"2026-0{3 + n % 5}-1{n}", f"Constat : {symptome}. Action : {action} (pièce {piece})."),
                                (f"2026-10-0{n + 1}", "Maintenance préventive : inspection et contrôle des réglages.")]:
                c.execute("INSERT INTO historique(equipement_id,jour,intervention) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                          (e["id"], jour, texte))


def corrections() -> dict[str, dict]:
    return {l["element_id"]: l["labels"] for l in lire("SELECT element_id, labels FROM labels_corriges")}


def enregistrer_correction(element_id: str, labels: dict) -> None:
    ecrire("INSERT INTO labels_corriges(element_id,labels) VALUES (%s,%s) "
           "ON CONFLICT (element_id) DO UPDATE SET labels=EXCLUDED.labels, corrige_le=now()",
           element_id, json.dumps(labels, ensure_ascii=False))

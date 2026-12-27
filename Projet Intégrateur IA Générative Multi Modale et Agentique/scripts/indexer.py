"""Indexe tout ce qui est nouveau ou modifié dans data/ (l'API le fait aussi toute seule).

    uv run python scripts/indexer.py
"""

import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")
logging.basicConfig(level=logging.WARNING, format="%(message)s", stream=sys.stdout)
logging.getLogger("maintidoc").setLevel(logging.INFO)

from maintidoc import bdd, indexation

debut = time.time()
bdd.initialiser()
bilan = indexation.synchroniser()
for cle, valeurs in bilan.items():
    print(cle, ":", len(valeurs))
    if cle != "indexes":
        for v in valeurs:
            print("   ", v)
print(f"Terminé en {time.time() - debut:.0f} s")
sys.exit(1 if bilan["erreurs"] else 0)

"""Surveille data/*/document initial et relance l'indexation quand un document arrive, change ou disparaît."""

import logging
import threading

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer
from watchdog.observers.polling import PollingObserver

from . import config, indexation

journal = logging.getLogger("maintidoc")


class Surveillant(FileSystemEventHandler):
    def __init__(self):
        self.reveil, self.fin = threading.Event(), threading.Event()
        self.etat = {"en_cours": False, "dernier_bilan": None}
        self.reveil.set()  # synchronisation au démarrage

    def on_any_event(self, evenement):
        chemins = f"{evenement.src_path}|{getattr(evenement, 'dest_path', '')}"
        if evenement.event_type in ("created", "modified", "moved", "deleted") and config.INITIAL in chemins:
            self.reveil.set()

    def boucle(self):
        while not self.fin.is_set():
            self.reveil.wait()
            if self.fin.wait(3):  # laisse la copie du fichier se terminer
                break
            self.reveil.clear()
            self.etat["en_cours"] = True
            try:
                self.etat["dernier_bilan"] = indexation.synchroniser()
            except Exception as erreur:
                journal.exception("Synchronisation impossible")
                self.etat["dernier_bilan"] = {"erreurs": [str(erreur)]}
            self.etat["en_cours"] = False

    def demarrer(self, par_sondage: bool = False):
        """par_sondage : dans Docker sous Windows, les événements de fichiers ne traversent pas le volume."""
        config.DATA.mkdir(exist_ok=True)
        self.observateur = PollingObserver(timeout=10) if par_sondage else Observer()
        self.observateur.schedule(self, str(config.DATA), recursive=True)
        self.observateur.start()
        threading.Thread(target=self.boucle, daemon=True).start()
        return self

    def arreter(self):
        self.fin.set()
        self.reveil.set()
        self.observateur.stop()

"""Envoie les mesures à MLflow par son API REST, si MLFLOW_URL est défini (profil « suivi » de Docker Compose)."""

import os
import time

import httpx


def enregistrer(nom: str, parametres: dict, mesures: dict) -> None:
    url = os.getenv("MLFLOW_URL")
    if not url:
        return
    try:
        with httpx.Client(base_url=f"{url}/api/2.0/mlflow", timeout=10) as c:
            r = c.get("/experiments/get-by-name", params={"experiment_name": "MaintiDoc"})
            exp = (r.json()["experiment"]["experiment_id"] if r.status_code == 200
                   else c.post("/experiments/create", json={"name": "MaintiDoc"}).raise_for_status().json()["experiment_id"])
            t = int(time.time() * 1000)
            run = c.post("/runs/create", json={"experiment_id": exp, "run_name": nom, "start_time": t}).raise_for_status().json()["run"]["info"]["run_id"]
            c.post("/runs/log-batch", json={"run_id": run, "params": [{"key": k, "value": str(v)} for k, v in parametres.items()],
                   "metrics": [{"key": k, "value": float(v), "timestamp": t, "step": 0} for k, v in mesures.items()]}).raise_for_status()
            c.post("/runs/update", json={"run_id": run, "status": "FINISHED", "end_time": int(time.time() * 1000)}).raise_for_status()
        print("Mesures envoyées à MLflow :", url)
    except Exception as erreur:
        print("MLflow non joint :", type(erreur).__name__)

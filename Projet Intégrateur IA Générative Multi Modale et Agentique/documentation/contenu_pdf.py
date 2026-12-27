"""Contenu du PDF : pour chaque partie du cours, ce qui a été fait dans MaintiDoc."""

import json
from pathlib import Path


def remplir(d, racine: Path) -> None:
    rer = json.loads((racine / "evaluation" / "comparaison_rerankers.json").read_text(encoding="utf-8"))
    from maintidoc.catalogue import EQUIPEMENTS

    d.section("MaintiDoc", ["Assistant documentaire multimodal et agentique pour la maintenance",
                            "Support technique du projet : chaque partie du cours, puis le code écrit pour elle.",
                            "Le code affiché est lu dans les fichiers du projet, il n'est pas recopié à la main."])
    d.texte("Ce que fait l'application", [
        "Un technicien pose une question, avec une photo s'il veut. MaintiDoc cherche dans les manuels, fiches et schémas, puis répond en citant document et page.",
        "Il voit les défauts signalés par l'IA et par lui-même. Un bouton prépare le ticket ; rien n'est créé sans sa validation.",
        "CLIP pose des labels sur les images. Il se trompe : la réponse les annonce et le technicien les corrige.",
        "Un document ajouté dans un dossier est converti, découpé et indexé sans intervention.",
        "Le même assistant répond dans Streamlit, Telegram et Discord."])
    d.flux("Architecture", [
        ("Clients", "Streamlit, Telegram, Discord : tous passent par l'API"), ("API FastAPI", "Clé, sessions, limites d'appels, dépôt de fichiers"),
        ("Graphes LangGraph", "Un graphe pour le chat, un pour les tickets"), ("Serveur MCP", "Historique, tickets ouverts, création approuvée"),
        ("Modèles locaux", "BGE-M3, CLIP, mMiniLM et RapidOCR en ONNX, sans GPU"), ("Azure OpenAI", "gpt-4.1-mini : rédaction, vision, reranking"),
        ("Qdrant", "Vecteurs et métadonnées filtrables"), ("PostgreSQL", "Historique, problèmes, tickets, mémoire du graphe")], fleches=False)
    d.tableau("Du cours au projet", ["Dans le cours", "Dans MaintiDoc", "Fichier"], [
        ["Prompt engineering", "Consignes séparées des données par des balises", "graphe.py, recherche.py"],
        ["RAG avec ChromaDB", "RAG multimodal avec Qdrant", "indexation.py, recherche.py"],
        ["Évaluation (LLM as judge)", "150 prompts vérifiés par règles, nDCG@5 et MRR@10", "tests/, evaluation/"],
        ["Structured output", "Reponse, Brouillon, Requete (Pydantic)", "graphe.py, graphe_ticket.py"],
        ["Memory", "PostgresSaver, une mémoire par conversation", "graphe.py"],
        ["Guardrails", "Injection, données personnelles, secrets", "securite.py"],
        ["LangGraph, Agentic RAG", "Graphe du chat avec boucle agent / outils", "graphe.py"],
        ["Human in the loop", "interrupt avant la création du ticket", "graphe_ticket.py"],
        ["MCP", "Serveur FastMCP et client MultiServerMCPClient", "serveur_mcp.py, client_mcp.py"]], largeurs=[2, 4, 3])

    d.section("Partie 1 : documents et RAG", ["Conversion en PDF, OCR, découpage, labels, embeddings, index Qdrant"])
    d.tableau("Les données", ["Famille", "Équipements", "Documents par équipement"], [
        [f, ", ".join(e["id"] for e in EQUIPEMENTS if e["famille"] == f), "manuel, procédure, fiche de pannes, panneau, schéma, rapport scanné"]
        for f in ("pompes centrifuges", "convoyeurs a bande")],
        notes=["Chaque famille contient « document initial », « conversion » et « document decoupe ».",
               "48 documents générés (le mot genere est dans leur nom) et 2 documents publics trouvés sur le web."])
    d.code("Conversion en PDF", "maintidoc/conversion.py:nom_pdf,convertir", ["Word, Markdown, texte et images deviennent des PDF ; un PDF est copié tel quel."], "Convertir")
    d.code("OCR", "maintidoc/ocr.py", ["RapidOCR lit les scans, schémas et photos en local. Il perd parfois accents et espaces ; la description du modèle de vision complète."], "Lire les images")
    d.code("Découpage", "maintidoc/decoupage.py:_sections,_tableaux,_figures", ["Page par page pour citer la bonne page ; un tableau reste entier ; les figures sont extraites."],
           "Découper", "RecursiveCharacterTextSplitter, page 88")
    d.code("Découpage : métadonnées", "maintidoc/decoupage.py:decouper", ["Chaque morceau est une ligne JSONL : le format garde texte, page, version et labels ensemble."], "Découper")
    d.code("Embeddings", "maintidoc/modeles.py:_session,_entrees,_bge,vecteurs_texte", ["BGE-M3 (1024 dimensions) en version quantifiée int8 : 570 Mo au lieu de 2,3 Go."],
           "Vectoriser le texte", "OpenAIEmbeddings, pages 41 et 89")
    d.code("Index Qdrant", "maintidoc/indexation.py:preparer_collections,texte_a_vectoriser,inserer", ["Deux collections : texte (BGE-M3) et image (CLIP). Les métadonnées indexées servent de filtre."],
           "Indexer", "Chroma.from_documents, page 89")
    d.code("Indexation automatique", "maintidoc/surveillance.py:Surveillant", ["watchdog voit arriver, changer ou disparaître un fichier et relance la synchronisation."], "Surveiller le dossier")
    d.code("Synchronisation", "maintidoc/indexation.py:synchroniser", ["L'empreinte du fichier décide : seul ce qui a changé est refait."], "Surveiller le dossier")

    d.section("Partie 2 : recherche multimodale", ["CLIP multilingue, labels, fusion RRF, reranking, reranker adapté"])
    d.code("CLIP multilingue", "maintidoc/modeles.py:_pixels,vecteur_image,_clip_texte,vecteur_texte_clip", ["Une question en français et une image arrivent dans le même espace de 512 dimensions."], "Vectoriser les images")
    d.code("Labels des images", "maintidoc/labels.py:VOCABULAIRE_IMAGE,labels_image", ["CLIP choisit la phrase la plus proche pour chaque clé. L'équipement et le code viennent de l'OCR."], "Labelliser")
    d.code("Fusion des labels voisins", "maintidoc/labels.py:regrouper", ["« garniture » devient « garniture mécanique ». Les codes avec un chiffre ne sont jamais fusionnés."], "Labelliser")
    d.code("Correction par le technicien", "maintidoc/indexation.py:poser_labels,corriger", ["La correction est gardée dans PostgreSQL : elle revient même si le document est réindexé."], "Labelliser")
    d.code("Vision (VLM)", "maintidoc/vision.py", ["gpt-4.1-mini sur Azure décrit l'image. LLM_PROVIDER=ollama utilise Qwen2.5-VL, à poids ouverts, avec le même code."], "Décrire une image")
    d.code("Reformulation", "maintidoc/recherche.py:Requete,reformuler", ["Les mots du technicien sont rapprochés des labels présents dans la base."], "Rechercher", "zero-shot et consignes, pages 5 à 9")
    d.code("Listes et fusion", "maintidoc/recherche.py:listes,fusionner", ["Jusqu'à quatre listes : texte, labels, image, photo. RRF additionne 1 / (60 + rang)."], "Rechercher")
    d.code("Reranking", "maintidoc/recherche.py:_scores_azure,traits,noter,reranker", ["RERANKER dans .env choisit azure, initial, adapte ou aucun. En cas de panne, l'ordre de la fusion est gardé."], "Rechercher")
    d.code("Reranker adapté", "evaluation/adapter_reranker.py:entrainer", ["Le modèle mMiniLM reste figé ; une couche logistique apprend à le combiner avec les labels. Ce n'est pas un affinage complet, qui demande un GPU."], "Adapter")
    d.tableau("Comparaison des rerankers", ["Reranker", "Questions", "nDCG@5", "MRR@10", "ms par question"],
              [[l["reranker"], l["questions"], l["nDCG@5"], l["MRR@10"], l["ms_par_question"]] for l in rer],
              notes=["Mesuré sur deux équipements jamais vus à l'apprentissage (PC-104 et CB-204).",
                     "Les questions viennent de gabarits : ces scores comparent les méthodes, ils ne prédisent pas l'usage réel."], largeurs=[3, 1, 1, 1, 1.4])

    d.section("Partie 3 : agent, LangGraph et MCP", ["Graphe d'état, outils MCP, validation humaine, doublons"])
    d.flux("Graphe du chat", [("garde", "Masque les données personnelles, bloque les injections connues"), ("analyser_photo", "OCR, vision, labels CLIP, indexation"),
                              ("reformuler", "Question autonome et labels"), ("rechercher", "Listes, fusion, reranking"),
                              ("agent", "Appelle un outil MCP ou rédige la réponse"), ("outils", "Historique, tickets ouverts, puis retour à l'agent"),
                              ("finaliser", "Citations, labels à vérifier, problèmes perçus")], ["La mémoire est dans PostgreSQL, avec un thread_id par conversation."], "LangGraph")
    d.code("État et sortie structurée", "maintidoc/graphe.py:ProblemePercu,Reponse,Etat", [], "State", "TypedDict page 92, structured output page 39")
    d.code("Nœuds", "maintidoc/graphe.py:garde,analyser_photo,reformuler,rechercher", [], "Nodes", "agent_node, page 93")
    d.code("Agent et outils", "maintidoc/graphe.py:agent,outils,suite_agent", ["Trois tours d'outils au maximum, puis le modèle doit répondre."], "Agentic RAG", "ReAct et should_continue, pages 93 à 95")
    d.code("Construire le graphe", "maintidoc/graphe.py:construire,memoire,graphe,repondre", [], "Créer, compiler", "pages 85 et 95, PostgresSaver page 31")
    d.code("Serveur MCP", "serveur_mcp.py", [], "Exposer les outils", "FastMCP, page 139")
    d.code("Client MCP", "maintidoc/client_mcp.py", ["create_ticket n'est jamais montré au modèle : seul le graphe l'appelle, après validation."], "Utiliser les outils", "MultiServerMCPClient, page 141")
    d.flux("Graphe du ticket", [("rediger", "Brouillon à partir du problème et des documents"), ("chercher_doublon", "S'arrête si un ticket ouvert dit la même chose"),
                                ("validation", "interrupt : le technicien approuve, modifie ou refuse"), ("creer", "Jeton signé, puis create_ticket par MCP")], [], "Human in the loop")
    d.code("Validation humaine", "maintidoc/graphe_ticket.py:chercher_doublon,validation,creer", [], "Human in the loop", "interrupt et Command, pages 117 et 118")
    d.code("Jeton d'approbation", "maintidoc/approbation.py", ["Signé, valable dix minutes, lié au titre et au texte exacts : un contenu modifié est refusé."], "Human in the loop")
    d.code("Problèmes et doublons", "maintidoc/problemes.py:_jumeau,ajouter,supprimer_doublons", ["Deux textes de sens proche (cosinus BGE-M3 d'au moins 0,80) sur le même équipement sont des doublons."], "Listes sous le chat")
    d.code("Garde-fous", "maintidoc/securite.py", ["Règles fixes, rapides et prévisibles. Elles ratent des attaques inédites : les consignes et la validation humaine restent la vraie barrière."],
           "Guardrails", "PII page 47, garde-fous personnalisés page 51")

    d.section("Partie 4 : API, clients et déploiement", ["FastAPI, Streamlit, Telegram, Discord, Docker, tests"])
    d.code("API : sessions et chat", "api.py:ouvrir_session,session,_limiter,chat", [], "FastAPI")
    d.code("API : fichiers et labels", "api.py:deposer_document,corriger_labels,fichier", ["Un chemin qui sort de data/ est refusé."], "FastAPI")
    d.code("Interface", "app.py:assistant", [], "Streamlit")
    d.code("Interface : labels", "app.py:formulaire", ["Survoler une valeur la rend modifiable."], "Streamlit")
    for nom, legende in (("labels.jpg", "L'image, et à côté ses labels à corriger."), ("tickets.jpg", "Le problème perçu par l'IA et son ticket, sous le chat.")):
        d.image("Interface : captures", racine / "documentation" / "captures" / nom, [legende], "Streamlit")
    d.code("Bots : logique commune", "bots/commun.py:autorises,Assistant", ["Pour autoriser quelqu'un, ajouter son identifiant dans TELEGRAM_AUTORISES ou DISCORD_AUTORISES."], "Telegram et Discord")
    d.code("Bot Telegram", "bots/telegram_bot.py:envoyer,recevoir,bouton", [], "Telegram et Discord")
    d.code("Bot Discord", "bots/discord_bot.py:Boutons,envoyer,on_message", [], "Telegram et Discord")
    d.code("Docker", "Dockerfile", [], "Déployer")
    d.code("Docker Compose", "docker-compose.yml", ["Profils : app, bots, et suivi pour MinIO et MLflow."], "Déployer")

    for titre, dossier, base in (("Injection", "injection", "prompts d'injection"), ("Intégration", "integration", "prompts d'integration"),
                                 ("150 prompts", "latence, qualite des citations, securite et ressources", "150 prompts")):
        lignes = (racine / "tests" / dossier / f"bilan {base}.md").read_text(encoding="utf-8").splitlines()
        cellules = [[c.strip() for c in l.strip("|").split("|")] for l in lignes if l.startswith("| ")]
        d.tableau(f"Résultats : {titre}", cellules[0], cellules[1:], "Tests", [l[2:] for l in lignes[2:9] if l.startswith("- ")], [3, 1, 1])
    d.texte("Vu dans le cours, non repris", [
        "n8n et A2A : le client MCP est en Python, un seul agent suffit.",
        "Système multi-agents : le graphe a des nœuds spécialisés, pas plusieurs agents qui dialoguent.",
        "Recherche web (DuckDuckGo, Tavily) et PythonREPL : la réponse doit venir des documents de maintenance.",
        "FAISS et ChromaDB : remplacés par Qdrant, qui filtre sur les métadonnées.",
        "LLM as judge : les bonnes réponses sont connues, donc vérifiées par des règles sans second modèle."], "Choix")

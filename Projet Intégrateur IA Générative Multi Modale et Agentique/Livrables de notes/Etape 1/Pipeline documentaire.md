# Pipeline documentaire

1. Un fichier arrive dans `data/<famille>/document initial`.
2. Il est converti en PDF dans `conversion`.
3. Il est découpé dans `document decoupe`, en JSONL : une ligne par morceau, avec ses métadonnées.
4. Une image sans texte passe par l'OCR, le modèle de vision et CLIP.
5. Les morceaux sont vectorisés puis envoyés dans Qdrant.

**Découpage.** Page par page, sous le titre de section, 900 caractères au plus avec 120 de recouvrement. Un tableau garde son propre morceau.

**Métadonnées.** Document, famille, équipement, type, page, section, version, empreinte, accès, labels.

**Automatique.** L'API surveille les dossiers. L'empreinte du fichier évite de refaire ce qui n'a pas changé. Un document supprimé est retiré de l'index.

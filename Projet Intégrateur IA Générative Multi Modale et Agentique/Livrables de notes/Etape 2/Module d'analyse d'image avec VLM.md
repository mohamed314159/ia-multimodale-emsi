# Module d'analyse d'image avec VLM

Code : `maintidoc/vision.py`.

Le modèle s'appelle `AZURE_OPENAI_DEPLOYMENT` dans `.env` : c'est `gpt-4.1-mini`, qui accepte les images. Ce n'est pas un modèle à poids ouverts. Pour en utiliser un, mettre `LLM_PROVIDER=ollama` : le même code appelle alors Qwen2.5-VL. Cette voie n'a pas été testée sur ce PC, faute de mémoire.

L'image est réduite à 1000 pixels, envoyée avec le texte lu par l'OCR, et décrite en 2 à 4 phrases. La description est indexée avec le texte.

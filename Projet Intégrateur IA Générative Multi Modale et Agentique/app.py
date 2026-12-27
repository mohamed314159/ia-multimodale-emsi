"""Interface Streamlit de MaintiDoc.

    uv run streamlit run app.py        (http://localhost:8501)
"""

import streamlit as st

from client_api import ClientAPI, ErreurAPI

st.set_page_config(page_title="MaintiDoc", page_icon=":material/build:", layout="wide")


@st.cache_resource
def client() -> ClientAPI:
    return ClientAPI("technicien")


api = client()


@st.cache_data(max_entries=300, show_spinner=False)
def image(chemin: str) -> bytes:
    return api.brut("GET", f"/fichiers/{chemin}").content


def executer(action, succes: str = ""):
    """Lance un appel de l'API et affiche l'erreur au lieu de planter."""
    try:
        resultat = action()
        if succes:
            st.toast(succes, icon=":material/check:")
        return resultat
    except ErreurAPI as erreur:
        st.error(str(erreur), icon=":material/error:")


# --- Page Assistant ---

def montrer_reponse(r: dict, cle: str):
    st.markdown(r["reponse"])
    if r["precision_demandee"]:
        st.info(r["precision_demandee"], icon=":material/help:")
    for i in r["incertitudes"]:
        st.caption(f":material/warning: {i}")
    figures = ([r["photo"]] if r["photo"] else []) + r["images"]
    if figures:
        for col, s in zip(st.columns(max(3, len(figures))), figures):
            with col:
                st.image(image(s["chemin"]), caption=f"{s['document']} p.{s['page']}")
                if st.button("Corriger les labels", key=f"{cle}-{s['id']}", icon=":material/label:"):
                    st.session_state.element = s["id"]
                    st.switch_page(page_labels)
    if r["sources"]:
        with st.expander(f"Sources ({len(r['sources'])})", icon=":material/menu_book:"):
            for s in r["sources"]:
                st.markdown(f"**[{s['n']}] {s['document']}**, page {s['page']}" + (f", {s['section']}" if s["section"] else ""))
                st.caption(s["extrait"])


def assistant():
    st.title("MaintiDoc")
    st.caption("Posez une question de maintenance, avec une photo si besoin.")
    st.session_state.setdefault("messages", [])
    zone = st.container(height=460)
    envoi = st.container().chat_input("Exemple : que signifie le voyant rouge fixe de la PC-101 ?",
                                      accept_file=True, file_type=["png", "jpg", "jpeg", "webp"])
    with zone:
        if not st.session_state.messages and not envoi:
            st.caption("La conversation s'affiche ici.")
        for n, m in enumerate(st.session_state.messages):
            with st.chat_message(m["role"]):
                if m["role"] == "user":
                    st.markdown(m["texte"])
                    if m["photo"]:
                        st.image(m["photo"], width=220)
                else:
                    montrer_reponse(m["reponse"], f"m{n}")
        if envoi:
            photo = envoi.files[0] if envoi.files else None
            texte = envoi.text or "Que montre cette photo ? Y a-t-il un défaut ?"
            with st.chat_message("user"):
                st.markdown(texte)
            with st.chat_message("assistant"), st.spinner("Recherche dans les documents…"):
                r = executer(lambda: api.chat(texte, st.session_state.get("fil", ""), (photo.name, photo.getvalue()) if photo else None))
            if r:
                st.session_state.fil = r["fil"]
                st.session_state.messages += [{"role": "user", "texte": texte, "photo": photo.getvalue() if photo else None},
                                              {"role": "assistant", "reponse": r}]
                st.rerun()
    st.divider()
    ia, technicien = st.columns(2, gap="large")
    liste = executer(lambda: api("GET", "/problemes")) or []
    with ia:
        st.subheader("Problèmes perçus par l'IA", anchor=False)
        montrer_problemes([p for p in liste if p["origine"] == "ia"])
    with technicien:
        gauche, droite = st.columns([3, 2], vertical_alignment="center")
        gauche.subheader("Problèmes perçus par le technicien", anchor=False)
        if droite.button("Ajouter un problème", icon=":material/add:", width="stretch"):
            ajouter_probleme()
        montrer_problemes([p for p in liste if p["origine"] == "technicien"])
    st.divider()
    montrer_tickets()


def montrer_problemes(liste: list[dict]):
    if not liste:
        st.caption("Aucun problème pour l'instant.")
    for p in liste:
        with st.container(border=True):
            st.markdown(f"**{p['titre']}** · {p['equipement_id'] or 'équipement à préciser'}")
            if p["description"]:
                st.caption(p["description"])
            a, b = st.columns([3, 1])
            if p["ticket_id"]:
                a.success(f"Ticket n°{p['ticket_id']}", icon=":material/task_alt:")
            elif a.button("Générer le ticket", key=f"t{p['id']}", icon=":material/confirmation_number:", width="stretch"):
                valider_ticket(p)
            if b.button("Supprimer", key=f"s{p['id']}", icon=":material/delete:", type="tertiary"):
                if executer(lambda: api("DELETE", f"/problemes/{p['id']}")):
                    st.rerun()


@st.dialog("Ajouter un problème de maintenance")
def ajouter_probleme():
    ids = [e["id"] for e in executer(lambda: api("GET", "/equipements")) or []]
    with st.form("probleme", border=False):
        equipement = st.selectbox("Équipement", ids, index=None, placeholder="Choisir")
        titre = st.text_input("Problème", placeholder="Fuite au niveau de l'arbre")
        description = st.text_area("Détails")
        if st.form_submit_button("Ajouter", type="primary"):
            if len(titre.strip()) < 3 or not equipement:
                st.warning("Indiquez l'équipement et le problème.")
            elif (r := executer(lambda: api("POST", "/problemes", json={"titre": titre, "description": description, "equipement": equipement}))):
                st.toast("Déjà dans la liste" if r["deja_connu"] else "Problème ajouté")
                st.rerun()


@st.dialog("Valider le ticket", width="large")
def valider_ticket(p: dict):
    """Le graphe est en pause (interrupt) tant que le technicien n'a pas décidé."""
    cle = f"brouillon-{p['id']}"
    equipement = p["equipement_id"]
    if not equipement:
        ids = [e["id"] for e in executer(lambda: api("GET", "/equipements")) or []]
        equipement = st.selectbox("Équipement concerné", ids, index=None, placeholder="Choisir")
        if not equipement:
            return
    if cle not in st.session_state:
        with st.spinner("Rédaction du brouillon…"):
            st.session_state[cle] = executer(lambda: api("POST", f"/problemes/{p['id']}/ticket", json={"equipement": equipement}))
    b = st.session_state[cle]
    if not b:
        del st.session_state[cle]
        return
    if not b["en_attente"]:
        st.info(b["message"])
        if st.button("Fermer"):
            del st.session_state[cle]
            st.rerun()
        return
    st.caption(f"Équipement {b['equipement']}. Rien n'est créé avant votre validation.")
    v = b["brouillon"]
    suffixe = f"{b['fil']}-{hash(str(v))}"
    titre = st.text_input("Titre", v["titre"], key=f"ti{suffixe}")
    description = st.text_area("Description", v["description"], height=220, key=f"de{suffixe}")
    niveaux = ["basse", "moyenne", "haute"]
    priorite = st.segmented_control("Priorité", niveaux, default=v["priorite"], key=f"pr{suffixe}") or v["priorite"]
    commentaire = st.text_input("Demander une autre version", placeholder="Ajoute les précautions", key=f"co{suffixe}")
    choix = None
    x, y, z = st.columns(3)
    if x.button("Approuver et créer", type="primary", width="stretch"):
        choix = {"decision": "approuver", "titre": titre, "description": description, "priorite": priorite}
    if y.button("Réécrire", width="stretch", disabled=not commentaire):
        choix = {"decision": "modifier", "titre": titre, "description": description, "commentaire": commentaire}
    if z.button("Refuser", width="stretch"):
        choix = {"decision": "refuser"}
    if choix:
        with st.spinner("Un instant…"):
            r = executer(lambda: api("POST", f"/brouillons/{b['fil']}/decision", json=choix))
        if r:
            st.session_state[cle] = r
            if not r["en_attente"]:
                del st.session_state[cle]
                st.toast(r["message"])
                st.rerun()
            st.rerun(scope="fragment")


def montrer_tickets():
    st.subheader("Tickets", anchor=False)
    liste = executer(lambda: api("GET", "/tickets")) or []
    if not liste:
        st.caption("Aucun ticket créé.")
    for t in liste:
        a, b = st.columns([8, 1])
        with a.expander(f"n°{t['id']} · {t['equipement_id']} · {t['titre']} · priorité {t['priorite']}"):
            st.markdown(t["description"])
            st.caption(f"Approuvé par {t['approuve_par']}, {t['cree_le'][:16].replace('T', ' à ')}")
        if b.button("Supprimer", key=f"x{t['id']}", icon=":material/delete:", type="tertiary"):
            if executer(lambda: api("DELETE", f"/tickets/{t['id']}")):
                st.rerun()


# --- Page Labels ---

STYLE = """<style>
.st-key-labels [data-testid="stTextInputRootElement"], .st-key-labels [data-testid="stTextInputRootElement"] * {background: transparent;}
.st-key-labels [data-testid="stTextInputRootElement"] {border-color: transparent; transition: .15s;}
.st-key-labels [data-testid="stTextInput"]:hover [data-testid="stTextInputRootElement"],
.st-key-labels [data-testid="stTextInputRootElement"]:focus-within {border-color: #1c6dd0; background: rgba(28,109,208,.08);}
</style>"""


def formulaire(e: dict, avec_note: bool):
    """Une ligne « clé : valeur » par label ; le champ se révèle au survol de la valeur."""
    st.html(STYLE)
    if e.get("labels_corriges"):
        st.badge("Vérifié par le technicien", color="green", icon=":material/verified:")
    elif e["genre"] == "image":
        st.badge("Proposé par CLIP, à vérifier", color="orange", icon=":material/warning:")
    with st.form(f"f{e['id']}"):
        nouveaux = {}
        with st.container(key="labels"):
            for cle, valeurs in e["labels"].items():
                if avec_note and cle == "note de maintenance":
                    continue
                a, b = st.columns(2, vertical_alignment="center", gap="small")
                confiance = (e.get("confiance_clip") or {}).get(cle)
                a.markdown(f"**{cle}**" + (f" :gray[{confiance:.0%}]" if confiance and not e.get("labels_corriges") else ""))
                nouveaux[cle] = b.text_input(cle, ", ".join(valeurs), key=f"{e['id']}{cle}{valeurs}", label_visibility="collapsed")
        if avec_note:
            note = st.text_area("Note de maintenance", "\n".join(e["labels"].get("note de maintenance", [])))
        st.caption("Survolez une valeur pour la modifier. Séparez par des virgules, videz pour retirer.")
        a, b = st.columns(2)
        cle_libre, valeur_libre = a.text_input("Nouvelle clé"), b.text_input("Nouvelle valeur")
        if st.form_submit_button("Enregistrer", type="primary"):
            labels = {c: [x.strip() for x in v.split(",")] for c, v in nouveaux.items()}
            if avec_note and note.strip():
                labels["note de maintenance"] = [l.strip() for l in note.splitlines() if l.strip()]
            if cle_libre.strip() and valeur_libre.strip():
                labels[cle_libre.strip().lower()] = [x.strip() for x in valeur_libre.split(",")]
            if executer(lambda: api("PUT", f"/elements/{e['id']}/labels", json={"labels": labels}), "Labels enregistrés"):
                st.rerun()


def labels():
    st.title("Corriger les labels")
    genre = st.segmented_control("Contenu", ["Images", "Textes"], default="Images", label_visibility="collapsed") or "Images"
    if genre == "Images":
        liste = executer(lambda: api("GET", "/elements", params={"genre": "image"})) or []
        a_verifier = sum(not e.get("labels_corriges") for e in liste)
        seulement = st.toggle(f"Seulement les images à vérifier ({a_verifier})", value=False)
        voulu = st.session_state.pop("element", None)
        if seulement:
            liste = [e for e in liste if not e.get("labels_corriges")]
        if not liste:
            st.caption("Aucune image à afficher.")
            return
        ids = [e["id"] for e in liste]
        if voulu in ids:
            st.session_state.choix_image = voulu
        if st.session_state.get("choix_image") not in ids:
            st.session_state.choix_image = ids[0]
        par_id = {e["id"]: e for e in liste}
        choisi = st.selectbox("Image", ids, key="choix_image", format_func=lambda i: f"{par_id[i]['document']} · page {par_id[i]['page']}")
        e = par_id[choisi]
        a, b = st.columns(2, gap="medium")
        a.image(image(e["chemin"]), width="stretch")
        a.caption(e.get("description") or "Pas de description.")
        with b:
            formulaire(e, avec_note=False)
    else:
        docs = (executer(lambda: api("GET", "/documents")) or {"documents": []})["documents"]
        nom = st.selectbox("Document", [d["nom"] for d in docs])
        if not nom:
            return
        morceaux = [m for g in ("texte", "tableau") for m in executer(lambda: api("GET", "/elements", params={"genre": g, "document": nom})) or []]
        if not morceaux:
            st.caption("Ce document ne contient que des images.")
            return
        i = st.selectbox("Passage", range(len(morceaux)), format_func=lambda i: f"Page {morceaux[i]['page']} · {morceaux[i]['section'] or morceaux[i]['texte'][:50]}")
        a, b = st.columns(2, gap="medium")
        a.text(morceaux[i]["texte"])
        with b:
            formulaire(morceaux[i], avec_note=True)


# --- Page Documents ---

def documents():
    st.title("Documents")
    st.caption("Tout fichier déposé ici, ou dans un dossier « document initial », est converti, découpé et indexé automatiquement.")
    etat = executer(lambda: api("GET", "/documents"))
    if not etat:
        return
    familles = sorted({d["famille"] for d in etat["documents"]}) or ["pompes centrifuges", "convoyeurs a bande"]
    with st.form("depot", clear_on_submit=True):
        famille = st.selectbox("Famille d'équipements", familles)
        fichier = st.file_uploader("Document", type=["pdf", "docx", "md", "txt", "png", "jpg", "jpeg"])
        if st.form_submit_button("Déposer", type="primary") and fichier:
            executer(lambda: api("POST", "/documents", data={"famille": famille}, files={"fichier": (fichier.name, fichier.getvalue())}),
                     "Document déposé, indexation lancée")
    if etat["en_cours"]:
        st.info("Indexation en cours…", icon=":material/sync:")
    bilan = etat["dernier_bilan"] or {}
    for erreur in bilan.get("erreurs", []):
        st.error(erreur)
    if bilan.get("labels_fusionnes"):
        with st.expander("Labels de sens voisin fusionnés"):
            st.write(bilan["labels_fusionnes"])
    st.dataframe(etat["documents"], width="stretch", hide_index=True,
                 column_config={"famille": "Famille", "nom": "Document", "version": "Version", "morceaux": "Morceaux", "indexe_le": "Indexé le"})


page_labels = st.Page(labels, title="Corriger les labels", icon=":material/label:", url_path="labels")
st.navigation([st.Page(assistant, title="Assistant", icon=":material/forum:", default=True), page_labels,
               st.Page(documents, title="Documents", icon=":material/folder:", url_path="documents")]).run()

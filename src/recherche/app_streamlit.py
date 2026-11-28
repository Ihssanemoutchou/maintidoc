"""Page de test : streamlit run src/recherche/app_streamlit.py"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import streamlit as st
from PIL import Image
from src.recherche.moteur import Moteur
from src.recherche.rrf import rrf
from src.acces.controle import AccesRefuse

st.set_page_config(page_title="MaintiDoc - recherche L2", layout="wide")


@st.cache_resource
def moteur():
    return Moteur()


m = moteur()
st.title("MaintiDoc - recherche multimodale (livrable 2)")
st.caption(f"Backend d'embeddings : {m.enc_t.nom} / {m.enc_i.nom}")
with st.sidebar:
    user = st.selectbox("Utilisateur", list(m.users), index=0)
    st.write("Groupes :", ", ".join(m.users[user]) or "(aucun)")
    mode = st.radio("Mode", ["texte + images (RRF)", "texte seul", "images seules"])
    fam = st.selectbox("Filtre famille", ["(toutes)", "pompes", "compresseurs"])
    k = st.slider("Résultats", 3, 10, 5)
q = st.text_input("Question", "")
photo = st.file_uploader("Photo (optionnelle)", type=["jpg", "jpeg", "png"])
f = {"famille": None if fam == "(toutes)" else fam}
if st.button("Rechercher") or q or photo:
    try:
        ocr_txt = None
        if mode == "texte seul":
            res = m.texte(q, user, k, **f) if q else []
        elif mode == "images seules":
            res = m.visuelle(q, user, k, **f) if q else []
        else:
            L = []
            if q:
                L += [m.texte(q, user, 30, **f), m.visuelle(q, user, 30, **f)]
            if photo:
                rp, ocr_txt = m.photo(Image.open(photo), user, 30, **f); L.append(rp)
            res = rrf(L, top=k) if L else []
        if photo:
            st.image(Image.open(photo), width=200, caption="Photo de la requête")
            if ocr_txt is not None:
                st.caption("Texte lu par OCR sur la photo : " + ocr_txt.strip().replace("\n", " ")[:200])
        if not res:
            st.warning(f"Aucun résultat dans les documents autorisés pour « {user} ».")
        for i, r in enumerate(res, 1):
            c1, c2 = st.columns([1, 4])
            if r.get("image"):
                try:
                    c1.image(str(m.ouvrir_image(user, r["document_id"], r["image"])), width=160)
                except AccesRefuse as e:
                    c1.error(str(e))
            c2.markdown(f"**{i}. {r['document_id']}** - page {r['page']} - *{r['type']}* - score {r.get('score_rrf', r.get('score'))}")
            c2.write(r["extrait"][:260])
    except AccesRefuse as e:
        st.error(str(e))
st.divider()
st.subheader("Ouverture directe d'une page (contrôle d'accès)")
doc = st.text_input("document_id", "procedure_confidentielle_compresseurs")
if st.button("Ouvrir la page 1"):
    try:
        st.image(str(m.ouvrir_image(user, doc, f"images/pages/{doc}_p1.png")), width=300)
    except AccesRefuse as e:
        st.error(f"ACCÈS REFUSÉ : {e}")

"""Encodeurs. Deux jeux de backends :
 - « reel »  : BGE-M3 (texte) + OpenCLIP multilingue (texte<->image). Nécessite l'accès à HuggingFace.
 - « proxy » : LSA (TF-IDF + SVD) pour le texte ; image = légende/OCR encodés dans le même espace.
   Sert à valider toute la chaîne hors ligne. Ses scores NE SONT PAS ceux des vrais modèles.
Choix : variable d'environnement MAINTIDOC_BACKEND=reel|proxy (défaut : reel si disponible, sinon proxy)."""
from __future__ import annotations
import os, re, unicodedata
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
BGE = os.environ.get("MAINTIDOC_TEXT_MODEL", "BAAI/bge-m3")
CLIP_MODEL = os.environ.get("MAINTIDOC_CLIP_MODEL", "xlm-roberta-base-ViT-B-32")
CLIP_PRETRAINED = os.environ.get("MAINTIDOC_CLIP_PRETRAINED", "laion5b_s13b_b90k")


def _l2(x: np.ndarray) -> np.ndarray:
    return x / np.clip(np.linalg.norm(x, axis=1, keepdims=True), 1e-9, None)


def _sans_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


class ProxyTexte:
    nom = "proxy-LSA"
    def __init__(self, dim: int = 256):
        self.dim, self.vec, self.svd = dim, None, None
    def fit(self, textes: list[str]):
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.decomposition import TruncatedSVD
        self.vec = TfidfVectorizer(preprocessor=_sans_accents, analyzer="char_wb", ngram_range=(3, 5),
                                   sublinear_tf=True, min_df=2, max_features=60000)
        X = self.vec.fit_transform(textes)
        self.svd = TruncatedSVD(min(self.dim, X.shape[1] - 1), random_state=0).fit(X)
        self.dim = self.svd.n_components
        return self
    def encode(self, textes: list[str]) -> np.ndarray:
        return _l2(self.svd.transform(self.vec.transform(textes)).astype("float32"))
    def save(self, p: Path):
        import joblib; joblib.dump(self, p)
    @staticmethod
    def load(p: Path):
        import joblib; return joblib.load(p)


class ProxyImage:
    """Image -> embedding de sa légende (texte de page/figure, OCR). Requête texte -> même encodeur."""
    nom = "proxy-legende"
    def __init__(self, texte: ProxyTexte):
        self.t, self.dim = texte, texte.dim
    def encode_textes(self, textes): return self.t.encode(textes)
    def encode_images(self, chemins, legendes): return self.t.encode(legendes)


class BgeM3:
    nom = "BAAI/bge-m3"
    def __init__(self):
        from sentence_transformers import SentenceTransformer
        self.m = SentenceTransformer(BGE); self.dim = self.m.get_sentence_embedding_dimension()
    def encode(self, textes):
        return self.m.encode(textes, normalize_embeddings=True, batch_size=16, show_progress_bar=False).astype("float32")


class OpenClip:
    nom = f"open_clip/{CLIP_MODEL}/{CLIP_PRETRAINED}"
    def __init__(self):
        import open_clip, torch
        self.torch = torch
        self.m, _, self.prep = open_clip.create_model_and_transforms(CLIP_MODEL, pretrained=CLIP_PRETRAINED)
        self.tok = open_clip.get_tokenizer(CLIP_MODEL); self.m.eval()
        self.dim = self.m.text_projection.shape[1] if hasattr(self.m, "text_projection") and self.m.text_projection is not None else 512
    def encode_textes(self, textes):
        with self.torch.no_grad():
            v = self.m.encode_text(self.tok(list(textes)))
        return _l2(v.numpy().astype("float32"))
    def encode_images(self, chemins, legendes=None):
        from PIL import Image
        out = []
        for i in range(0, len(chemins), 16):
            x = self.torch.stack([self.prep(Image.open(c).convert("RGB")) for c in chemins[i:i + 16]])
            with self.torch.no_grad():
                out.append(self.m.encode_image(x).numpy())
        return _l2(np.concatenate(out).astype("float32"))


class StClip:
    """Variante sentence-transformers : image = clip-ViT-B-32, texte multilingue = clip-ViT-B-32-multilingual-v1."""
    nom = "sentence-transformers/clip-ViT-B-32 + clip-ViT-B-32-multilingual-v1"
    def __init__(self):
        from sentence_transformers import SentenceTransformer
        self.mi = SentenceTransformer("clip-ViT-B-32")
        self.mt = SentenceTransformer("sentence-transformers/clip-ViT-B-32-multilingual-v1")
        self.dim = 512
    def encode_textes(self, textes):
        return self.mt.encode(list(textes), normalize_embeddings=True, show_progress_bar=False).astype("float32")
    def encode_images(self, chemins, legendes=None):
        from PIL import Image
        return self.mi.encode([Image.open(c).convert("RGB") for c in chemins], normalize_embeddings=True,
                              batch_size=16, show_progress_bar=False).astype("float32")


def choisir_backend() -> str:
    b = os.environ.get("MAINTIDOC_BACKEND", "").lower()
    if b in ("reel", "proxy"):
        return b
    try:
        import sentence_transformers, open_clip  # noqa
        return "reel"
    except ImportError:
        return "proxy"


def construire(elements: list[dict], backend: str, modele_dir: Path):
    """Retourne (encodeur_texte, encodeur_image)."""
    if backend == "reel":
        return BgeM3(), (StClip() if os.environ.get("MAINTIDOC_CLIP_IMPL") == "st" else OpenClip())
    modele_dir.mkdir(parents=True, exist_ok=True)
    p = modele_dir / "proxy_texte.joblib"
    if p.exists():
        t = ProxyTexte.load(p)
    else:
        t = ProxyTexte().fit([e["texte"] + " " + e.get("texte_page", "") for e in elements]); t.save(p)
    return t, ProxyImage(t)

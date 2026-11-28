# MaintiDoc - Livrable 2 : ingestion, recherche multimodale, contrôle d'accès

Équipe ICHQARRANE-MOUTCHOU (Ihssane MOUTCHOU, Aymen ICHQARRANE) - module « IA générative multimodale », EMSI. Tag : `v0.2-L2`.

Le dépôt transforme le corpus du livrable 1 (47 documents : 41 PDF + 6 photos, deux familles d'équipements fictifs, pompes HydroFlow et compresseurs AirCore) en un
système de recherche : extraction PyMuPDF + OCR, indexation dans Qdrant (texte et images), recherche texte / visuelle / photo fusionnée par RRF, filtrage par groupe d'accès
appliqué dans la requête, tests automatiques et évaluation sur 20 questions.

## Statut des mesures (à lire)
Les modèles BGE-M3 (texte) et OpenCLIP multilingue (texte-image) se téléchargent sur HuggingFace. L'environnement où ce code a été écrit et exécuté n'y avait pas accès. Tout le code
est donc validé avec un **encodeur de remplacement** (`--backend proxy` : LSA sur n-grammes de caractères ; l'« image » est représentée par sa légende) : les chiffres de `eval/` et du rapport
décrivent ce remplacement, **pas BGE-M3 ni CLIP**. Le benchmark OCR est réel. Pour les vrais modèles : voir « Backend réel » ci-dessous, puis relancer indexation, évaluation et benchmark.

## Installation
```bash
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements.txt
sudo apt install tesseract-ocr                           # le modèle français fra.traineddata est fourni dans assets/tessdata
cp .env.example .env                                     # aucune valeur secrète n'est versionnée
```
Backend réel (BGE-M3 + OpenCLIP) : `pip install -r requirements-modeles.txt` (accès à huggingface.co au premier lancement ; ~2,5 Go de téléchargement), puis `export MAINTIDOC_BACKEND=reel`.
Qdrant : mode local par défaut (dossier `data/qdrant`) ; serveur : `docker compose up -d qdrant` puis `export QDRANT_URL=http://localhost:6333`.

## Commandes
```bash
python scripts/ingest.py --corpus corpus/                 # ingestion complète -> data/elements.jsonl + data/images/ (~1 min, 2 CPU)
python scripts/indexer.py --backend proxy|reel            # indexation Qdrant (2 collections)
pytest -q tests                                           # 8 tests d'accès (nécessite l'index)
python scripts/evaluer_recherche.py [--backend ...]       # eval/resultats_evaluation.csv + eval/metriques.json (Recall@5, MRR@10)
python scripts/benchmark_ocr.py                           # Tesseract vs RapidOCR sur les 2 scans -> eval/benchmark_ocr_detail.csv
python scripts/benchmark_outils.py [--encodeurs]          # eval/benchmark_outils.csv (encodeurs : réseau HuggingFace requis)
streamlit run src/recherche/app_streamlit.py              # page de test (choix de l'utilisateur, texte, photo)
uvicorn src.recherche.api:app                             # POST /search, GET /page
```
Exemple d'appel : `curl -X POST localhost:8000/search -H 'content-type: application/json' -d '{"question":"seuil TEMP HF-200","utilisateur":"tech_pompes","mode":"hybride","k":5}'`

## Contenu
| Dossier | Rôle |
|---|---|
| `src/ingestion` | extraction PyMuPDF, OCR (Tesseract, RapidOCR), découpage, métadonnées |
| `src/indexation` | encodeurs (réel / remplacement), collections Qdrant et index de payload |
| `src/recherche` | recherche texte, visuelle, photo, fusion RRF, API FastAPI, page Streamlit |
| `src/acces` | filtre d'accès avant recherche, vérification à l'ouverture |
| `config/utilisateurs.yaml` | utilisateurs fictifs et groupes |
| `tests/test_acces.py` | 8 tests automatiques du contrôle d'accès |
| `eval/` | 20 questions annotées, résultats, métriques, benchmarks |
| `docs/` | diagrammes, veille (`veille_rag.md`, `sources_veille.csv`) |
| `corpus/` | documents, images et `inventaire.csv` du livrable 1 |

## Choix principaux
- **Découpage** : un élément par tableau, par légende de figure et par page ; passages de texte de ~160 mots, chevauchement de 30 mots dans une section. Voir rapport §3.
- **OCR** : Tesseract (fra) retenu : ~96 % des mots retrouvés sur 4 pages scannées contre ~49 % pour RapidOCR (mesuré, `eval/benchmark_ocr_detail.csv`).
- **Fusion** : RRF (k = 60), clé (document, page), un seul rang par page et par liste.
- **Accès** : condition `must / match any` sur `groupes_acces` dans chaque requête Qdrant ; utilisateur sans groupe = aucun résultat ; ouverture d'image revérifiée.

## Résultats (encodeur de remplacement - à refaire avec les vrais modèles)
| Configuration | Recall@5 | MRR@10 |
|---|---|---|
| A : texte seul | 88,9 % (16/18) | 0,501 |
| B : texte + images (+ photo) | 88,9 % (16/18) | 0,668 |

18 questions avec élément attendu ; les 2 questions d'accès refusé ne font remonter aucun document interdit. Analyse des échecs : rapport §6.

## Écarts par rapport au cahier des charges
- PostgreSQL et MinIO ne sont pas encore branchés (services définis dans `docker-compose.yml`, profil `complet`) ; les métadonnées sont dans la charge utile Qdrant et `inventaire.csv`. À brancher en semaine 4.
- MLflow n'est pas utilisé dans ce livrable.
- `docker-compose.yml` n'a pas pu être exécuté dans l'environnement de construction : figer la version de l'image Qdrant après test.
- Le benchmark des encodeurs texte-image n'est mesuré que pour le remplacement ; trois candidats sont à mesurer avec `--encodeurs`.

## Licences et sécurité
Corpus 100 % synthétique. Qdrant (Apache 2.0), Tesseract (Apache 2.0), RapidOCR (Apache 2.0), FastAPI, Streamlit (Apache 2.0). **PyMuPDF est sous licence AGPL-3.0 (ou licence commerciale)** : à valider avant tout usage hors cadre pédagogique.
Les licences des modèles BGE-M3 et OpenCLIP sont à confirmer sur leurs fiches avant le tag. Aucun secret dans le dépôt (`.env` ignoré ; `.env.example` sans valeur).
Le corpus contient volontairement un document piégé (`note_maintenance_piegee_pompes`) et une photo piégée, réservés aux tests de sécurité de la semaine 5.

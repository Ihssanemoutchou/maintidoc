# Veille RAG (version texte du document PDF de veille)

La version mise en forme est `L2_MaintiDoc_ICHQARRANE-MOUTCHOU_Veille.pdf`.

MaintiDoc - Livrable 2 - Veille RAG
ICHQARRANE-MOUTCHOU
Page 1
MaintiDoc - Veille sur les bonnes
pratiques RAG
Livrable 2 - équipe ICHQARRANE-MOUTCHOU - novembre 2026
1. Méthode
La veille a eu lieu les 27 et 28 novembre 2026, pendant la construction du premier système de
recherche. Nous sommes partis de six questions concrètes que le projet nous posait : quelle taille et
quelle forme donner aux passages (le corpus alterne sections, tableaux numérotés et figures) ;
faut-il combiner mots-clés et embeddings, et comment fusionner les listes ; comment retrouver une
figure ou une photo à partir d'une question en français ; où appliquer le contrôle d'accès ; comment
mesurer la qualité de la recherche avec seulement 20 questions ; et comment traiter les pages
scannées. Les outils utilisés sont un moteur de recherche web, la documentation officielle des outils
(Qdrant, Tesseract, fiches de modèles), les articles sur arXiv et un assistant IA pour proposer des
pistes et ouvrir les pages. Seules les pages effectivement ouvertes et lues sont retenues : dix
sources, recensées dans sources_veille.csv (sept sources primaires : documentation officielle,
articles scientifiques, fiche de modèle). Le texte de Cormack et al. date de 2009 ; nous le gardons
comme texte fondateur de la fusion RRF, car c'est lui qui définit la formule et la valeur k = 60 que
nous utilisons. Les chiffres cités ci-dessous viennent des sources, sauf mention « notre mesure » ;
ceux des sources sont obtenus sur leurs propres données et ne se transposent pas tels quels à notre
corpus.
2. Fiches thématiques
Fiche 1 - Découpage des documents
Problème. Un passage trop petit perd son contexte (un seuil sans le nom de l'équipement ne sert à
rien), un passage trop grand dilue le sujet et coûte plus cher en jetons. Approches. Le guide
d'architecture de Microsoft [S7] distingue le découpage à taille fixe avec chevauchement, mesurée
en jetons plutôt qu'en caractères, le découpage fondé sur la structure (modèles d'analyse pour les
formulaires, code dédié quand la structure se déduit du texte) et le traitement à part des tableaux,
reformatés au chargement, et des images, décrites puis découpées avec l'URL de l'image dans
chaque passage. Anthropic [S6] propose en plus d'ajouter à chaque passage un court contexte qui
le situe dans le document entier avant l'indexation. Avantages et limites. La taille fixe est simple
mais coupe les tableaux et sépare un titre de son contenu ; la structure demande du code par type
de document ; le contexte ajouté coûte une génération par passage (environ 1 dollar par million de
jetons de documents selon [S6], avec mise en cache) et les gains annoncés (échecs de récupération
de 5,7 % à 3,7 % avec des embeddings contextuels) viennent de tests internes. [S7] ne donne
aucune valeur chiffrée de taille : elle dépend du modèle et des documents, et le choix est «
semi-permanent et coûteux à modifier ». Pour MaintiDoc. Nous découpons par structure : un
élément par tableau (converti en Markdown), un élément par légende de figure, un élément « page
», et des passages de texte d'environ 160 mots avec 30 mots de chevauchement à l'intérieur d'une
section. Les métadonnées (document, version, page, section) accompagnent chaque élément, ce
qui joue le rôle du contexte de [S6] sans appel à un modèle. Nous évaluerons le contexte généré en
semaine 5.
Fiche 2 - Recherche hybride et fusion des résultats
Problème. Les embeddings rapprochent des sens, mais confondent facilement des codes ou des
valeurs précises (E02, 85 °C) ; les mots-clés retrouvent le code exact mais pas la paraphrase.
Approches. La documentation de Qdrant [S2] lance plusieurs sous-requêtes (prefetch : dense,
creux, BM25) puis fusionne : RRF donne à chaque document la somme de 1/(k + rang) sur les listes
où il apparaît [S3], DBSF normalise les scores par moyenne et écart-type puis les additionne.

MaintiDoc - Livrable 2 - Veille RAG
ICHQARRANE-MOUTCHOU
Page 2
Cormack et al. [S3] ont fixé k = 60 lors d'une étude pilote et montrent que RRF dépasse Condorcet
Fuse et CombMNZ sur la plupart des jeux TREC, avec un gain moyen de 4 à 5 % de MAP. Le modèle
BGE-M3 [S4] produit dans un même passage des représentations dense, multi-vecteurs et éparses.
Avantages et limites. RRF n'utilise que les rangs : aucune calibration de scores entre modèles
différents, donc aucun réglage de poids. En contrepartie, il ignore l'écart de score (un premier très
net compte autant qu'un premier ambigu). Côté Qdrant, la limit de chaque prefetch doit être au
moins égale à limit + offset, sinon le résultat peut être vide [S2]. Pour MaintiDoc. Nous appliquons
RRF (k = 60) pour fusionner la recherche texte, la recherche visuelle et la recherche par photo, car
leurs scores (cosinus de deux espaces différents) ne sont pas comparables. La partie « mots-clés »
(BM25 ou vecteur épars de BGE-M3) est reportée en semaine 5 : elle est utile pour les codes
d'alarme, mais il faut d'abord une évaluation complète pour décider [S2].
Fiche 3 - Recherche multimodale
Problème. La réponse à « que signifie ce voyant ? » se trouve parfois dans une figure ou une photo
de panneau, que le texte extrait ne décrit pas. Approches. (a) Un encodeur texte-image de type
CLIP place texte et image dans le même espace : la fiche du modèle multilingue [S9], dont le texte
repose sur XLM-RoBERTa base, annonce 62,3 % de précision zero-shot sur ImageNet-1k et, en
italien, 43 % contre 21 % pour le ViT-B/32 anglais. (b) Décrire chaque image par un modèle
vision-langage puis indexer la description comme du texte [S7]. (c) Indexer directement l'image de
la page avec un modèle vision-langage à interaction tardive : ColPali [S5] obtient un nDCG@5
moyen d'environ 81 sur ViDoRe contre environ 67 pour la meilleure chaîne classique (OCR,
découpage, BGE-M3) et indexe une page en 0,39 s contre 7,22 s. Avantages et limites.
L'encodeur CLIP est léger et donne une recherche directe par image, mais il lit mal le texte fin d'une
page ; la description par modèle coûte une génération par image ; ColPali est le plus fidèle aux
pages mais stocke un vecteur par fragment d'image (plus de stockage) et demande un GPU. Pour
MaintiDoc. Nous retenons l'option (a) pour la semaine 2 (index visuel des pages, figures et photos,
requêtes en français), avec le texte de la page conservé par ailleurs dans l'index textuel via BGE-M3
[S4]. ColPali est noté comme piste de comparaison, non retenu : pas de GPU garanti dans l'équipe.
Le benchmark prévu compare trois encodeurs (multilingue LAION, sentence-transformers
multilingue, ViT-B/32 anglais) ; les valeurs sont à mesurer sur la machine de l'équipe.
Fiche 4 - Métadonnées et contrôle d'accès
Problème. Un document confidentiel ne doit jamais atteindre le modèle, même si la question le
vise : filtrer la réponse après coup est trop tard, puisque le contenu aurait déjà été lu. Approches.
Qdrant [S1] filtre pendant la recherche (ni avant ni après) : le planificateur choisit entre un calcul
direct des scores et un parcours du graphe HNSW. Le guide recommande un index de payload sur
chaque champ filtré, créé de préférence avant l'ingestion ; sans index le filtre peut être lent. Le
post-filtrage fait perdre des résultats, le pré-filtrage exact coûte cher. OWASP [S8] classe l'injection
de prompt, y compris indirecte (contenu d'un fichier ou d'une page lu par le modèle), en tête des
risques et recommande le moindre privilège, le filtrage des entrées et sorties, l'isolation du contenu
externe et l'approbation humaine des actions à risque. Avantages et limites. Le filtrage par
métadonnées est exact et peu coûteux, mais il suppose des métadonnées fiables : une erreur de
groupe dans l'inventaire devient une fuite. Il ne protège pas contre une instruction cachée dans un
document autorisé : c'est le rôle des mesures de [S8]. Pour MaintiDoc. Le groupe d'accès de
chaque document est copié dans la charge utile de chaque élément et chaque requête porte une
condition must avec match any sur les groupes de l'utilisateur ; un utilisateur sans groupe n'obtient
aucun résultat (filtre impossible, jamais « pas de filtre »). L'ouverture d'une page ou d'une image est
vérifiée de nouveau. Quatre champs sont indexés (groupes, famille, équipement, type de
document). Les documents piégés (injection) restent dans l'index et sont traités en semaine 5 par
isolation du contenu.

MaintiDoc - Livrable 2 - Veille RAG
ICHQARRANE-MOUTCHOU
Page 3
Fiche 5 - Évaluation de la recherche
Problème. Sans mesure, impossible de choisir entre deux réglages ni de savoir si un changement
améliore ou dégrade. Approches. ColPali [S5] s'évalue avec un banc d'essai de pages visuellement
riches (ViDoRe) et la mesure nDCG@5 ; Anthropic [S6] mesure le taux d'échec de récupération dans
les 20 premiers résultats ; Qdrant [S2] conseille, sans jeu d'évaluation, de garder RRF avec ses
valeurs par défaut et, avec un jeu d'évaluation, de tester les pondérations. Avantages et limites.
Recall@k est simple à lire mais ne dit rien de l'ordre ; MRR@10 récompense les bons rangs. Avec 20
questions, une seule question change le Recall de 5 points : les écarts de quelques points ne sont
pas significatifs. Les benchmarks publiés [S5, S6] portent sur d'autres documents. Pour MaintiDoc.
Nous évaluons deux configurations (texte seul, texte + images) sur 20 questions dont 6 avec photo
et 5 contradictoires, avec document et page attendus, et un script qui calcule Recall@5 et MRR@10
; l'évaluation complète (jeu élargi, réponses) vient en semaine 5.
Fiche 6 (hors liste) - OCR des pages scannées
Problème. Deux documents du corpus n'ont pas de couche texte. Approches et pratique. La
page « Improving the quality of the output » de Tesseract [S10] recommande au moins 300 dpi, une
binarisation, le redressement des pages inclinées, la suppression du bruit et des bordures sombres.
Notre mesure. Sur quatre pages scannées, Tesseract avec le modèle français retrouve environ 96
% des mots de la vérité terrain contre environ 49 % pour RapidOCR avec ses modèles par défaut ;
passer de 200 à 300 dpi ou ajouter un autocontraste ne change le résultat que de un à quatre
points, ce qui ne justifie pas le surcoût de temps. Pour MaintiDoc. Tesseract (français) à 200 dpi ;
la correction des erreurs de lecture se fera par un second passage en semaine 3 si nécessaire.
3. Tableau de synthèse
Bonne pratique
Sources
Décision
Justification pour MaintiDoc
Découper selon la structure
(sections, tableaux, figures) avec
chevauchement
[S7], [S6]
Appliquée
Manuels organisés en sections et tableaux
numérotés ; un élément par tableau et par
légende.
Garder les métadonnées dans
chaque passage (document,
version, page, section)
[S6], [S7]
Appliquée
Remplace, sans coût de génération, le contexte
ajouté ; nécessaire aux citations.
Fusionner les recherches par RRF
(k = 60)
[S3], [S2]
Appliquée
Scores de deux espaces non comparables ; pas de
poids à régler.
Ajouter une recherche par
mots-clés (BM25 ou creux)
[S2], [S4]
Reportée
Utile pour les codes (E02) ; à décider avec
l'évaluation complète de la semaine 5.
Encodeur texte-image multilingue
pour retrouver figures et photos
[S9], [S4]
Appliquée
Questions en français ; modèle léger, sans GPU
obligatoire.
Indexer directement l'image de la
page (ColPali)
[S5]
Écartée pour
l'instant
Stockage et GPU ; garder comme comparaison si
du matériel est disponible.
Filtrer par métadonnées pendant
la recherche, avec index de
payload
[S1]
Appliquée
Aucun contenu interdit ne doit atteindre le modèle
; quatre champs indexés.
Vérifier de nouveau l'accès à
l'ouverture d'une page ou image ;
isoler le contenu externe
[S8]
Appliquée /
semaine 5
Ouverture vérifiée ; isolation du contenu piégé
traitée avec l'évaluation de sécurité.
Évaluer avec un jeu de questions
annoté et des métriques
(Recall@5, MRR@10)
[S2], [S5],
[S6]
Appliquée
20 questions avec page attendue ; jeu élargi en
semaine 5.
Ajouter un contexte généré à
chaque passage
[S6]
Reportée
Coût de génération ; à tester une fois la base
d'évaluation élargie.
Prétraiter les scans (300 dpi,
redressement)
[S10]
Testée, non
retenue
Gain de un à quatre points sur nos pages, temps
plus long.
Tableau 1 - Bonnes pratiques retenues, reportées ou écartées, avec les sources qui les appuient

MaintiDoc - Livrable 2 - Veille RAG
ICHQARRANE-MOUTCHOU
Page 4
Limites de la veille et questions ouvertes
Cette veille reste courte et centrée sur nos choix de semaine 2. Trois limites. D'abord, les chiffres
des articles et des blogs techniques [S5, S6, S9] sont mesurés sur leurs propres données
(documents en anglais, pages de rapports ou de manuels publics) : ils indiquent un ordre de
grandeur, pas ce que nous obtiendrons sur des documents de maintenance en français. Ensuite,
deux sources de documentation [S1, S2] n'affichent pas de date de publication : elles décrivent la
version courante de Qdrant, et le comportement de la version épinglée dans requirements.txt doit
être vérifié lors d'une mise à jour (par exemple la valeur par défaut du paramètre k de RRF, qui peut
changer d'une version à l'autre). Enfin, nous n'avons pas trouvé de source qui tranche la taille idéale
de passage pour des manuels techniques : [S7] renvoie à des essais sur ses propres documents, ce
que nous ferons en semaine 5 en comparant plusieurs tailles sur le jeu de questions élargi. Deux
questions restent ouvertes pour la suite : faut-il un reranker (non demandé ici) pour départager des
versions presque identiques d'une même procédure, et comment citer une page dont seule l'image
est indexée (la citation doit alors renvoyer à la fois au document, à la page et à la figure) ?
4. Sources
[S1] Qdrant. Filtering in Vector Search: When to Use What. documentation, non indiquée
(documentation 
tenue 
à 
jour).
https://qdrant.tech/documentation/search-design/vector-search-filtering/ (consulté le 2026-11-28)
[S2] Qdrant. Hybrid Queries - Qdrant. documentation, non indiquée (documentation tenue à
jour). https://qdrant.tech/documentation/search/hybrid-queries/ (consulté le 2026-11-28)
[S3] G. V. Cormack, C. L. A. Clarke, S. Büttcher. Reciprocal Rank Fusion outperforms Condorcet
and individual Rank Learning Methods. article scientifique (texte fondateur, SIGIR 2009), 2009-07.
https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf (consulté le 2026-11-28)
[S4] J. Chen, S. Xiao, P. Zhang, K. Luo, D. Lian, Z. Liu. M3-Embedding: Multi-Linguality,
Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation.
article scientifique, 2024-02. https://arxiv.org/abs/2402.03216v3 (consulté le 2026-11-28)
[S5] équipe ColPali (arXiv 2407.01449). ColPali: Efficient Document Retrieval with Vision
Language Models. article scientifique, 2024-07. https://arxiv.org/pdf/2407.01449 (consulté le
2026-11-28)
[S6] 
Anthropic. 
Introducing 
Contextual 
Retrieval. 
rapport 
technique, 
2024-09-19.
https://www.anthropic.com/engineering/contextual-retrieval (consulté le 2026-11-28)
[S7] Microsoft Learn. Develop a RAG Solution on Azure - Chunking Phase - Azure Architecture
Center. 
documentation, 
2026-06.
https://learn.microsoft.com/en-nz/azure/architecture/ai-ml/guide/rag/rag-chunking-phase
(consulté le 2026-11-28)
[S8] OWASP GenAI Security Project. LLM01:2025 Prompt Injection. documentation, 2025.
https://genai.owasp.org/llmrisk/llm01-prompt-injection/ (consulté le 2026-11-28)
[S9] LAION. CLIP ViT-B-32 xlm-roberta-base laion5B s13B b90k (fiche du modèle).
documentation, 
2023.
https://huggingface.co/laion/CLIP-ViT-B-32-xlm-roberta-base-laion5B-s13B-b90k 
(consulté 
le
2026-11-28)
[S10] projet Tesseract OCR. Improving the quality of the output (Tesseract). documentation, non
indiquée 
(wiki 
du 
projet). 
https://github.com/tesseract-ocr/tesseract/wiki/ImproveQuality
(consulté le 2026-11-28)
Vérification : les dix pages ont été ouvertes et lues le 28 novembre 2026. Chaque membre de
l'équipe relit les sources qui lui sont attribuées avant la remise (colonne verifie_par de
sources_veille.csv) : une source non relue ne compte pas dans le décompte.

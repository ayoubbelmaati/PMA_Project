# PMA – Project Management Assistant

Assistant de gestion de projet qui répond aux questions à partir de documents validés (Open PM², PM²-Agile, supports de cours). Chaque réponse cite le document et la page d'origine.

Projet P2027-2 – ECE.

## Principe

PMA utilise le **RAG** (Retrieval-Augmented Generation) :

1. La question est transformée en vecteur (modèle d'embeddings).
2. Les 5 passages les plus proches sont retrouvés dans la base vectorielle (ChromaDB).
3. Gemini rédige la réponse **uniquement à partir de ces passages**.
4. La réponse est affichée avec ses sources (document et page).

## Fonctionnalités

- Chat avec historique des conversations (création, ouverture, suppression)
- Réponses sourcées (document + numéro de page)
- Génération en arrière-plan : la réponse n'est pas perdue si l'on change de conversation
- Bouton « Arrêter la génération »
- Bouton « Copier » sous chaque message
- Gestion des pannes de l'API : nouvelles tentatives, modèle de secours, message clair
- Indexation incrémentale des documents (seuls les fichiers nouveaux ou modifiés sont traités)

> **Accès** : l'authentification est désactivée dans cette version. Le bouton « Se connecter » ouvre directement l'application avec un utilisateur de démonstration.

## Stack technique

| Couche | Technologie |
|---|---|
| Langage | Python 3.12 |
| Interface | Streamlit (1.56 ou plus) |
| Extraction des documents | PyMuPDF, pymupdf4llm, python-docx, python-pptx |
| Embeddings | `intfloat/multilingual-e5-small` (sentence-transformers) |
| Base vectorielle | ChromaDB |
| Modèle de langage | Google Gemini (SDK `google-genai`) |
| Historique | SQLite |

## Structure du projet

```
PMA_Project/
├── app.py                  # Point d'entrée Streamlit
├── requirements.txt        # Dépendances Python
├── .env                    # Clé API (à créer, jamais versionné)
├── components/
│   ├── chat.py             # Page de chat
│   ├── login.py            # Page d'accès
│   └── styles.py           # CSS et logo
├── services/
│   ├── ingest.py           # Indexation des documents
│   ├── embeddings.py       # Modèle d'embeddings
│   ├── vectorstore.py      # Accès à ChromaDB
│   ├── rag.py              # Recherche et construction du contexte
│   ├── llm.py              # Connexion à Gemini (retry, secours)
│   └── jobs.py             # Générations en arrière-plan
├── database/
│   ├── core.py             # Connexion SQLite et création des tables
│   └── history.py          # Conversations et messages
└── data/
    ├── documents/          # Documents sources (PDF, DOCX, PPTX, TXT, MD)
    │   └── openpm2/
    └── chroma/             # Index vectoriel (généré, non versionné)
```

## Installation

### Prérequis

- **Python 3.12** (recommandé : le projet a été développé et testé avec cette version)
- **Git**
- Une **clé API Gemini** gratuite : https://aistudio.google.com → *API keys*

### 1. Récupérer le projet

```bash
git clone <URL_DU_DEPOT>
cd <NOM_DU_DOSSIER>
```

### 2. Créer l'environnement virtuel

Windows (PowerShell) :

```powershell
python -m venv .venv312
.venv312\Scripts\Activate.ps1
```

Si PowerShell refuse d'exécuter le script : `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, puis réessayer.

macOS / Linux :

```bash
python3.12 -m venv .venv312
source .venv312/bin/activate
```

Le début de la ligne doit afficher `(.venv312)`.

### 3. Installer les dépendances

```bash
pip install -r requirements.txt
```

Paquets principaux : `streamlit`, `chromadb`, `sentence-transformers`, `pymupdf4llm`, `pymupdf`, `python-docx`, `python-pptx`, `google-genai`, `python-dotenv`, `httpx`.

La première installation télécharge `torch` (plusieurs centaines de Mo) : prévoir quelques minutes.

### 4. Configurer la clé API

Créer un fichier `.env` à la racine du projet :

```
GEMINI_API_KEY=ta_cle_api
GEMINI_MODEL=gemini-3.5-flash
GEMINI_FALLBACK_MODEL=gemini-3.6-flash
```

- Pas d'espaces autour du `=`, pas de guillemets.
- Chaque membre utilise **sa propre clé**. Ne jamais partager ni commiter le fichier `.env`.
- Les noms de modèles évoluent. Pour lister ceux accessibles avec ta clé :

```python
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
for m in client.models.list():
    if "generateContent" in (m.supported_actions or []):
        print(m.name)
```

### 5. Ajouter et indexer les documents

Placer les documents dans `data/documents/`, dans un sous-dossier qui donne le type de source :

| Dossier | Contenu |
|---|---|
| `data/documents/openpm2/` | Documents Open PM² |
| `data/documents/ece/` | Supports de cours ECE |
| `data/documents/projet/` | Documents du projet |

Puis lancer l'indexation :

```bash
python -m services.ingest
```

L'index est stocké dans `data/chroma/`. Il faut relancer la commande à chaque ajout ou modification de document. Pour tout reconstruire :

```bash
python -m services.ingest --reset
```

## Lancer l'application

Depuis la racine du projet, avec l'environnement virtuel activé :

```bash
streamlit run app.py
```

Ouvrir http://localhost:8501 puis cliquer sur « Se connecter ».

La première question est plus lente : le modèle d'embeddings se charge à ce moment.

## Commandes utiles

```bash
# Tester la recherche seule (sans Gemini)
python -m services.rag --search "Qu'est-ce qu'un jalon ?"

# Voir tous les passages, sans seuil de pertinence
python -m services.rag --search "Qu'est-ce qu'un jalon ?" --threshold 0

# Tester le RAG + Gemini en ligne de commande
python -m services.llm --question "Qu'est-ce qu'un jalon ?"

# Chercher dans l'index avec un filtre de type de source
python -m services.ingest --search "risques" --type openpm2
```

## Problèmes fréquents

| Symptôme | Cause et solution |
|---|---|
| `ModuleNotFoundError` | L'environnement virtuel n'est pas activé, ou `pip install -r requirements.txt` n'a pas été lancé. |
| `GEMINI_API_KEY introuvable` | Le fichier `.env` manque ou n'est pas à la racine du projet. |
| Erreur **429** | Quota gratuit atteint (requêtes par minute ou par jour). Attendre, ou changer de modèle dans `.env`. |
| Erreur **404** sur un modèle | Le nom du modèle n'existe pas pour ta clé. Lister les modèles (voir plus haut) et corriger `.env`. |
| Erreur **503** ou **504** | Modèle saturé. Le retry et le modèle de secours s'en occupent. Réessayer plus tard sinon. |
| « Je ne trouve pas suffisamment d'informations » | Aucun passage assez pertinent, ou documents non indexés. Lancer `python -m services.ingest`. |
| `st.iframe` introuvable | Streamlit trop ancien : `pip install -U streamlit` (1.56 ou plus). |
| Ctrl+C ne répond pas (Windows) | Cliquer dans le terminal, réessayer, ou fermer le terminal. |
| Avertissement `HF_TOKEN` au démarrage | Sans conséquence : le modèle d'embeddings est téléchargé sans compte Hugging Face. |

## Limites connues

- Quota gratuit de l'API Gemini : le nombre de questions par minute est limité.
- Pas de mémoire de conversation : chaque question est traitée indépendamment.
- PDF scannés non pris en charge (il faudrait un OCR).
- Prototype : SQLite et ChromaDB en local ne conviennent pas à une forte charge.

## Contribuer

1. Mettre à jour la branche principale : `git pull`
2. Créer une branche : `git checkout -b feature/nom-de-la-fonctionnalite`
3. Faire des commits courts et clairs : `git commit -m "Ajoute la suppression de conversation"`
4. Envoyer la branche : `git push -u origin feature/nom-de-la-fonctionnalite`
5. Ouvrir une *Pull Request* et la faire relire par un membre de l'équipe.

À ne jamais commiter : `.env`, les environnements virtuels (`.venv*`), `data/chroma/`, les bases SQLite et `__pycache__/`.

## Équipe

Groupe M1 PMF G1.4 – ECE – Projet P2027-2.
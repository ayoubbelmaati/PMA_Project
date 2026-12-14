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

**Accès** : inscription réservée aux adresses `@ece.fr` et `@edu.ece.fr`, avec mot de passe, code OTP par email et session personnelle.

## Stack technique

| Couche | Technologie |
|---|---|
| Langage | Python 3.12 |
| Interface | Streamlit (1.56 ou plus) |
| Extraction des documents | PyMuPDF, pymupdf4llm, python-docx, python-pptx |
| Embeddings | `intfloat/multilingual-e5-small` (sentence-transformers) |
| Base vectorielle | ChromaDB |
| Modèle de langage | Google Gemini (SDK `google-genai`) |
| Comptes et historique | Supabase Auth + PostgreSQL (RLS) |

## Structure du projet

```
PMA_Project/
├── app.py
├── requirements.txt
├── .streamlit/secrets.toml.example
├── components/
│   ├── chat.py
│   ├── login.py
│   ├── projects.py
│   └── styles.py
├── services/
│   ├── auth.py
│   ├── sessions.py
│   ├── history.py
│   ├── projects.py
│   ├── plan.py
│   ├── jobs.py
│   ├── ingest.py
│   ├── embeddings.py
│   ├── vectorstore.py
│   ├── rag.py
│   └── llm.py
├── supabase_sql/       # SQL migration (avoid shadowing the Python package)
├── database/          # Ancienne implémentation SQLite, inactive
└── data/
    ├── documents/
    └── chroma/        # Index vectoriel local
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
- Le plan gratuit de Supabase, l'envoi SMTP et les quotas Gemini ont des limites ; ChromaDB reste un index local.

## Contribuer

1. Mettre à jour la branche principale : `git pull`
2. Créer une branche : `git checkout -b feature/nom-de-la-fonctionnalite`
3. Faire des commits courts et clairs : `git commit -m "Ajoute la suppression de conversation"`
4. Envoyer la branche : `git push -u origin feature/nom-de-la-fonctionnalite`
5. Ouvrir une *Pull Request* et la faire relire par un membre de l'équipe.

À ne jamais commiter : `.env`, les environnements virtuels (`.venv*`), `data/chroma/`, les bases SQLite et `__pycache__/`.

## Équipe

Groupe M1 PMF G1.4 – ECE – Projet P2027-2.


## Comptes utilisateurs et données partagées

L'application utilise Supabase Auth et Postgres. Chaque compte possède ses conversations, ses messages et ses projets. Les mots de passe sont gérés et hachés par Supabase Auth. Les tables utilisent les politiques Row Level Security définies dans `supabase_sql/schema.sql`.

### Configuration locale

1. Crée un projet Supabase gratuit et exécute `supabase_sql/schema.sql` dans **SQL Editor**.
2. Dans **Authentication > Providers > Email**, active l'inscription email avec confirmation.
3. Dans **Authentication > Email Templates > Confirm signup**, configure le modèle pour afficher le code OTP Supabase `{{ .Token }}` (et non seulement le lien de confirmation).
4. Configure le SMTP dans Supabase pour l'envoi aux adresses ECE. Le SMTP par défaut de Supabase est limité aux destinataires préautorisés de l'équipe ; il ne convient pas à une inscription ouverte. Un fournisseur SMTP externe peut avoir une offre gratuite, sous réserve de ses quotas et de la vérification d'un domaine expéditeur.
5. Copie `.streamlit/secrets.toml.example` vers `.streamlit/secrets.toml`, puis renseigne l'URL Supabase, la clé publishable/anon et une clé Fernet générée avec la commande indiquée. Ne configure jamais la clé `service_role` dans l'application.
6. Sur Streamlit Community Cloud, ajoute les mêmes valeurs dans **App > Settings > Secrets**.

Les secrets Supabase servent uniquement au client public de l'application ; l'isolation des lignes est imposée par RLS. Le secret Fernet chiffre le jeton de session conservé dans un cookie de 30 jours.

L'historique SQLite local de l'ancienne version n'est pas importé automatiquement. L'application n'utilise plus cette base : les nouveaux échanges et projets sont enregistrés dans Supabase.




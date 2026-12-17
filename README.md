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

## Installation locale pas a pas

Ce guide prepare une installation neuve sur le poste d'un membre du groupe. Une connexion Internet est necessaire pour installer les paquets, telecharger le modele d'embeddings et acceder a Gemini et Supabase.

### Prerequis

- Python 3.12 et Git installes.
- Une cle API Gemini personnelle.
- L'acces au projet Supabase partage par le groupe (URL et cle publique/anon). Tous les membres doivent utiliser ce meme projet pour partager les donnees.
- Une adresse e-mail `@ece.fr` ou `@edu.ece.fr` pour creer un compte PMA.

Verifier les installations :

```powershell
py -3.12 --version
git --version
```

Sur macOS ou Linux, verifier avec `python3.12 --version`.

### 1. Recuperer le depot

Remplacer `<URL_DU_DEPOT>` par l'URL Git communiquee par le groupe :

```bash
git clone <URL_DU_DEPOT>
cd PMA_Project
```

Si le dossier clone porte un autre nom, entrer dedans avec `cd <NOM_DU_DOSSIER>`.

### 2. Creer et activer l'environnement Python

**Windows - PowerShell :**

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\Activate.ps1
```

Si PowerShell bloque l'activation, autoriser les scripts pour le compte courant puis relancer :

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\.venv312\Scripts\Activate.ps1
```

**macOS / Linux :**

```bash
python3.12 -m venv .venv312
source .venv312/bin/activate
```

`python --version` doit indiquer Python 3.12 et le terminal doit afficher `(.venv312)`.

### 3. Installer les dependances

Avec l'environnement active :

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

L'installation de `sentence-transformers` peut telecharger PyTorch et prendre plusieurs minutes. Le modele multilingue est telecharge au premier indexage ou a la premiere recherche.

### 4. Configurer Supabase (une fois pour le groupe)

Dans le projet Supabase partage :

1. Ouvrir **SQL Editor** et executer dans cet ordre `supabase_sql/schema.sql`, puis `supabase_sql/project_risks.sql`.
2. Dans **Authentication > Providers > Email**, activer l'inscription e-mail avec confirmation.
3. Dans **Authentication > Email Templates > Confirm signup**, verifier que le message envoie le code OTP `{{ .Token }}`. PMA attend un code de 8 chiffres.
4. Configurer SMTP dans Supabase pour envoyer les codes OTP. L'envoi par defaut peut etre limite aux membres du projet ; le responsable doit configurer un fournisseur SMTP et verifier le domaine expediteur pour ouvrir les inscriptions ECE.
5. Recuperer l'URL et la cle publique **publishable/anon** dans les parametres API. Ne jamais utiliser la cle `service_role` dans l'application.

Chaque membre cree ses secrets locaux :

**Windows - PowerShell :**

```powershell
Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml
```

**macOS / Linux :**

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Ouvrir `.streamlit/secrets.toml`, remplacer les valeurs d'exemple par l'URL et la cle publique du groupe, puis generer une cle Fernet :

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Copier le resultat dans `SESSION_COOKIE_KEY`. Chaque membre peut generer sa propre cle. Ne jamais commiter `secrets.toml` ni publier ces valeurs.

### 5. Configurer Gemini

Creer `.env` a la racine du depot et remplacer l'exemple par sa cle personnelle obtenue dans Google AI Studio :

```dotenv
GEMINI_API_KEY=COLLER_ICI_SA_CLE_PERSONNELLE
```

Les noms de modele sont facultatifs : l'application utilise ses valeurs par defaut. Ne pas envoyer ni commiter `.env`.

### 6. Indexer les documents sur ce poste

Les documents doivent etre sous `data/documents/`, dans un sous-dossier `openpm2`, `ece`, `projet` ou `general`. Les fichiers PDF, DOCX, PPTX, TXT et Markdown sont pris en charge.

Depuis la racine du depot :

```bash
python -m services.ingest
```

L'index est local dans `data/chroma/` et n'est pas partage via Supabase : chaque ordinateur le construit une fois. Relancer cette commande apres l'ajout ou la modification de documents. Pour reconstruire l'index :

```bash
python -m services.ingest --reset
```

### 7. Demarrer PMA

Depuis la racine du depot, avec `.venv312` active :

```bash
streamlit run app.py
```

Ouvrir l'adresse affichee dans le terminal, generalement <http://localhost:8501>. Creer un compte avec une adresse ECE, confirmer le code recu par e-mail, puis se connecter.

### Fichiers locaux

| Fichier ou dossier | Utilite | A commiter ? |
|---|---|---|
| `.env` | Cle Gemini personnelle | Non |
| `.streamlit/secrets.toml` | Acces Supabase et cle du cookie | Non |
| `.streamlit/secrets.toml.example` | Modele sans secrets | Oui |
| `data/chroma/` | Index documentaire local | Non |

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

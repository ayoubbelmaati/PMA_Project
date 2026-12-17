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

## Installation complete sur le PC d'un membre du groupe

Ce guide part d'un PC neuf. Suis les etapes dans l'ordre. Il faut une connexion Internet pour Git, les dependances, le modele d'embeddings, Gemini, Supabase et la confirmation du compte par email.

### Ce qu'il faut obtenir avant de commencer

| Element | Qui le fournit / ou l'obtenir | Ou le mettre |
|---|---|---|
| URL du depot Git | Le responsable du groupe, ou la page GitHub/GitLab du projet | Commande `git clone` ci-dessous |
| URL Supabase et cle publique `anon`/`publishable` | Le responsable du projet Supabase partage (voir la configuration Supabase ci-dessous) | `.streamlit/secrets.toml` |
| Cle API Gemini personnelle | Chaque membre la cree sur [Google AI Studio](https://aistudio.google.com/apikey) avec son compte Google | `.env`, a la racine du depot |
| Adresse email ECE | Chaque membre utilise son adresse `@ece.fr` ou `@edu.ece.fr` | Inscription dans PMA |

Chaque membre cree sa propre cle Gemini et sa propre cle de cookie. Toute l'equipe utilise le meme projet Supabase et donc les memes URL/cle publique. Ne partagez jamais les mots de passe, les cles Gemini ou les fichiers contenant des secrets. Les valeurs d'exemple dans le depot ne sont pas des cles utilisables.

### Etape 1 - Installer les outils requis

Installe Python **3.12** et Git si ce n'est pas deja fait :

- Python : [python.org/downloads](https://www.python.org/downloads/). Sous Windows, cocher **Add Python to PATH** pendant l'installation.
- Git : [git-scm.com/downloads](https://git-scm.com/downloads).

Ouvre PowerShell (Windows) ou un terminal (macOS/Linux), puis verifie :

```powershell
py -3.12 --version
git --version
```

Sur macOS/Linux, utilise `python3.12 --version` pour verifier Python. Il faut voir Python 3.12.x.

### Etape 2 - Telecharger le projet

Remplace `<URL_DU_DEPOT>` par l'adresse Git transmise par le groupe (bouton **Code** sur GitHub/GitLab, puis copier l'URL HTTPS) :

```bash
git clone <URL_DU_DEPOT>
cd PMA_Project
```

Si le dossier cree porte un autre nom, le `cd` doit utiliser ce nom. Toutes les commandes suivantes se lancent depuis ce dossier, celui qui contient `app.py`.

### Etape 3 - Creer l'environnement Python

**Windows - PowerShell :**

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\Activate.ps1
```

Si PowerShell refuse d'activer l'environnement, execute une seule fois la commande suivante, puis relance l'activation :

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\.venv312\Scripts\Activate.ps1
```

**macOS / Linux :**

```bash
python3.12 -m venv .venv312
source .venv312/bin/activate
```

Le debut de la ligne du terminal doit afficher `(.venv312)`. Verifie aussi avec `python --version` : la version doit etre 3.12.x. Il faudra reactiver cet environnement a chaque nouvelle ouverture du terminal avant de lancer PMA.

### Etape 4 - Installer les bibliotheques

Avec `(.venv312)` actif, depuis la racine du depot :

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

L'installation peut durer plusieurs minutes, notamment pour PyTorch et `sentence-transformers`. Le modele d'embeddings multilingue est telecharge lors de la premiere indexation/recherche. Il n'y a pas de cle Hugging Face a creer pour le fonctionnement normal.

### Etape 5 - Configurer le Supabase partage (responsable du groupe, une seule fois)

Les comptes, projets, conversations et messages sont stockes dans un seul projet Supabase partage. Un responsable le configure une fois, puis transmet aux membres **uniquement** l'URL du projet et sa cle publique `anon`/`publishable` par un canal prive.

1. Creer ou ouvrir le projet sur [Supabase](https://supabase.com/dashboard). Le niveau gratuit peut avoir des limites et ses conditions sont celles affichees par Supabase.
2. Dans **SQL Editor**, ouvrir le fichier local `supabase_sql/schema.sql`, copier tout son contenu dans une nouvelle requete et l'executer (**Run**). Recommencer avec `supabase_sql/project_risks.sql`. Executer ces deux scripts dans cet ordre, une seule fois pour le projet partage.
3. Dans Supabase, ouvrir **Authentication > Sign In / Providers > Email** (le libelle peut varier) et verifier que l'inscription e-mail est activee et que la confirmation d'adresse est exigee.
4. Dans les parametres Auth, regler la longueur de l'OTP a **8 chiffres** si ce reglage est disponible. Dans **Authentication > Email Templates > Confirm signup**, regler le modele pour afficher le code OTP `{{ .Token }}`. PMA refuse les codes qui ne font pas 8 chiffres.
5. Configurer l'envoi d'emails dans les parametres Auth/SMTP de Supabase. Sans un SMTP qui accepte les destinataires des membres, les codes de confirmation peuvent ne pas arriver. Le SMTP de test Supabase peut etre restreint. Le responsable doit suivre les instructions Supabase et celles du fournisseur SMTP choisi; les offres et quotas gratuits varient.
6. Ouvrir les parametres API du projet (souvent **Project Settings > API** ou **API Keys**) et copier :
   - l'URL du projet, de la forme `https://<project-ref>.supabase.co` ;
   - la cle publique `anon` (ancienne interface) ou `publishable` (nouvelle interface).

**N'utilisez jamais la cle `service_role` ou une cle `secret` dans PMA.** L'application utilise une cle publique et les regles RLS des scripts SQL pour isoler les donnees de chaque utilisateur. Chaque nouvel utilisateur doit ensuite s'inscrire avec son adresse `@ece.fr` ou `@edu.ece.fr` et confirmer le code OTP recu.

> Si le responsable du groupe a deja fait cette configuration, passe a l'etape suivante : ne cree pas un second projet Supabase.

### Etape 6 - Creer les secrets locaux Supabase

Chaque membre fait cette etape sur son PC. Depuis la racine du depot et avec l'environnement Python actif, copie le modele :

**Windows - PowerShell :**

```powershell
Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml
```

**macOS / Linux :**

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Ouvre `.streamlit/secrets.toml` avec un editeur de texte et remplace les trois valeurs d'exemple (par exemple `notepad .streamlit\secrets.toml` dans PowerShell). Genere une cle Fernet personnelle avec :

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Le fichier doit avoir cette forme (mets les vraies valeurs entre guillemets, sans chevrons) :

```toml
SUPABASE_URL = "https://<project-ref>.supabase.co"
SUPABASE_ANON_KEY = "<cle publique anon ou publishable du groupe>"
SESSION_COOKIE_KEY = "<cle Fernet generee sur ce PC>"
```

- `SUPABASE_URL` et `SUPABASE_ANON_KEY` : valeurs remises par le responsable Supabase.
- `SESSION_COOKIE_KEY` : resultat de la commande Python; une cle differente par membre est correcte. Elle chiffre le cookie de session persistante.

Le chemin complet est `PMA_Project/.streamlit/secrets.toml`. Ne colle pas ces valeurs dans le code Python, dans le README, dans un ticket ou dans Git. Le fichier `secrets.toml` est ignore par Git; seul `secrets.toml.example` doit etre partage.

### Etape 7 - Creer la cle Gemini personnelle

Chaque membre cree sa propre cle sur [Google AI Studio - API keys](https://aistudio.google.com/apikey) et consulte les conditions/quota affiches par Google. Une cle Gemini est personnelle; ne reutilise pas la cle d'un autre membre.

A la racine du depot (au meme niveau que `app.py`), cree un fichier nomme exactement `.env` (dans PowerShell, `notepad .env` le cree s'il n'existe pas) et ajoute :

```dotenv
GEMINI_API_KEY=COLLER_ICI_TA_CLE_PERSONNELLE
```

Remplace la valeur apres `=` par la cle fournie par Google, sans ajouter de guillemets. Il n'y a pas d'espace autour de `=`. Les variables `GEMINI_MODEL` et `GEMINI_FALLBACK_MODEL` sont facultatives : laisse-les absentes sauf si le responsable te donne des noms de modeles precis.

Emplacement : `PMA_Project/.env`. Ne mets pas cette cle dans `secrets.toml`, `app.py` ou Git. Chaque utilisateur doit avoir une cle valide et son quota API peut s'appliquer a son usage.

### Etape 8 - Verifier les documents et construire l'index RAG

Les documents de reference du depot se trouvent deja dans `data/documents/`. Ils sont classes sous `openpm2`, `ece`, `projet` ou `general`; formats acceptes : PDF, DOCX, PPTX, TXT et Markdown. Pour ajouter des documents, place-les dans le sous-dossier adapte, puis lance depuis la racine :

```bash
python -m services.ingest
```

Cette commande construit l'index ChromaDB sur le PC, dans `data/chroma/`. L'index n'est pas partage via Supabase; chaque membre doit le creer localement. Relance l'indexation apres avoir ajoute/modifie des documents. Pour reconstruire entierement l'index :

```bash
python -m services.ingest --reset
```

L'indexation initiale peut prendre du temps et telecharger le modele. Les documents originaux du depot doivent etre recuperes par Git; ne partage pas `data/chroma/`.

### Etape 9 - Demarrer et creer son compte PMA

Verifie que tu es dans le dossier du projet et que `(.venv312)` est actif. Lance :

```bash
streamlit run app.py
```

Ouvre l'URL locale affichee dans le terminal, normalement [http://localhost:8501](http://localhost:8501). Sur la page de connexion :

1. Choisis **Creer un compte** et saisis ton adresse ECE (`@ece.fr` ou `@edu.ece.fr`) et un mot de passe d'au moins 8 caracteres.
2. Recupere le code OTP a 8 chiffres dans ta boite mail (verifie les courriers indesirables), saisis-le dans PMA et confirme l'inscription.
3. Connecte-toi. Tes projets, conversations et messages sont enregistres dans le compte Supabase partage et isoles des comptes des autres membres.

Pour arreter le serveur, reviens au terminal et fais `Ctrl+C`. A la prochaine utilisation, ouvre un terminal dans le dossier, reactive `.venv312`, puis relance `streamlit run app.py`.

### Quels fichiers creer sur chaque PC ?

| Chemin depuis `PMA_Project/` | Qui le cree ? | Contenu |
|---|---|---|
| `.env` | Chaque membre | Sa cle `GEMINI_API_KEY` personnelle |
| `.streamlit/secrets.toml` | Chaque membre | URL et cle publique Supabase du groupe + sa cle `SESSION_COOKIE_KEY` |
| `.venv312/` | Chaque membre | Environnement et bibliotheques Python, cree localement |
| `data/chroma/` | Chaque membre | Index local, cree par `python -m services.ingest` |
| `.streamlit/secrets.toml.example` | Deja fourni | Modele sans secret, ne pas y mettre de vraie cle |

`.env`, `.streamlit/secrets.toml`, `.venv312/` et `data/chroma/` ne doivent jamais etre envoyes sur Git ou dans une conversation publique. Ne partagez pas votre cle API Gemini personnelle.

### Depannage courant

- **`No module named ...`** : active `.venv312`, puis relance `python -m pip install -r requirements.txt` avec ce meme Python.
- **`GEMINI_API_KEY introuvable`** : verifie que `.env` est a la racine a cote de `app.py`, que son nom n'est pas `.env.txt`, et que la cle est apres `GEMINI_API_KEY=`.
- **Erreur Supabase ou secrets manquants** : verifie le chemin `.streamlit/secrets.toml`, les noms exacts des trois variables TOML, l'URL et la cle publique. Ne colle pas la cle `service_role`.
- **Aucun code OTP recu** : verifie l'adresse, les spams et la configuration SMTP du projet partage; contacte son responsable si necessaire.
- **`Could not find table` / table absente** : le responsable doit executer `supabase_sql/schema.sql`, puis `supabase_sql/project_risks.sql`, dans le projet Supabase partage.
- **Aucune source RAG / aucun passage pertinent** : execute `python -m services.ingest` et verifie que les documents sont dans `data/documents/<categorie>/`.
- **Erreur de quota Gemini (429)** : la cle peut avoir atteint son quota; consulte son compte Google AI Studio et reessaie plus tard.
- **PowerShell bloque `Activate.ps1`** : applique l'instruction d'ExecutionPolicy de l'etape 3, puis reactive l'environnement.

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

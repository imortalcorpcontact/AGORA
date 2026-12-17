# AGORA

**Un lycée. Une communauté.**

AGORA est une plateforme communautaire destinée aux élèves et aux équipes éducatives.

> AGORA n'est pas affiliée à la Croix-Rouge de Brest et ne représente pas cet organisme.

## État actuel

Le dépôt contient maintenant un premier MVP technique connecté :
- inscription élève/professeur et connexion par session Bearer ;
- nouveaux comptes en attente de vérification ;
- initialisation ponctuelle des deux fondateurs ;
- gestion des rôles modérateur et administrateur ;
- création et découverte de serveurs, adhésions directes ou sur demande ;
- messages textuels dans les serveurs ;
- assistance des comptes non vérifiés ;
- suggestions persistées avec votes et statuts ;
- signalements de messages avec capture obligatoire ;
- file de modération, preuves privées et sanctions appliquées aux comptes/messages.

**Ce n'est pas encore une version de production.** Les fonctions non terminées comprennent notamment les profils complets, amis, messages privés, salons vocaux, pièces jointes générales, notifications temps réel, vérification documentaire automatisée, récupération de compte, 2FA, limitation de débit et durcissement contre les abus. Les clients Windows et Android ne sont pas encore développés. Le MVP doit être testé sur une base de données dédiée avant toute utilisation réelle.

## Architecture

- `backend/` : API Python/FastAPI, SQLAlchemy et migrations Alembic.
- `web/` : client Web React + TypeScript.
- `apps/android/` : futur client Android.
- `apps/desktop/` : futur client Windows.
- `docs/` : spécifications, architecture, sécurité et déploiement.
- `.github/workflows/` : lint, tests, validation des migrations et build Web.

## Démarrage local

Prérequis : Python 3.12+, Node.js 22+, PostgreSQL 15+.

### 1. Base de données

Créer une base PostgreSQL `agora` et un utilisateur dédié `agora_app`. Ne pas réutiliser la base de Foxy.

### 2. API

Depuis la racine du dépôt :

```bash
cd backend
python -m venv .venv
# Windows : .venv\\Scripts\\activate
# Linux/macOS : source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

Modifie `backend/.env` avec l'URL PostgreSQL, une origine Web autorisée et un secret aléatoire `AGORA_SETUP_SECRET` d'au moins 32 caractères. Ne publie jamais ce secret.

Toujours depuis `backend/` :

```bash
alembic -c ../alembic.ini upgrade head
uvicorn agora_api.main:app --reload
```

API : http://127.0.0.1:8000  
Documentation : http://127.0.0.1:8000/docs

### 3. Client Web

Dans un autre terminal :

```bash
cd web
npm install
npm run dev
```

Le client Web utilise `VITE_API_URL` comme origine de l'API ; par défaut `http://127.0.0.1:8000`.

### 4. Initialiser les deux fondateurs

1. Crée deux comptes via l'écran d'inscription Web.
2. L'opérateur de l'installation vérifie hors ligne que les deux adresses correspondent bien aux deux fondateurs autorisés.
3. Depuis un environnement sécurisé, appelle une seule fois `POST /api/v1/setup/founders` avec l'en-tête `X-Setup-Secret` et les deux adresses.
4. Supprime ensuite `AGORA_SETUP_SECRET` de l'environnement si l'initialisation est terminée, ou remplace-le par une valeur inutilisable.

L'opération marque les deux comptes vérifiés et leur attribue le rôle fondateur. Elle ne doit jamais être exposée à un client public. Les deux fondateurs ne peuvent pas retirer le rôle fondateur de l'autre.

## Sécurité et exploitation

- Les captures de signalement sont stockées hors du répertoire public.
- Configurer un chemin privé persistant pour `AGORA_REPORT_EVIDENCE_DIR`.
- Prévoir sauvegardes chiffrées, purge de preuves, HTTPS, reverse proxy, limitation de débit et surveillance.
- Ne pas utiliser de vraies pièces d'identité ni de données de mineurs pendant le développement.
- Lire [Sécurité](docs/securite.md) et [Modération](docs/moderation.md) avant toute bêta.

## Licence

Aucune licence open source n'est accordée pour le moment. Tous droits réservés jusqu'à décision explicite du propriétaire du projet.


## Fonctionnalités sociales et clients natifs

Voir [la documentation profils, amis, messages privés, voix et sécurité](docs/fonctionnalites-social-securite.md), [le client Windows](apps/desktop/README.md) et [le client Android](apps/android/README.md).


## Générer les applications natives

Le workflow manuel **Native apps** construit un installateur Windows (NSIS/MSI) et un APK Android de débogage. Dans GitHub : Actions → Native apps → Run workflow, puis renseigner l'URL HTTPS de l'API AGORA déjà déployée. Les artefacts sont disponibles dans l'exécution du workflow. L'APK de débogage n'est pas une version Play Store ; une version AAB doit être signée avec une clé de publication protégée.

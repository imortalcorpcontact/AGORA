# AGORA

**Un lycée. Une communauté.**

AGORA est une plateforme communautaire destinée aux élèves et aux équipes éducatives, avec une expérience cohérente sur le Web, Windows et Android.

> AGORA n'est pas affiliée à la Croix-Rouge de Brest et ne représente pas cet organisme.

## État du projet

Le dépôt contient le cahier des charges consolidé, les décisions produit, une architecture cible et un premier socle technique. **Ce dépôt n'est pas encore une version de production** : les fonctions sensibles (authentification, vérification des personnes, messagerie, voix, modération et stockage des documents) doivent être implémentées, auditées et testées avant toute ouverture.

## Principes

- Communauté réservée aux comptes vérifiés.
- Élèves et professeurs peuvent participer selon des permissions explicites.
- Aucun professeur ne reçoit automatiquement un accès aux messages privés d'un élève.
- Contrôles d'autorisation côté serveur.
- Protection renforcée des mineurs et minimisation des données.
- Interface sobre, éditoriale et distincte des interfaces existantes.
- Une API et une identité communes aux clients Web, Windows et Android.

## Structure

- `backend/` : API Python/FastAPI, tests et configuration.
- `web/` : application Web React + TypeScript.
- `apps/android/` : emplacement du futur client Android.
- `apps/desktop/` : emplacement du futur client Windows.
- `docs/` : spécifications, architecture, sécurité, feuille de route et décisions.
- `.github/workflows/` : intégration continue.

## Démarrage local

### API

```bash
cd backend
python -m venv .venv
# Windows : .venv\\Scripts\\activate
# macOS/Linux : source .venv/bin/activate
pip install -e ".[dev]"
uvicorn agora_api.main:app --reload
```

API : http://127.0.0.1:8000  
Documentation OpenAPI locale : http://127.0.0.1:8000/docs

### Web

```bash
cd web
npm install
npm run dev
```

Le client Web utilise `VITE_API_URL` (par défaut `http://127.0.0.1:8000/api/v1`).

## Configuration

Copier `backend/.env.example` vers `backend/.env` et adapter les valeurs. Ne jamais committer de secrets, clés, mots de passe, jetons ou documents d'identité.

## Développement

Consulter :
- [Cahier des charges](docs/cahier-des-charges.md)
- [Architecture](docs/architecture.md)
- [Sécurité et confidentialité](docs/securite.md)
- [Feuille de route](docs/roadmap.md)
- [Contribuer](CONTRIBUTING.md)

## Licence

Aucune licence open source n'est accordée pour le moment. Tous droits réservés jusqu'à décision explicite du propriétaire du projet.

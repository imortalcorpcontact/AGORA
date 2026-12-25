# AGORA

**La communauté étudiante, au même endroit.**

AGORA est une plateforme communautaire conçue pour permettre aux élèves de travailler ensemble, de partager leurs centres d'intérêt et de créer des communautés autour de leur établissement, de leurs études et de leurs projets.

AGORA est destinée en priorité aux élèves de l’établissement. L’accès des personnels (par exemple les professeurs) doit être explicitement activé et soumis à une vérification adaptée ; aucun compte non vérifié ne doit accéder aux espaces communautaires.

> AGORA n'est pas affiliée à la Croix-Rouge de Brest et ne représente pas cet organisme.

## Ce que propose AGORA

- **Communautés et serveurs** : espaces publics ou privés, accès sur demande, invitations et organisation par salons.
- **Scolaire et études supérieures** : espaces par matière, domaine et niveau d'études.
- **Échanges** : messages dans les serveurs, conversations privées entre amis et pièces jointes.
- **Vie étudiante** : profils personnalisables, amis, notifications et messages vocaux enregistrés.
- **Organisation** : rôles et permissions configurables selon le serveur.
- **Sécurité et modération** : comptes élèves vérifiés à partir d’un justificatif scolaire privé, signalements et outils de modération.
- **Suggestions** : les membres peuvent proposer des matières, fonctionnalités et améliorations.

## Clients et plateformes

- Application Web installable (PWA).
- Projet client Windows basé sur Tauri.
- Projet client Android basé sur Capacitor.

Les projets Windows et Android disposent d'un workflow de compilation, mais les installateurs et APK doivent encore être générés et testés. Ils ne sont pas annoncés comme disponibles au téléchargement.

## État du projet

Le dépôt contient un **MVP technique en préparation de démonstration**. Il peut servir à présenter le concept et les parcours déjà développés, mais il ne doit pas encore être présenté comme un service public ouvert aux inscriptions.

La branche `feature/agora-free-donations` prépare une version gratuite et une page d'information sur les dons (collecte désactivée). La branche n'est pas encore déployée en production. Les validations CI ne remplacent pas des tests sur appareils réels ni une revue de sécurité.

### Avant toute bêta avec de vrais utilisateurs

- Déployer l'API et PostgreSQL sur une infrastructure persistante.
- Configurer un domaine HTTPS, l'envoi d'e-mails, les clés secrètes et TURN.
- Compiler puis tester les clients Windows et Android.
- Vérifier les parcours complets avec plusieurs comptes de test.
- Vérifier la limitation de débit, l'analyse antivirus, les codes de secours 2FA et les règles de conservation des données.
- Réaliser une revue de sécurité, de confidentialité et de conformité adaptée à un public potentiellement mineur.
- Définir les responsables adultes de l'exploitation, de la modération, du support et de la gestion des signalements.
- Préparer un environnement de démonstration avec des comptes et des données fictifs.

## Architecture

- `backend/` : API Python/FastAPI, SQLAlchemy et migrations Alembic.
- `web/` : client Web React + TypeScript.
- `apps/desktop/` : client Windows Tauri.
- `apps/android/` : client Android Capacitor.
- `docs/` : cahier des charges, architecture, sécurité et exploitation.

## Démarrage local

Prérequis : Python 3.12+, Node.js 22+ et PostgreSQL 15+.

### 1. Base de données

Créer une base PostgreSQL `agora` et un utilisateur dédié `agora_app`. Ne pas réutiliser une base d'un autre projet.

### 2. API

Depuis la racine :

```bash
cd backend
python -m venv .venv
# Windows : .venv\\Scripts\\activate
# Linux/macOS : source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

Configurer les variables dans `backend/.env`, notamment l'URL PostgreSQL, l'origine Web autorisée et un secret aléatoire `AGORA_SETUP_SECRET` d'au moins 32 caractères. Ne jamais publier les secrets.

Puis :

```bash
alembic -c ../alembic.ini upgrade head
uvicorn agora_api.main:app --reload
```

API : http://127.0.0.1:8000  
Documentation : http://127.0.0.1:8000/docs

### 3. Client Web

Dans un second terminal :

```bash
cd web
npm install
npm run dev
```

Le client utilise `VITE_API_URL` comme origine de l'API ; par défaut `http://127.0.0.1:8000`.

### 4. Initialiser les deux fondateurs

La procédure d'initialisation des deux comptes fondateurs est décrite dans la documentation de sécurité. Elle doit être exécutée une seule fois depuis un environnement opérateur sécurisé, jamais depuis un client public. Vérifier les deux adresses autorisées hors ligne avant l'opération.

## Documentation

- [Présentation commerciale et scénario de démonstration](docs/presentation-commerciale.md)
- [Kit de présentation publique et démonstration](docs/kit-presentation-publique.md)
- [Plan de préparation à la commercialisation](docs/plan-commercialisation.md)
- [Discours de 3 minutes et guide de démonstration](docs/discours-presentation-3-minutes.md)
- [Feuille de route](docs/roadmap.md)
- [Architecture](docs/architecture.md)
- [Fonctionnalités sociales et sécurité](docs/fonctionnalites-social-securite.md)
- [Vérification des cartes scolaires et confidentialité](docs/verification-cartes-scolaires.md)
- [Charte de modération et protection des mineurs](docs/charte-moderation-protection-mineurs.md)
- [Responsabilités adultes et protection des mineurs](docs/responsabilites-adultes-protection-mineurs.md)
- [Hébergement Raspberry Pi](docs/hebergement-raspberry-pi.md)

## Licence

Aucune licence open source n'est accordée pour le moment. Tous droits réservés jusqu'à décision explicite du propriétaire du projet.

- [Checklist avant ouverture publique](docs/checklist-ouverture-publique.md)

- [Engagements AGORA pour les données des mineurs](docs/engagements-donnees-mineurs.md)
- [Politique de confidentialité — brouillon à valider](docs/politique-confidentialite-brouillon.md)
- [Politique de conservation — brouillon à valider](docs/politique-conservation-donnees-brouillon.md)
- [Registre RGPD — brouillon à compléter](docs/registre-traitements-brouillon.md)
- [Procédure droits RGPD et violations de données](docs/procedure-droits-et-violations-donnees.md)

- [Conditions d'utilisation — brouillon à valider](docs/conditions-utilisation-brouillon.md)
- [Mentions légales — modèle à compléter](docs/mentions-legales-a-completer.md)
- [Règlement de la communauté](docs/reglement-communaute.md)
- [Guide interne de l'équipe de modération](docs/guide-equipe-moderation-interne.md)
- [Plan de réponse aux incidents techniques](docs/plan-reponse-incidents-techniques.md)
- [Plan de bêta privée](docs/plan-bete-privee.md)
- [Matrice GO / NO-GO](docs/matrice-go-no-go.md)
- [Évaluation interne DSA](docs/evaluation-obligations-dsa.md)
- [Procédure de publication et retour arrière](docs/procedure-publication.md)
- [Politique de signalement des vulnérabilités](SECURITY.md)

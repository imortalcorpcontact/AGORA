# Architecture technique

## Choix de départ

Monorepo avec :
- API : Python 3.12+, FastAPI, Pydantic, SQLAlchemy 2, PostgreSQL.
- Web : React, TypeScript strict, Vite.
- Windows : enveloppe Tauri envisagée après stabilisation du Web.
- Android : React Native/Expo envisagé après validation des parcours et de l'API.
- Temps réel : WebSocket ou fournisseur dédié, à concevoir avec authentification et autorisation par canal.

Ces choix sont une base de travail et peuvent évoluer avant le lancement.

## Domaines backend

1. Identité, sessions et vérification.
2. Profils, confidentialité et préférences.
3. Annuaire, catégories et serveurs.
4. Membres, rôles et permissions.
5. Salons, messages et pièces jointes.
6. Amis et messages privés.
7. Suggestions, votes et suivi.
8. Notifications.
9. Modération, signalements et audit.
10. Console d'administration.

## Données

PostgreSQL sera la source de vérité. Les migrations seront versionnées. Les fichiers seront stockés dans un stockage objet privé, jamais dans un répertoire public arbitraire. Les URLs de téléchargement devront être temporaires et autorisées.

## Sécurité d'architecture

- Vérification d'identité séparée de l'authentification.
- Sessions révocables et rotation des jetons.
- Hachage robuste des mots de passe avec Argon2id.
- Permissions évaluées côté serveur à chaque action.
- Limitation de débit et protections anti-automatisation.
- Journal d'audit des actions administratives.
- Chiffrement en transit et au repos.
- Sauvegardes chiffrées et procédures de restauration.
- Aucun secret dans Git ou dans le bundle frontend.

## Environnements

Développement, préproduction et production séparés. Les comptes et données de test doivent être fictifs. Aucun document scolaire réel ne doit être utilisé dans les tests.

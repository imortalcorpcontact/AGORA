# Feuille de route AGORA

Dernière mise à jour : décembre 2026.

## État du MVP

| Domaine | État |
|---|---|
| Identité visuelle et cahier des charges | Spécifiés |
| API, base de données et migrations | MVP en place ; validation sur PostgreSQL de déploiement à faire |
| Inscription, connexion et sessions | Première version implémentée ; durcissement restant |
| Vérification des comptes | Flux de vérification par e-mail et mécanismes de vérification des comptes présents ; procédure réelle à configurer |
| Deux comptes fondateurs | Initialisation ponctuelle et protection du rôle fondateur implémentées ; procédure de production à auditer |
| Assistance des comptes en attente | API et interface de support disponibles |
| Communautés et adhésions | Serveurs publics/privés/sur demande ; tests réels restant à faire |
| Messages de serveur | MVP implémenté |
| Signalements et modération | Capture, preuve privée, file et actions de modération présentes ; parcours complet à retester |
| Suggestions | Création, votes et statuts persistés |
| Profils et amis | API et interface implémentées |
| Messages privés | Conversations entre amis et pièces jointes implémentées |
| Salons vocaux | WebRTC pair-à-pair ; petits groupes uniquement, TURN à configurer |
| Pièces jointes et invitations | Implémentées avec contrôles d'accès ; analyse antivirus à ajouter |
| Permissions par serveur | Rôles personnalisés et remplacements par salon présents ; couverture d’application incomplète à auditer et compléter avant ouverture |
| Notifications temps réel | Notifications persistées et WebSocket ; infrastructure mono-worker actuellement |
| Récupération et 2FA | Flux e-mail et TOTP ; défis de connexion 2FA à usage unique et stockés en base ; codes de secours et limitation de débit à ajouter |
| Client Web | PWA ; build automatisé |
| Client Windows | Projet Tauri et workflow de compilation ; installateur à générer et tester |
| Client Android | Projet Capacitor et workflow de compilation ; APK à générer et tester |

## Avant la bêta privée

1. Déployer PostgreSQL, API et client sur une infrastructure persistante.
2. Configurer HTTPS, SMTP, clés secrètes, répertoires privés et TURN.
3. Générer et tester les paquets Windows et Android sur appareils réels.
4. Tester les parcours d'inscription, vérification, amis, messages, voix, signalements et sanctions avec plusieurs comptes.
5. Ajouter limitation de débit, analyse antivirus, codes de secours 2FA et politique de conservation/purge.
6. Réaliser une revue de sécurité, de confidentialité et de protection des mineurs.
7. Vérifier les sauvegardes et la restauration.

## Avant l'ouverture publique

- Vérification d'identité/documentaire adaptée et proportionnée, sans collecte excessive de données.
- Tests de charge et audit de sécurité indépendants.
- Supervision, alertes, sauvegardes chiffrées et plan de réponse aux incidents.
- Redis ou autre relais partagé si plusieurs workers API sont utilisés.
- Serveur SFU pour les salons vocaux si les groupes deviennent importants.
- Conditions d'utilisation, politique de confidentialité, mentions légales et processus de modération.

## Limites techniques connues

- Les salons vocaux reposent sur un mesh WebRTC adapté aux petits groupes, pas à une grande audience.
- Les tickets WebSocket et l'état de signalisation vocale sont en mémoire : un seul worker API pour le moment.
- Les applications natives ont leurs sources et leur workflow de compilation, mais ne sont pas encore des binaires validés.
- Les tests automatisés ne remplacent pas des tests sur appareils réels ni un audit indépendant.

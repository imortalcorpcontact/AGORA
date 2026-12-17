# Feuille de route AGORA

| Domaine | État |
|---|---|
| Identité visuelle et cahier des charges | Spécifiés |
| API, base de données et migrations | MVP en place, à tester sur PostgreSQL réel |
| Inscription, connexion et sessions | Première version fonctionnelle, sécurité à renforcer |
| Vérification des comptes | Validation manuelle par rôle autorisé et bootstrap fondateur ; justificatifs et vérification e-mail à construire |
| Deux comptes fondateurs | Initialisation ponctuelle sécurisée ; protection du rôle implémentée |
| Assistance des comptes en attente | API et interface de support disponibles |
| Serveurs et adhésions | Serveurs publics/privés/sur demande ; gestion des demandes à tester |
| Messages textuels de serveur | API et interface Web MVP |
| Signalements | Capture obligatoire, preuve privée, notifications internes et file de modération |
| Sanctions | Avertissement, suppression du message, restriction et bannissement appliqués aux contrôles API |
| Suggestions | Création, votes et statuts persistés |
| Profils, amis et messages privés | À construire |
| Salons vocaux, pièces jointes et temps réel | À construire |
| Client Web | MVP connecté ; build CI à vérifier |
| Client Windows et installateur | À construire |
| Client Android | À construire |

## Avant une bêta privée

- Ajouter limitation de débit, vérification e-mail, récupération de compte et 2FA.
- Ajouter rôles et permissions détaillés par serveur, invitations et modération serveur.
- Définir conservation/purge des preuves et analyse anti-malware.
- Ajouter tests d'intégration PostgreSQL pour inscription, sessions, adhésions, messages, signalements, sanctions, support et suggestions.
- Faire une revue de sécurité et tester la restauration des sauvegardes.
- Tester sur le Raspberry Pi et sur des appareils réels.

## Avant publication

Finaliser profils, amis, messages privés, voix, notifications, applications Windows/Android, accessibilité, charge, sécurité, conformité et procédures de support.


## Mise à jour — socle communautaire et clients

### Implémenté dans la branche `feature/agora-functional-core`
- Profils : biographie, statut, thème, pronoms, avatar et bannière.
- Amis : demandes, acceptation/refus, liste, retrait et blocage.
- Messages privés entre amis, avec pièces jointes.
- Fichiers dans les messages de serveur, pièces jointes privées DM et images de profil.
- Invitations serveur limitées par durée et nombre d'utilisations.
- Permissions par rôle et par serveur, affectation des rôles et expulsion selon permission.
- Salons vocaux WebRTC pair-à-pair avec signalisation WebSocket.
- Notifications persistées et flux WebSocket.
- Vérification d'adresse e-mail, réinitialisation de mot de passe, 2FA TOTP chiffrée.
- Client PWA, projet Windows Tauri et projet Android Capacitor.
- Workflow manuel pour construire un installateur Windows et un APK Android à partir d'une URL d'API HTTPS.

### Avant bêta privée
- Déployer PostgreSQL, API et client sur le Raspberry Pi avec HTTPS.
- Configurer SMTP réel, clés secrètes, répertoires privés et TURN.
- Compiler et tester les paquets Windows et Android sur appareils réels.
- Tester les flux de compte et de modération avec plusieurs comptes de test.
- Ajouter limitation de débit, scan antivirus, codes de secours 2FA et politique de conservation des fichiers/preuves.
- Remplacer le relais WebSocket en mémoire par un bus partagé si plusieurs workers API sont utilisés.

### Avant ouverture publique
- Vérification documentaire adaptée aux mineurs et revue RGPD.
- Tests de charge et sécurité indépendants.
- Sauvegardes chiffrées, supervision, alertes et plan de restauration.
- Pour les salons vocaux à grande échelle, passer du mesh WebRTC à un SFU.

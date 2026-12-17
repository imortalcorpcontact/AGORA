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

# AGORA — Plan de bêta privée

> **Usage interne.** La bêta ne commence qu'après levée des bloqueurs juridiques, sécurité et protection des mineurs listés dans la checklist d'ouverture. Ce document ne constitue pas une autorisation d'accueillir des élèves.

## 1. Objectif

Vérifier le fonctionnement réel d'AGORA avec un petit groupe autorisé, dans un environnement isolé et avec des données minimales. La bêta sert à détecter les défauts, pas à démontrer une conformité juridique.

## 2. Conditions d'entrée — toutes obligatoires

- Responsable adulte/structure exploitante désigné par écrit.
- Périmètre d'âge et modalités d'inscription validés.
- Mentions légales, CGU, politique de confidentialité et règlement relus et approuvés.
- Bases légales, sous-traitants, contrats et durées de conservation décidés.
- AIPD réalisée si nécessaire et mesures résiduelles acceptées.
- Signalement illégal, recours, escalade mineurs et permanence réellement opérationnels.
- CI backend, web, migrations, tests, CodeQL et build natif verts sur le commit candidat.
- Sauvegarde hors site et restauration complète testées.
- Tests d'autorisation, suppression de compte, upload, messages privés et séparation des rôles réussis.
- APK/Windows testés sur appareils réels ; canal de mise à jour et retour arrière documentés.
- Support, contact sécurité et référent adulte joignables.

## 3. Périmètre et taille

- Commencer avec un groupe très restreint, explicitement autorisé par le responsable adulte.
- Fixer un plafond de comptes et de serveurs avant l'ouverture : [valeur à déterminer selon la capacité de modération et de l'infrastructure].
- N'activer que les fonctions qui ont passé leurs tests.
- Désactiver temporairement toute fonction non nécessaire ou insuffisamment sécurisée.
- Ne pas inviter d'élèves via des listes d'établissements sans base légale, information et autorisation appropriées.

## 4. Données de test

- Utiliser des comptes fictifs en préproduction pour les tests fonctionnels.
- Ne jamais demander de vraie carte scolaire ou de pièce d'identité pour un test de démonstration.
- Si une vérification réelle est indispensable pendant une bêta, appliquer le parcours validé, limiter l'accès et supprimer le justificatif dès la décision.
- Ne pas importer de carnet d'adresses, listes de classes ou fichiers d'élèves.
- Ne pas utiliser de vrais incidents pour entraîner les modérateurs ; utiliser des scénarios simulés.

## 5. Scénarios de test obligatoires

| Scénario | Résultat attendu | Preuve |
|---|---|---|
| Inscription / vérification | accès bloqué tant que le parcours requis n'est pas terminé | captures de test sans données réelles |
| Permissions d'un serveur | un membre ne peut pas lire/modifier un espace interdit | tests automatisés |
| Messages privés | seuls les participants autorisés peuvent lire | test multi-comptes |
| Fichiers et audio | contrôle de type, taille, accès privé, suppression physique | tests upload/suppression |
| Signalement | création, attribution, notification et suivi fonctionnent | dossier fictif |
| Recours | décision réexaminée par une personne différente si possible | dossier fictif |
| Suspension | sessions révoquées et accès bloqué | test API |
| Suppression de compte | base, pièces jointes, profils et files d'attente traités | rapport de test |
| Incident sécurité | escalade, confinement et restauration simulés | exercice horodaté |
| Mobile / desktop | affichage, notifications, réseau instable, mise à jour | fiches appareils |
| Charge | latence, erreurs, CPU, mémoire et disque sous plafond défini | rapport de charge |

## 6. Surveillance quotidienne pendant la bêta

Le responsable adulte désigne un opérateur pour examiner :
- disponibilité API et Web ;
- taux d'erreurs et files d'e-mails ;
- espace disque, mémoire et charge ;
- sauvegardes et résultats de restauration ;
- signalements urgents en attente ;
- incidents de sécurité et demandes de droits ;
- plaintes, recours et défauts d'accessibilité.

Ne pas collecter de métriques nominatives ou de contenu de messages pour la seule curiosité opérationnelle.

## 7. Critères d'arrêt immédiat

Suspendre les inscriptions ou désactiver la fonction concernée en cas de :
- accès non autorisé à des messages, fichiers ou justificatifs ;
- signalement P0 non pris en charge faute de personnel habilité ;
- compromission d'un compte administrateur ou d'une clé de production ;
- perte de données ou restauration non fiable ;
- bug permettant de contourner la vérification ou les permissions ;
- absence du responsable adulte ou du référent de protection ;
- capacité de modération dépassée.

Le responsable incident consigne la décision et informe les utilisateurs de manière adaptée.

## 8. Sortie de bêta

La bêta ne devient pas automatiquement publique. Une revue formelle vérifie les incidents, la capacité, les tests, les demandes de droits, les coûts, les sauvegardes et les moyens de modération. L'ouverture progressive doit être décidée et signée par le responsable adulte.

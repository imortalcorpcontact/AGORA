# Feuille de route AGORA — évolution communautaire et scolaire

Objectif : livrer les fonctionnalités par lots cohérents, avec migrations réversibles, contrôles d'accès côté API, tests et interface responsive. Les fonctions ne sont considérées comme terminées qu'après tests et vérification sur l'instance Raspberry Pi.

## Principes non négociables
- Les permissions sont vérifiées côté serveur, jamais uniquement masquées dans l'interface.
- Les actions de modération sont justifiées, horodatées et auditables.
- Les données personnelles (notamment les adresses IP et les preuves de signalement) sont minimisées, protégées et soumises à une durée de conservation.
- Les bannissements empêchent la reconnexion et l'accès aux espaces, y compris les groupes de classe.
- Les sauvegardes sont chiffrées, séparées du Pi et accompagnées de tests de restauration.
- Interface utilisable sur ordinateur, mobile et applications AGORA.

## Lot 1 — Modération, sanctions et recours
- Catégorie dédiée aux comptes supprimés, avec motif, date et acteur de la suppression.
- Bannissements temporaires et définitifs, révocation immédiate des sessions et expulsion de tous les serveurs et groupes de classe.
- Conservation des appartenances avant expulsion pour restauration contrôlée après expiration d'une sanction temporaire.
- Blocage IP avec stockage minimisé (empreinte HMAC plutôt que journalisation brute), limites de durée, exceptions fondateur et protection contre les faux en-têtes proxy.
- Suppression globale des messages par les fondateurs, avec justification et journal d'audit.
- Historique des sanctions, corbeille de modération à durée limitée et procédure d'appel.
- File de modération pour les comptes supprimés et dossiers de recours.
- Détection et signalement des comportements suspects et anti-spam, sans sanction automatique opaque.

Critères de validation : tests des droits par rôle, impossibilité de contourner un ban via une session existante ou une nouvelle connexion, expulsion vérifiée des serveurs classiques et de classe, restauration sans doublons, audit des actions sensibles.

## Lot 2 — Traçabilité et administration
- Journal d'activité du staff (sanctions, suppressions, rôles, permissions, modifications de salons et serveurs).
- Tableau de bord fondateur (comptes, serveurs, messages, signalements et sanctions) avec données agrégées.
- Mode maintenance administrable et page d'état des services.
- Gestion des sessions et déconnexion à distance d'un appareil.
- Historique des changements de rôles et permissions.
- Appels de sanction accessibles depuis l'espace membre et la file staff.

Critères de validation : seules les personnes autorisées voient les informations, les entrées d'audit ne sont pas modifiables depuis l'API normale, et chaque action sensible crée une trace.

## Lot 3 — Sauvegardes et continuité
- Sauvegardes automatiques de PostgreSQL et des fichiers téléversés.
- Chiffrement avant transfert vers un stockage externe au Raspberry Pi.
- Politique de rétention configurable et vérification d'intégrité.
- Alertes en cas d'échec et procédure documentée de restauration.
- Test de restauration périodique dans un environnement isolé.

Critères de validation : restauration complète démontrée, secrets absents du dépôt Git, sauvegardes non exposées publiquement.

## Lot 4 — Messagerie et confort communautaire
- Réactions aux messages, réponses avec aperçu du message cité, messages épinglés.
- Brouillons automatiques locaux, statuts personnels et recherche avancée.
- Notifications configurables par salon et catégories.
- Anti-spam et limites de débit cohérents pour messages, invitations et créations.
- Pièces jointes et recherche de fichiers avec contrôles d'accès.

Critères de validation : permissions appliquées à chaque endpoint, synchronisation cohérente, expérience mobile correcte et tests des cas hors ligne/erreur.

## Lot 5 — Calendrier et révisions
- Calendrier partagé pour devoirs, contrôles et événements.
- Emploi du temps personnel.
- Espace de révision avec fiches, quiz, exercices et ressources classés par matière et niveau.
- Groupes de travail privés et entraide avec statut « résolu ».
- Espace professeur pour ressources et annonces, après vérification de l'identité du personnel.
- Bibliothèque communautaire avec modération des fichiers et signalement.

Critères de validation : visibilité selon l'établissement, la classe et les rôles ; protection des documents ; interface mobile ; tests des fuseaux horaires et des droits d'accès.

## Lot 6 — Communauté et identité AGORA
- Événements du lycée et inscriptions.
- Badges de contribution axés sur l'entraide, sans classement public culpabilisant.
- Profils et statuts personnalisables.
- Suggestions de matières et fonctionnalités avec suivi de statut.

## Ordre de livraison
1. Lot 1 (sécurité et modération).
2. Lot 2 (audit, recours et administration).
3. Lot 3 (sauvegardes et restauration).
4. Lot 4 (messagerie).
5. Lot 5 (calendrier, révisions et groupes).
6. Lot 6 (événements et identité communautaire).

Chaque lot doit être livré en sous-étapes testables. Ne pas appliquer une migration en production avant validation de son code, de son downgrade et des tests associés.

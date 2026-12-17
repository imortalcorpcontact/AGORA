# Signalements et modération AGORA

## Parcours membre

1. Depuis un message, ouvrir le menu d'actions puis choisir « Signaler ».
2. Choisir un motif : harcèlement, insultes, menace, contenu inapproprié, spam, discrimination ou autre.
3. Joindre au moins une capture d'écran (obligatoire) et, si souhaité, ajouter une explication.
4. Confirmer l'envoi après un rappel de ne pas inclure de données personnelles inutiles.

Le formulaire affiche clairement que le signalement est confidentiel et qu'il ne garantit pas une sanction. Le message original et son contexte minimal sont conservés avec le dossier afin d'éviter qu'une capture seule soit interprétée hors contexte.

## File réservée à l'équipe

Les dossiers apparaissent dans une file privée de modération. Les personnes ayant accès sont :
- modérateurs disposant explicitement de la permission de traiter les signalements ;
- administrateurs AGORA ;
- les deux comptes fondateurs.

Les notifications sont internes à AGORA. Elles ne doivent pas contenir la capture en pièce jointe dans un canal ordinaire : elles renvoient vers une page protégée, après vérification des permissions côté API.

Chaque consultation d'une preuve et chaque action de modération sensible doivent être journalisées.

## Décisions possibles

- Sans suite : preuve insuffisante ou comportement non contraire aux règles.
- Avertissement : rappel des règles.
- Retrait du message : suppression ou masquage suivant les règles de conservation.
- Restriction temporaire : limitation ciblée de certaines fonctions.
- Exclusion temporaire.
- Bannissement.

Une décision doit inclure un motif interne et, lorsqu'une sanction est appliquée, une explication communiquée à la personne sanctionnée. Les sanctions sont proportionnées et peuvent être contestées via le support AGORA. Aucun signalement ne déclenche de sanction automatique.

## Modèle de données cible

### reports
- id, reporter_user_id, reported_message_id, reported_user_id
- reason, description, status (open, reviewing, action_taken, dismissed)
- created_at, updated_at, assigned_to (nullable)

### report_evidence
- id, report_id, storage_key, mime_type, byte_size, sha256, created_at, expires_at
- Les octets de la preuve sont dans un stockage privé, pas dans la base ni dans un dossier public.

### moderation_actions
- id, report_id, moderator_user_id, target_user_id
- action_type, reason, duration_until (nullable), created_at

### moderation_audit_log
- id, actor_user_id, event_type, report_id, metadata minimale, created_at
- Pas de modification/suppression via les routes ordinaires.

## Sécurité obligatoire

- Contrôle d'accès côté serveur à chaque lecture de dossier et de preuve.
- Vérification réelle du format du fichier, taille plafonnée, nom aléatoire, analyse antivirus si disponible.
- Stockage privé ; aucune URL publique permanente. Accès via téléchargement authentifié ou URL signée de courte durée.
- Limitation du nombre de signalements et des tentatives de dépôt.
- Protection contre les doublons et les signalements abusifs.
- Ne pas révéler l'identité du déclarant à la personne signalée par défaut.
- Politique de conservation courte et explicite, suppression contrôlée des preuves après expiration du dossier.
- Les rôles de modération ne peuvent appliquer que les sanctions autorisées par leurs permissions.
- Les deux fondateurs restent protégés par la règle de gouvernance convenue : aucun ne peut rétrograder ou supprimer l'autre.

## Statuts proposés

- Reçu
- En examen
- Décision prise
- Classé sans suite

L'auteur du signalement peut voir l'état général de son dossier, mais pas les notes internes, les preuves d'autres dossiers ni les informations privées de l'équipe de modération.

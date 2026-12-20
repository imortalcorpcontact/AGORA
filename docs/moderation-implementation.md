# Signalements et modération AGORA

## Parcours membre
- Un membre vérifié signale un message depuis l'interface.
- Le message doit exister, être visible et appartenir à un serveur dont le membre fait partie.
- Une capture PNG, JPEG ou WebP est obligatoire (5 Mo maximum).
- Les doublons ouverts par le même membre sur le même message sont refusés.
- Le signalement est envoyé à la file du personnel.

## Parcours équipe
- Les rôles modérateur, administrateur et fondateur reçoivent une notification interne et peuvent ouvrir la file.
- La preuve est stockée hors du répertoire public et son téléchargement est réservé au personnel.
- Chaque décision exige une justification et est inscrite dans le journal d'audit.
- Les modérateurs peuvent classer sans suite ou donner un avertissement.
- Les administrateurs et fondateurs peuvent aussi retirer le message, restreindre temporairement l'envoi, suspendre temporairement ou bannir définitivement.
- Les comptes fondateurs sont protégés contre les sanctions via ce flux.

## Routes principales
- `POST /api/v1/reports`
- `GET /api/v1/moderation/reports`
- `GET /api/v1/moderation/reports/{id}/evidence`
- `GET /api/v1/moderation/evidence/{id}`
- `GET /api/v1/moderation/notifications`
- `POST /api/v1/moderation/reports/{id}/decision`

## Sécurité et limites
La capture est validée par signature de fichier, mais cette vérification n'est pas un antivirus. Avant une bêta, ajouter analyse anti-malware, quotas, purge automatique et politique de conservation, journalisation des accès aux preuves et procédure de contestation. Les notifications sont internes à l'application, pas des notifications push ou e-mail. Les sanctions sont appliquées aux routes de serveur/messages ; les fonctions futures (DM, voix, invitations) devront aussi les vérifier.

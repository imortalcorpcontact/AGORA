# Mise en service technique des signalements

## API actuellement ajoutée

- `POST /api/v1/reports` : dépôt d'un signalement authentifié avec capture obligatoire.
- `GET /api/v1/moderation/reports` : file des dossiers, réservée aux rôles de modération.
- `GET /api/v1/moderation/reports/{id}/evidence` : métadonnées de la preuve.
- `GET /api/v1/moderation/evidence/{evidence_id}` : téléchargement protégé de la capture.
- `POST /api/v1/moderation/reports/{id}/decision` : décision et journalisation.

Les sessions sont recherchées par empreinte SHA-256 du jeton Bearer, conformément au champ `user_sessions.token_hash`. Seuls les comptes vérifiés peuvent déposer un signalement. Les rôles `moderator`, `admin` et `founder` sont stockés séparément des types de compte.

## Dépendance de migration

Après configuration de `AGORA_DATABASE_URL` et installation des dépendances du backend :

```bash
pip install -e "./backend[dev]"
alembic -c alembic.ini upgrade head
```

Configurer le répertoire privé des preuves avec `AGORA_REPORT_EVIDENCE_DIR`. Il doit être hors du dossier servi par le serveur web, appartenir à l'utilisateur du service API et ne pas être accessible en lecture publique. Prévoir des sauvegardes chiffrées et une politique de purge.

## Limites à résoudre avant bêta

Le dépôt ne possède pas encore le système complet de messages, le service de session/connexion, le panneau de modération web, les notifications internes, ni le moteur central qui applique réellement les sanctions aux comptes et aux messages. Le champ `message_id` est donc pour l'instant un identifiant externe fourni par le futur module de messagerie. Les rôles doivent être attribués via une procédure d'administration sécurisée avant d'ouvrir l'accès à la file.

Les captures acceptées sont PNG, JPEG et WebP, 5 Mo maximum. La validation de signature n'est pas un antivirus : intégrer une analyse anti-malware avant toute ouverture en production. Les durées de conservation et la procédure de contestation doivent être fixées dans la politique de confidentialité. Ne pas exposer l'API publiquement avant revue de sécurité.

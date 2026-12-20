# Profils, social, messages privés, fichiers, voix et sécurité

## API disponible
- Profils : `GET /profiles/{handle}`, `PUT /profiles/me`, `POST /profiles/me/assets?kind=avatar|banner`.
- Amis : `POST /friends/requests`, `GET /friends`, `GET /friends/requests`, acceptation/refus, blocage et déblocage.
- Messages privés : `GET /dm/{user_id}/messages`, `POST /dm/{user_id}/messages`. Seuls les amis peuvent ouvrir une conversation.
- Fichiers : `POST /files`, taille maximale 25 Mo, liste de types autorisés, contrôle de signature pour PNG/JPEG/WebP/PDF. Les fichiers de serveur et les pièces jointes DM sont accessibles uniquement aux membres/participants autorisés.
- Invitations : création limitée en nombre d'utilisations et dans le temps, stockage du hash du code, acceptation via `/invites/{code}/accept`.
- Permissions : règles par rôle et par serveur ; lecture, envoi, fichiers, gestion des messages/salons/rôles, invitations, expulsion et voix. Le propriétaire gère les permissions et affecte les rôles.
- Notifications : persistées en base et diffusées par WebSocket avec ticket éphémère.
- Voix : salons persistés et signalisation WebSocket pour WebRTC pair-à-pair.

## E-mail et compte
- L'inscription crée un lien de vérification valable une heure.
- Un administrateur ne peut valider un compte qu'après vérification de l'adresse e-mail.
- Récupération du mot de passe par lien à usage unique valable une heure ; les sessions existantes sont révoquées après changement.
- Double authentification TOTP facultative, secret chiffré avec Fernet. L'utilisateur doit sauvegarder les codes de secours de son application ; AGORA ne conserve pas de code de secours pour le moment.

## Variables obligatoires / recommandées
Copier `backend/.env.example` dans `backend/.env` et définir des secrets uniques :
- `AGORA_DATABASE_URL` : PostgreSQL.
- `AGORA_SETUP_SECRET` : secret aléatoire d'au moins 32 caractères, différent de tout mot de passe.
- `AGORA_TWO_FACTOR_ENCRYPTION_KEY` : clé Fernet générée avec `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
- `AGORA_SMTP_HOST`, `AGORA_SMTP_PORT`, `AGORA_SMTP_USERNAME`, `AGORA_SMTP_PASSWORD`, `AGORA_SMTP_FROM`, `AGORA_SMTP_STARTTLS` : serveur d'envoi réel. En développement, Mailpit peut être utilisé.
- `AGORA_PUBLIC_WEB_URL` : URL publique du client Web.
- `AGORA_ATTACHMENT_DIR` et `AGORA_REPORT_EVIDENCE_DIR` : dossiers privés, hors du dossier servi par le serveur Web.
- `AGORA_ICE_SERVERS_JSON` : serveurs STUN/TURN WebRTC. Configurer un vrai TURN (coturn ou fournisseur) avec identifiants temporaires avant d'exposer les salons vocaux.

Les tickets WebSocket sont à usage unique et stockés en mémoire. Le relais vocal et les tickets supposent un seul processus API ; un déploiement multi-worker nécessite un stockage partagé (Redis) et un relais de signalisation partagé.

## Limites à traiter avant ouverture publique
- Les fichiers sont contrôlés par type et signature, mais aucun antivirus/CDR n'est encore intégré. Ne pas autoriser des exécutables.
- Limitation de débit, anti-bruteforce, CAPTCHA/anti-bot et verrouillage progressif restent nécessaires.
- Les notifications WebSocket utilisent un polling périodique des notifications persistées.
- La voix est une topologie mesh WebRTC côté navigateur, adaptée à de très petits groupes. Ce n'est pas un SFU ; pour des groupes importants, utiliser LiveKit/mediasoup ou un service équivalent.
- Ajouter codes de secours 2FA, audit de récupération, tests de charge, politique de rétention des fichiers et sauvegardes chiffrées.
- Le stockage local des pièces jointes doit être sauvegardé et surveillé. En production, envisager un stockage objet privé.
- Les applications Tauri et Capacitor sont des projets sources. Les installateurs Windows et APK/AAB doivent être compilés et signés dans leurs environnements natifs, avec l'URL HTTPS de l'API configurée.

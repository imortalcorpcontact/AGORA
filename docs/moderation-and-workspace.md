# Modération et espace scolaire AGORA

## Migrations
Cette évolution ajoute les révisions Alembic `0018_platform_workspace` et `0019_message_trash`. Elles doivent être appliquées dans l'ordre après validation CI et sauvegarde de la base.

## Bannissements IP
Le blocage IP reste inactif tant que les paramètres suivants ne sont pas ajoutés au fichier `backend/.env` (ou à l’environnement réel du service backend) :
- `AGORA_IP_BAN_SECRET` : secret stable d'au moins 32 caractères, conservé dans le fichier d'environnement protégé du backend. Ne pas le committer. Ne pas le changer après création des blocages, sinon les empreintes existantes ne correspondront plus.
- `AGORA_TRUSTED_PROXY_IPS` : liste séparée par des virgules des adresses exactes des proxys de confiance qui transmettent `X-Real-IP`.

Le backend n'accepte `X-Real-IP` que si l'adresse du pair HTTP est dans cette liste. Nginx doit remplacer ce champ avec l'adresse source réelle (`proxy_set_header X-Real-IP $remote_addr;`) et ne pas relayer aveuglément une valeur fournie par le client. N'ajouter que les adresses de proxy réellement utilisées par l'installation. Sans configuration de proxy fiable, le blocage se base sur l'adresse du pair observée par FastAPI.

Les adresses sont stockées sous forme d'empreinte HMAC ; elles ne sont pas réaffichées dans le panneau. Une empreinte IP peut toujours concerner plusieurs personnes derrière un réseau partagé : vérifier le contexte et préférer une durée limitée quand c'est adapté.

## Bannissements de compte
Les bannissements temporaires et définitifs révoquent les sessions et retirent les adhésions à tous les serveurs, y compris les serveurs de classe. Les anciennes adhésions sont conservées pour une restauration contrôlée à l'expiration ou après levée par un fondateur. Les inscriptions de classe restent en place afin de ne pas perdre l'affectation scolaire, mais la provision automatique ignore les comptes bannis.

Les recours sont accessibles depuis la page « Mes recours ». Une session peut être recréée après connexion afin de déposer un recours ; les routes communautaires restent bloquées tant que la sanction est active.

## Comptes supprimés
Le compte est anonymisé, les sessions sont révoquées et le profil ainsi que la preuve de carte scolaire sont supprimés. Une empreinte SHA-256 de l'adresse e-mail est conservée pour empêcher sa réutilisation via le formulaire d'inscription. Le motif, le pseudonyme antérieur et l'identifiant de dossier restent accessibles uniquement au fondateur.

## Corbeille de modération
Les messages supprimés via les outils fondateur ou les décisions de signalement sont conservés 30 jours dans la corbeille. Les fondateurs peuvent restaurer les messages avant échéance. Le nettoyage des entrées expirées est disponible via `POST /api/v1/admin/purge-message-trash` et doit être planifié si une purge automatique est souhaitée.

## Maintenance et sessions
Le mode maintenance bloque les routes qui exigent un compte vérifié, tout en laissant les routes d'authentification et les outils du personnel accessibles. Les fondateurs disposent des statistiques agrégées et de la révocation de sessions.

## Espace scolaire
Le calendrier, les ressources et les quiz peuvent être globaux ou limités à une classe. Les ressources et quiz de classe ne sont renvoyés qu'aux membres inscrits dans cette classe. Les réponses des quiz ne sont jamais incluses dans la liste publique : elles ne sont révélées qu'après la correction d'une tentative.

## Sauvegardes
Le script `scripts/backup_agora.sh` chiffre les sauvegardes avec age. Conserver la clé privée age hors du Raspberry Pi, configurer un stockage distant indépendant et tester une restauration complète avant de compter sur le dispositif.

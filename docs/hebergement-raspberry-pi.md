# Hébergement sur Raspberry Pi 4

AGORA est conçue pour être hébergée indépendamment sur un Raspberry Pi 4 en ARM64.
Ce guide prépare l'installation ; il ne signifie pas que le serveur est déjà déployé.

## Isolation

- Répertoire recommandé : `/opt/agora` (ou un compte système dédié).
- Base PostgreSQL : `agora`.
- Rôle PostgreSQL : `agora_app`.
- Port API interne prévu : `8100`.
- Ne pas réutiliser les bases, rôles, services, ports ou fichiers d'une autre application.
- Ne jamais exposer PostgreSQL directement à Internet.

## Pré-requis

- Raspberry Pi OS 64 bits à jour.
- Python 3.12 ou plus récent compatible ARM64.
- PostgreSQL local.
- Un utilisateur système non privilégié pour exécuter AGORA.
- Un pare-feu et un reverse proxy HTTPS avant tout accès public.

## Préparer PostgreSQL

Depuis une session administrateur PostgreSQL, créer un rôle et une base dédiés.
Choisir un mot de passe unique et le saisir de façon interactive ; ne pas le placer dans Git.

```sql
CREATE ROLE agora_app LOGIN;
\password agora_app
CREATE DATABASE agora OWNER agora_app;
```

## Configuration

Copier `backend/.env.example` vers un fichier `.env` non versionné.
Renseigner `AGORA_DATABASE_URL` avec le mot de passe choisi.
Restreindre les droits du fichier :

```bash
chmod 600 .env
```

Le service doit écouter uniquement sur le réseau local ou localhost derrière un reverse proxy.
Le port 8100 ne doit pas être ouvert directement sur Internet.

## Avant une ouverture publique

Configurer HTTPS, sauvegardes chiffrées et testées, mises à jour de sécurité,
surveillance, limitation de débit et procédure de restauration. Faire vérifier la
sécurité et les obligations de protection des données, en particulier pour les mineurs.

## Migrations et service systemd

Après avoir installé les dépendances Python dans l'environnement virtuel du backend,
depuis `/opt/agora/backend` :

```bash
alembic -c /opt/agora/alembic.ini upgrade head
```

Le modèle de service fourni dans `deploy/agora-api.service` écoute uniquement sur
`127.0.0.1:8100`. Adapter le chemin du fichier d'environnement si nécessaire,
puis installer le service :

```bash
sudo install -D -m 0644 /opt/agora/deploy/agora-api.service /etc/systemd/system/agora-api.service
sudo systemctl daemon-reload
sudo systemctl enable --now agora-api
sudo systemctl status agora-api
```

Le fichier d'environnement doit être créé séparément dans `/etc/agora/agora.env`,
avec des permissions restrictives (`root:agora`, mode `0640`). Ne pas copier
un fichier contenant des secrets dans le dépôt Git.


## Modules sociaux et sécurité
Suivre également `docs/fonctionnalites-social-securite.md` pour configurer SMTP, les clés Fernet/installation, le stockage privé des fichiers et les serveurs ICE/TURN. Ne pas publier l'API vocale sans configurer TURN. Appliquer les migrations Alembic avant de lancer le service :
```bash
cd /opt/agora
source backend/.venv/bin/activate
alembic -c alembic.ini upgrade head
```

# Sauvegardes AGORA

Ce dépôt fournit `scripts/backup_agora.sh`. Le script réalise un dump PostgreSQL cohérent, archive facultativement les téléversements, chiffre l'archive avec age, écrit une somme SHA-256, applique une rétention et peut copier les fichiers chiffrés vers un stockage distant rclone.

## Pré-requis
- PostgreSQL client (`pg_dump`) compatible avec le serveur.
- `age` installé.
- Un destinataire age public. La clé privée de déchiffrement doit être conservée hors du Raspberry Pi, dans un emplacement sûr.
- Pour une copie distante : `rclone` configuré vers un stockage indépendant du Pi.

## Configuration
Créer un fichier d'environnement lisible uniquement par root, par exemple `/etc/agora/backup.env`, contenant :
```sh
AGORA_DATABASE_URL='postgresql://UTILISATEUR:MOT_DE_PASSE@127.0.0.1:5432/NOM_BASE'
AGE_RECIPIENT='age1...'
AGORA_UPLOAD_DIR='/chemin/absolu/vers/le/dossier-des-fichiers'
AGORA_BACKUP_DIR='/var/backups/agora'
AGORA_BACKUP_KEEP='14'
AGORA_RCLONE_REMOTE='remote:agora-backups'
```
Ne jamais committer ce fichier ni partager son contenu. Si les fichiers téléversés ne sont pas dans un dossier unique, ne renseigner AGORA_UPLOAD_DIR qu'après avoir identifié leur répertoire réel. Sans cette variable, le script sauvegarde uniquement PostgreSQL.

Protéger le fichier :
```sh
sudo chown root:root /etc/agora/backup.env
sudo chmod 600 /etc/agora/backup.env
```

## Installation sur le Raspberry Pi
Après avoir vérifié les chemins réels et installé les dépendances :
```sh
sudo install -d -m 700 /var/backups/agora
sudo install -m 750 scripts/backup_agora.sh /usr/local/sbin/backup_agora
sudo bash -c 'set -a; source /etc/agora/backup.env; set +a; /usr/local/sbin/backup_agora'
```
Installer les unités systemd fournies :
```sh
sudo install -m 644 deploy/agora-backup.service /etc/systemd/system/agora-backup.service
sudo install -m 644 deploy/agora-backup.timer /etc/systemd/system/agora-backup.timer
sudo systemctl daemon-reload

# Premier essai manuel : vérifier le résultat avant d'activer le timer.
sudo systemctl start agora-backup.service
sudo systemctl status agora-backup.service --no-pager
sudo ls -lh /var/backups/agora/

# Activer la sauvegarde quotidienne à 03:30 (décalage aléatoire jusqu'à 15 min).
sudo systemctl enable --now agora-backup.timer
systemctl list-timers agora-backup.timer
```
Ne pas activer le timer avant d'avoir vérifié un premier fichier chiffré, sa somme SHA-256, sa copie distante éventuelle et surtout une restauration de test.

## Restauration (procédure contrôlée)
1. Copier l'archive chiffrée depuis le stockage indépendant.
2. Vérifier `sha256sum -c` avant déchiffrement.
3. Déchiffrer avec la clé privée age conservée hors du Pi.
4. Restaurer dans une base isolée avec `pg_restore`; restaurer les fichiers dans un dossier temporaire.
5. Vérifier l'application et les liens entre pièces jointes avant toute bascule.

Le script ne déclenche pas automatiquement de restauration, ne supprime pas les sauvegardes distantes et ne doit pas être considéré comme validé tant qu'une restauration complète n'a pas été testée. Les sauvegardes locales seules ne protègent pas contre la panne ou la perte du Raspberry Pi.

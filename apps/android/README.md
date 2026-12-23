# AGORA Android

AGORA est une application Android Capacitor avec une interface Web embarquée dans l'APK. Les comptes, messages, serveurs et autres données restent synchronisés avec l'API AGORA distante.

## Capacités natives incluses

- Interface React embarquée : l'application démarre sur ses ressources locales et conserve son écran de base sans réseau.
- Caméra, système de fichiers, partage natif, état du réseau, vibrations, barre d'état et écran de démarrage.
- Mises à jour OTA de la couche Web via `@capgo/capacitor-updater`, avec contrôle de version, checksum SHA-256 et retour au bundle précédent en cas d'échec.
- Les mises à jour OTA ne remplacent que HTML/CSS/JavaScript et ressources Web. Toute modification Kotlin, permission ou plugin natif nécessite une nouvelle APK.

## Première compilation

Pré-requis : Node.js 22+, JDK 17 et Android SDK.

```bash
cd web
npm install
npm run build
cd ../apps/android
npm install
npx cap add android
npm run sync
```

Ouvre ensuite `apps/android/android` dans Android Studio et compile une APK de test. Le workflow GitHub Actions `Native apps` produit également un APK de release signé lorsque les secrets de signature Android sont configurés.

## Publication d'une mise à jour Web à distance

Une fois qu'une APK contenant Capacitor Updater est installée :

1. Construire le client Web.
2. Créer une archive OTA dont `index.html` se trouve à la racine.
3. Publier cette archive sur l'API AGORA avec un compte fondateur.
4. L'application vérifie les mises à jour et télécharge la nouvelle interface en arrière-plan.

Depuis `apps/android` :

```bash
npm install
npm run build:ota -- 1.0.1
```

Récupère le jeton de session d'un compte fondateur après connexion, puis publie le paquet :

```bash
export AGORA_TOKEN="JETON_DE_SESSION_DU_FONDATEUR"
curl --fail-with-body -X POST "https://agora-pi.tail122df4.ts.net/api/v1/mobile-updates/publish" \
  -H "Authorization: Bearer $AGORA_TOKEN" \
  -F "version=1.0.1" \
  -F "bundle=@ota/agora-android-1.0.1.zip"
```

La version doit être supérieure à la dernière version publiée. La publication est réservée aux fondateurs. Le serveur stocke l'archive et son empreinte SHA-256 sous `AGORA_MOBILE_UPDATE_DIR` (par défaut `/var/lib/agora/mobile-updates`).

## Exploitation et sécurité

- Prévoir un espace disque et une sauvegarde pour les archives publiées.
- Ne jamais publier de secrets, de clés privées ou de fichiers de configuration dans un bundle Web.
- Tester les mises à jour sur un appareil de test avant diffusion aux utilisateurs.
- Une mise à jour OTA modifie le code exécuté dans l'application : seuls les fondateurs autorisés peuvent publier.
- Les notifications push nécessitent encore un projet Firebase/FCM et sa configuration native ; elles ne sont pas déclarées opérationnelles sans ces identifiants.

### Reverse proxy

Si Nginx est placé devant l'API, autorise les archives OTA jusqu'à 110 Mo dans le bloc `server` HTTPS avec `client_max_body_size 110m;`. Le répertoire `/var/lib/agora/mobile-updates` doit être accessible en écriture au compte système qui exécute `agora-api` (le service fourni dans ce dépôt utilise `agora:agora`). Vérifie aussi que `AGORA_PUBLIC_WEB_URL` contient l'URL HTTPS publique utilisée par les téléphones : l'API s'en sert pour annoncer l'URL de téléchargement.

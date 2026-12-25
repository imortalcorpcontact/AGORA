# AGORA Android

AGORA est une application Android Capacitor. L'interface Web est embarquée dans l'APK pour fournir une base locale ; les comptes, messages, serveurs et autres données restent synchronisés avec l'API AGORA distante.

## Capacités natives incluses

- Interface React embarquée, disponible comme base locale.
- Caméra, système de fichiers, partage natif, état du réseau, vibrations, barre d'état et écran de démarrage.
- Mises à jour OTA de la couche Web via `@capgo/capacitor-updater`, avec contrôle de version, checksum SHA-256 et retour au bundle précédent en cas d'échec.
- Les mises à jour OTA remplacent HTML/CSS/JavaScript et les ressources Web. Toute modification Kotlin, permission ou plugin natif nécessite une nouvelle APK.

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

## Déploiement recommandé : site et APK synchronisés

Pour publier la même interface sur le site et dans les APK déjà installées, utilise depuis la racine du dépôt :

```bash
bash scripts/deploy_web.sh
```

Ce script :
1. construit `web/dist` ;
2. déploie cette version sur `/var/www/agora` ;
3. crée une archive OTA à partir du même `web/dist` ;
4. incrémente automatiquement la version, calcule son SHA-256 et publie `latest.json` dans le dossier `AGORA_MOBILE_UPDATE_DIR` utilisé par l'API.

Le script lit `AGORA_PUBLIC_WEB_URL` et `AGORA_MOBILE_UPDATE_DIR` depuis la configuration du backend (`backend/.env`). `AGORA_PUBLIC_WEB_URL` doit être l'URL HTTPS publique utilisée par les téléphones. Le compte qui exécute le script doit avoir `sudo` et les outils `rsync` et `npm` installés.

Une APK qui contient déjà Capacitor Updater récupère l'interface publiée au prochain passage en arrière-plan. Les changements HTML/CSS/JavaScript ne nécessitent donc pas de reconstruire l'APK à chaque fois. Une nouvelle APK reste nécessaire pour changer le code natif, les permissions ou les plugins natifs.

## Publication manuelle (alternative)

Depuis `apps/android`, construis une archive OTA :

```bash
npm install
npm run build:ota -- 1.0.1
```

Puis publie-la avec un jeton de session d'un compte fondateur :

```bash
export AGORA_TOKEN="JETON_DE_SESSION_DU_FONDATEUR"
curl --fail-with-body -X POST "https://agora-pi.tail122df4.ts.net/api/v1/mobile-updates/publish" \
  -H "Authorization: Bearer $AGORA_TOKEN" \
  -F "version=1.0.1" \
  -F "bundle=@ota/agora-android-1.0.1.zip"
```

La version doit être supérieure à la dernière version publiée. La publication via l'API est réservée aux fondateurs. Le serveur stocke l'archive et son empreinte SHA-256 sous `AGORA_MOBILE_UPDATE_DIR` (par défaut `/var/lib/agora/mobile-updates`).

## Exploitation et sécurité

- Ne jamais publier de secrets, de clés privées ou de fichiers de configuration dans un bundle Web.
- Tester les mises à jour sur un appareil de test avant diffusion aux utilisateurs.
- Une mise à jour OTA modifie le code exécuté dans l'application ; contrôler les droits qui permettent de publier un bundle.
- Les notifications push nécessitent encore un projet Firebase/FCM et sa configuration native ; elles ne sont pas déclarées opérationnelles sans ces identifiants.

### Reverse proxy

Si Nginx est placé devant l'API, autorise les archives OTA jusqu'à 110 Mo dans le bloc `server` HTTPS avec `client_max_body_size 110m;`. Le compte système qui exécute `agora-api` doit avoir le droit de lire le dossier `AGORA_MOBILE_UPDATE_DIR`. Vérifie que `AGORA_PUBLIC_WEB_URL` contient l'URL HTTPS publique : l'API l'utilise pour construire l'URL de téléchargement.

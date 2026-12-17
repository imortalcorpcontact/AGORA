# AGORA Android

Le client Android utilise Capacitor 6 et partage le client Web, les comptes et l'API AGORA.

## Pré-requis
- Node.js 22+
- Android Studio récent
- Android SDK et JDK compatibles avec Capacitor 6

## Créer le projet Android natif
Depuis ce dossier :
```bash
npm install
npm run build:web
npx cap add android
npm run sync
npm run open
```
Après la première création du dossier natif, `npm run sync` synchronise le Web et ajoute les permissions micro/réseau/notifications au manifeste Android.

Avant de compiler, configure `VITE_API_URL` dans `web/.env.production` vers l'API AGORA en HTTPS. Les permissions micro et notifications doivent être vérifiées dans Android Studio. Les appels vocaux nécessitent une configuration STUN/TURN adaptée aux réseaux mobiles.

Pour produire un APK de test, utilise Build > Build APK(s) dans Android Studio. Pour publier, génère un AAB signé. Aucun APK précompilé n'est inclus dans Git.

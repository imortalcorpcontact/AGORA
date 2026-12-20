# AGORA Desktop (Windows)

Le client Windows utilise Tauri 2 et embarque le client Web commun.

## Pré-requis
- Windows 10/11 64 bits
- Node.js 22+
- Rust stable et cible MSVC
- Microsoft C++ Build Tools
- WebView2 Runtime

## Développement
Depuis ce dossier :
```powershell
npm install
npm run dev
```

## Générer l'application et l'installateur
Configure d'abord `VITE_API_URL` dans `web/.env.production` avec l'URL HTTPS publique de l'API AGORA, puis :
```powershell
npm run build
```
Tauri produit les paquets Windows NSIS et MSI dans `src-tauri/target/release/bundle`.

Les certificats de signature Windows et la publication des mises à jour doivent être configurés avant distribution publique. Aucun exécutable précompilé n'est inclus dans Git.

# Campagne de sécurisation AGORA

Ce document décrit les mesures vérifiables et les travaux restants. Il ne constitue ni une certification ni un audit d'intrusion.

## Périmètre
1. Backend, API et base PostgreSQL.
2. Comptes, authentification, récupération, 2FA et sessions.
3. Site web et navigateur.
4. Application Android.
5. Application Windows/Tauri.
6. Raspberry Pi, Nginx, système, réseau et sauvegardes.

## Mesure ajoutée dans cette branche
L'API ajoute des en-têtes HTTP défensifs :
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy` (microphone limité à l'origine, caméra et géolocalisation désactivées)
- `Cross-Origin-Opener-Policy: same-origin`
- `Cache-Control: no-store` pour les routes API afin d'éviter la mise en cache des données privées
- HSTS en production uniquement lorsque la requête est HTTPS.

Ces en-têtes réduisent certains risques côté navigateur, mais ne remplacent pas une CSP testée, les contrôles d'autorisation serveur, la protection CSRF ou un pare-feu applicatif.

## Constats à traiter

### Backend et comptes
- L'authentification actuelle refuse les types de compte autres que `student`. Les profils professeurs, CPE, direction et parents nécessitent un modèle de rôles et de vérification dédié avant activation.
- Le hachage actuel des mots de passe est PBKDF2-SHA256. Une migration progressive vers Argon2id doit vérifier les anciens hashes puis les remplacer après une connexion réussie. Ne pas réinitialiser les mots de passe en masse.
- La 2FA TOTP existe mais son activation n'est pas encore imposée aux comptes privilégiés.
- Les routes sensibles doivent être auditées pour vérifier systématiquement le rôle, le périmètre et l'appartenance à l'espace côté serveur.
- Ajouter des limites de débit distribuées pour login, inscription, envoi d'e-mail, reset, 2FA, téléversements et recherche. Une limite uniquement en mémoire ne suffit pas avec plusieurs workers.
- Ajouter une protection contre les tentatives de réutilisation des jetons, la révocation de toutes les sessions après changement de mot de passe et des notifications de sécurité.
- Ajouter un journal d'audit non modifiable par les rôles ordinaires, avec accès restreint et durée de conservation définie.

### Site web
- Le client actuel stocke le jeton bearer dans `localStorage`. Évaluer une migration vers des cookies `HttpOnly; Secure; SameSite` avec protection CSRF, ou documenter une solution native sécurisée pour chaque client. Ne pas simplement déplacer le jeton dans un autre stockage web.
- Ajouter une CSP adaptée aux domaines réels d'API, WebSocket, images et médias, puis tester toutes les pages avant de l'activer en mode bloquant.
- Vérifier les dépendances, les fichiers téléversés, les URLs, les redirections et les messages d'erreur.

### Android
- Le projet utilise Capacitor et partage le frontend Web. Le stockage de session ne doit pas reposer sur localStorage dans le WebView.
- Intégrer un plugin de stockage natif sécurisé basé sur Android Keystore, puis vérifier les sauvegardes Android, les captures d'écran et les journaux.
- Vérifier les paramètres réseau, l'absence de trafic HTTP en production, les permissions Android et la signature de l'AAB.
- Ne pas épingler des certificats sans stratégie de rotation et de secours.

### Windows
- Le client utilise Tauri 2. Vérifier les permissions/capabilities Tauri, le CSP, les commandes IPC et les URLs autorisées.
- Utiliser le coffre du système pour les secrets de session; ne pas stocker les jetons dans les fichiers de configuration ou localStorage.
- Signer les installateurs et binaires; mettre en place des mises à jour signées avant distribution publique.

### Raspberry Pi et infrastructure
- Vérifier les ports exposés, le pare-feu, SSH, les mises à jour Debian, les permissions des services et la séparation des comptes système.
- Nginx doit imposer HTTPS, limiter les tailles et fréquences de requêtes et ne faire confiance qu'aux proxies explicitement configurés.
- PostgreSQL doit écouter uniquement sur l'interface nécessaire et utiliser un compte applicatif aux privilèges minimaux.
- Les sauvegardes doivent être chiffrées, copiées hors du Pi et faire l'objet de tests de restauration réguliers. Ne pas inclure les justificatifs d'identité dans les sauvegardes ordinaires.
- Configurer les secrets dans des fichiers root-only ou un gestionnaire de secrets, jamais dans Git ni dans le frontend.

## Ordre de validation avant déploiement
1. Exécuter lint, tests backend, build web et validations Android/Windows.
2. Vérifier les headers de réponse et les routes de santé.
3. Auditer les permissions par rôle et par espace avec des tests négatifs.
4. Tester login, reset, 2FA, révocation, expiration et multi-appareils.
5. Tester upload avec fichiers malformés, MIME falsifié, tailles excessives et noms hostiles.
6. Tester le client Android et Windows sur des appareils réels.
7. Vérifier configuration Nginx, firewall, PostgreSQL, services systemd et sauvegarde/restauration.
8. Déployer d'abord sur une branche/environnement de test, puis production après validation.

## Règles de protection des justificatifs
- Ne jamais utiliser de vraies pièces justificatives ou données de mineurs dans les tests.
- Restreindre l'accès aux vérificateurs habilités et journaliser les accès.
- Supprimer les images après décision, y compris les copies temporaires, et vérifier les politiques de sauvegarde.
- Ne conserver qu'un résultat de vérification et les données strictement nécessaires.
- Une empreinte HMAC fondée sur nom, prénom et année scolaire ne prouve pas l'unicité d'une carte et peut créer des collisions d'homonymes. Elle doit déclencher une revue humaine, pas un refus automatique.

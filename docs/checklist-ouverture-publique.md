# Liste de contrôle avant ouverture d'AGORA

Ce document distingue les vérifications automatisables des validations qui nécessitent un opérateur adulte, des appareils physiques ou un examen juridique. Une case non validée reste un bloqueur : un build vert ne vaut pas autorisation d'ouverture.

## A. Dépôt et chaîne de livraison

- [ ] CI backend, migrations, tests, lint et build web verts sur le commit candidat.
- [ ] Analyse CodeQL terminée sans alerte bloquante non traitée.
- [ ] Alertes de dépendances examinées ; mises à jour de sécurité appliquées ou risque accepté et documenté.
- [ ] Aucun secret, jeton, mot de passe, clé de signature ou fichier de carte scolaire dans Git ou les artefacts.
- [ ] APK signé, signature vérifiée, empreinte SHA-256 publiée.
- [ ] Installateurs Windows signés par un certificat de signature de code avant distribution large ; sinon avertissement SmartScreen clairement documenté et diffusion limitée.
- [ ] Les artefacts sont associés au SHA exact du commit et conservés dans un espace contrôlé.
- [ ] Procédure de révocation/rotation du certificat Android et de sauvegarde hors ligne du keystore documentée.

## B. Essais physiques obligatoires

Utiliser des comptes fictifs, des données synthétiques et un environnement de préproduction. Ne pas demander à des élèves de fournir de vraies cartes ou données pour les essais.

### Android
- [ ] Installation propre sur un téléphone Android récent.
- [ ] Mise à jour depuis une version précédente sans perte de session ou de données locales.
- [ ] Démarrage, connexion, déconnexion, réinitialisation du mot de passe et vérification e-mail.
- [ ] Affichage mobile, clavier, rotation, retour système, liens externes et permissions.
- [ ] Messages, pièces jointes, notifications, appels/voix et reconnexion après coupure réseau.
- [ ] Comportement sans réseau et retour en ligne.
- [ ] Vérifier qu'aucun contenu de production sensible n'est mis en cache sur l'appareil.

### Windows
- [ ] Installation NSIS et MSI sur Windows propre et sur une installation existante.
- [ ] Désinstallation propre, mise à jour et lancement après redémarrage.
- [ ] Connexion, messages, pièces jointes, notifications et appels/voix.
- [ ] Vérifier pare-feu, liens externes, zoom, redimensionnement et comportement multi-écran.
- [ ] Vérifier la signature Authenticode de chaque installateur avant distribution.

### Web et appareils
- [ ] Chrome/Firefox/Edge et Safari iOS si pris en charge.
- [ ] Téléphone petit écran, tablette et ordinateur.
- [ ] Navigation clavier, contraste, lecteurs d'écran et messages d'erreur compréhensibles.

## C. Sécurité technique

- [ ] HTTPS strict, renouvellement automatique des certificats et redirection HTTP vers HTTPS.
- [ ] Secrets uniques et suffisamment robustes pour la base, le bootstrap, le chiffrement 2FA et les empreintes IP.
- [ ] SMTP transactionnel configuré, authentifié et testé (vérification e-mail, récupération de compte).
- [ ] Sauvegarde PostgreSQL chiffrée, sauvegarde des fichiers privés, test de restauration et copie hors Pi.
- [ ] Migrations testées sur une copie de la base ; aucun reset ni suppression de données en production.
- [ ] Pare-feu : seuls les ports nécessaires sont exposés ; PostgreSQL et Mailpit ne sont pas publics.
- [ ] Accès SSH par clés, mises à jour système, journaux protégés et surveillance disque/mémoire.
- [ ] Limites de débit et protections anti-abus vérifiées sur inscription, connexion, récupération, messages, uploads et appels.
- [ ] Contrôle des types réels de fichiers, limites de taille, stockage hors racine web et suppression des fichiers orphelins.
- [ ] Test d'autorisation horizontal : un compte ne peut pas lire les messages, pièces jointes, cartes scolaires, signalements ou sessions d'un autre compte.
- [ ] Test de séparation des rôles : modérateur, administrateur, fondateur, enseignant, parent et élève.
- [ ] WebSocket : authentification, autorisation par salon, révocation de session et fermeture correcte au redémarrage.
- [ ] TURN configuré et testé si la voix doit fonctionner au-delà des réseaux faciles ; STUN seul n'est pas une garantie de connectivité.
- [ ] Plan de réponse à incident, restauration et retour arrière testé.

## D. Mineurs, modération et gouvernance — bloqueurs absolus

- [ ] Responsable adulte ou structure juridiquement capable désigné par écrit et affiché dans les mentions légales.
- [ ] Référent protection des mineurs et remplaçant identifiés ; planning de surveillance réaliste, sans fausse promesse 24/7.
- [ ] Modérateurs formés, charte signée, droits minimaux, révocation d'accès testée.
- [ ] Procédure d'escalade P0/P1 répétée avec l'équipe ; notifications effectivement surveillées.
- [ ] Politique de confidentialité, CGU, règlement communautaire et mentions légales relus par le responsable adulte.
- [ ] Information compréhensible pour les adolescents, présentation des droits et canal de contact simple.
- [ ] Parcours adapté aux moins de 15 ans examiné : lorsque le traitement repose sur le consentement pour un service de la société de l'information offert directement à l'enfant, la règle française prévoit un consentement conjoint de l'enfant et du titulaire de l'autorité parentale avant 15 ans.
- [ ] Bases légales, rôles responsable de traitement/sous-traitants, contrats et registre des traitements validés.
- [ ] AIPD réalisée si le traitement est susceptible d'engendrer un risque élevé ; l'analyse doit notamment examiner le traitement de données de mineurs.
- [ ] Durées de conservation décidées pour comptes, messages, journaux, signalements, preuves et justificatifs.
- [ ] Justificatifs scolaires supprimés après décision, sauf nécessité légale précisément établie ; accès limité et journalisé.
- [ ] Procédure d'exercice des droits, suppression de compte, violation de données et demandes des représentants légaux opérationnelle.
- [ ] Aucun ciblage publicitaire, revente ou réutilisation commerciale des données des élèves.
- [ ] Conditions d'assurance, hébergement, responsabilité et capacité financière/opérationnelle validées par l'adulte responsable.

## E. Déploiement progressif

1. Préproduction privée avec comptes fictifs.
2. Essais physiques par l'équipe adulte et les développeurs.
3. Bêta fermée uniquement après validation des sections A à D.
4. Ouverture progressive avec plafond de comptes et surveillance active.
5. Revue à 7 jours, puis à 30 jours : incidents, signalements, disponibilité, sauvegardes, demandes de droits et charge de modération.

## Décision de mise en service

- Responsable adulte :
- Structure exploitante :
- Référent protection des mineurs :
- Date de revue :
- Commit validé :
- SHA-256 APK :
- SHA-256 installateur Windows :
- Résultat des tests physiques :
- Décision : BLOQUÉ / BÊTA FERMÉE / OUVERTURE PROGRESSIVE

Tant que les responsables adultes et les validations de la section D ne sont pas renseignés, la décision doit rester **BLOQUÉ**.

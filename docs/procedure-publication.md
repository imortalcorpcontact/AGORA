# AGORA — Procédure de publication et retour arrière

> Procédure opérateur. À exécuter uniquement par une personne autorisée sur un commit validé. Ne jamais publier un build non testé simplement parce qu'un workflow a produit un artefact.

## 1. Préconditions

- Décision GO écrite du responsable adulte.
- Commit identifié et branche candidate gelée pendant la validation.
- CI, CodeQL, migrations SQL et tests backend verts sur le commit exact.
- Build web et workflow natif verts sur le même commit.
- Dépendances et alertes de sécurité examinées.
- Sauvegarde récente de PostgreSQL et des fichiers privés, chiffrée et hors machine.
- Test de restauration récent documenté.
- Plan de retour arrière et personne d'astreinte identifiés.
- Aucune migration destructive non revue.

## 2. Validation des artefacts

Pour chaque artefact :
1. vérifier le nom, la version, le commit source et le workflow ;
2. télécharger depuis GitHub Actions / Releases authentifiés ;
3. calculer SHA-256 localement ;
4. vérifier la signature Android avec la commande apksigner verify --verbose --print-certs ;
5. comparer le certificat de signature à l'empreinte attendue enregistrée hors dépôt ;
6. vérifier que le fichier n'est pas un APK debug ;
7. vérifier la signature Windows Authenticode avant distribution large ; à défaut, ne pas annoncer un installateur Windows comme signé ;
8. conserver l'empreinte, la taille, la date et le commit dans le registre de publication.

Ne jamais placer le keystore Android, son mot de passe, les clés privées ou les certificats privés dans Git, les issues, les artefacts ou les logs.

## 3. Publication web

- Confirmer le commit et les variables d'environnement.
- Vérifier le domaine HTTPS, les en-têtes de sécurité et les origines CORS.
- Vérifier que les fichiers privés et la base ne sont pas sous la racine publique.
- Construire le frontend depuis le commit validé.
- Déployer atomiquement les fichiers statiques ; conserver la version précédente pour retour arrière.
- Exécuter les tests de santé API, connexion, inscription contrôlée, messages et upload avec des comptes de test.
- Surveiller erreurs, latence, disque et signalements.

## 4. Migrations base de données

- Lire et relire le diff de migration.
- Exécuter la migration sur une copie de production et vérifier le temps/verrouillage.
- Faire une sauvegarde cohérente immédiatement avant la migration.
- Prévoir explicitement si la migration est réversible. Ne jamais supposer qu'un downgrade restaure les données supprimées.
- Effectuer la migration depuis un compte opérateur dédié, pas depuis l'application.
- Vérifier la version Alembic, les contraintes et les données attendues.
- Si l'intégrité est douteuse, arrêter le déploiement et restaurer selon la procédure approuvée.

## 5. Android et Windows

- Distribuer l'APK uniquement depuis un canal officiel et conserver le SHA-256.
- Garder le même certificat Android pour les mises à jour ; une clé perdue peut empêcher les mises à jour signées des installations existantes.
- Préserver une sauvegarde hors ligne du keystore et de ses secrets, avec accès contrôlé par le responsable.
- Tester l'installation et la mise à jour sur appareils physiques avant publication.
- Ne pas distribuer un installateur Windows non signé à grande échelle sans évaluation et information du risque SmartScreen.
- Publier notes de version, version minimale, empreintes et procédure de support.

## 6. Retour arrière

Déclencher le retour arrière si un bug critique, une fuite, un défaut de permissions, une perte de données ou une dégradation grave est détecté.

1. Suspendre les inscriptions et/ou désactiver la fonction affectée.
2. Informer le responsable incident et conserver les preuves utiles.
3. Revenir au frontend précédent si compatible avec l'API.
4. Pour l'API, redéployer le commit précédent uniquement si le schéma de base reste compatible.
5. Ne pas exécuter automatiquement un downgrade Alembic.
6. Si la base est corrompue, restaurer une sauvegarde cohérente dans un environnement contrôlé selon décision du responsable.
7. Révoquer les secrets compromis et fermer les sessions concernées.
8. Vérifier la santé du service et informer les utilisateurs.

## 7. Registre de publication

- Version :
- Commit :
- Workflow CI :
- Workflow natif :
- SHA-256 web archive :
- SHA-256 APK :
- Certificat APK / empreinte :
- SHA-256 Windows :
- Signature Authenticode :
- Sauvegarde pré-publication :
- Migration :
- Résultats des tests physiques :
- Responsable de publication :
- Décision et date :

# AGORA — Plan de réponse aux incidents techniques et de continuité

> **Procédure interne.** À compléter avec les coordonnées réelles, les chemins de sauvegarde, les prestataires et les responsables. Ne pas publier les secrets ni les détails qui faciliteraient une attaque.

## 1. Objectifs

Réduire le risque pour les utilisateurs, protéger les données personnelles, restaurer le service de manière contrôlée et conserver les éléments nécessaires à l'analyse. La sécurité des mineurs et la confidentialité priment sur la disponibilité.

## 2. Responsables et contacts

- Responsable incident : [nom / contact].
- Référent sécurité : [nom / contact].
- Responsable de traitement : [nom / contact].
- Hébergeur / registrar / fournisseur e-mail : [contacts contractuels].
- Remplaçant : [nom / contact].

Au moins deux personnes adultes doivent pouvoir prendre le relais pour les décisions critiques. Les coordonnées doivent être testées et tenues hors de l'infrastructure hébergée.

## 3. Classification

| Niveau | Situation | Réponse |
|---|---|---|
| S0 critique | exposition de données scolaires ou privées, compromission admin/root, accès non autorisé massif, intégrité de la base compromise | isoler immédiatement le système concerné, alerter responsable adulte et responsable de traitement |
| S1 élevé | fuite de comptes, indisponibilité majeure, compromission d'un service, sauvegarde inaccessible | limiter l'impact, révoquer secrets et sessions, restaurer si nécessaire |
| S2 modéré | bug limité, erreurs partielles, saturation non critique | corriger selon priorité et surveiller |
| S3 faible | incident cosmétique ou demande ordinaire | file de maintenance |

## 4. Première réponse

1. Déclarer l'incident et noter l'heure de détection.
2. Désigner un responsable unique et ouvrir un journal d'incident.
3. Évaluer le périmètre : API, base, fichiers, stockage privé, DNS, certificats, e-mail, clients mobiles et Windows.
4. Contenir : retirer l'accès public à la fonction compromise, isoler le serveur si nécessaire, révoquer les jetons/secrets touchés, suspendre les comptes compromis.
5. Préserver les journaux et preuves utiles sans multiplier les copies de données.
6. Ne pas effacer ou réinstaller le serveur avant d'avoir évalué les éléments nécessaires à l'enquête.
7. Informer les personnes et autorités lorsque les obligations légales le requièrent.
8. Documenter chaque décision et chaque action.

## 5. Sauvegardes et restauration

- Sauvegarder la base PostgreSQL et les fichiers privés nécessaires, selon une fréquence définie.
- Chiffrer les sauvegardes et stocker au moins une copie hors du Raspberry Pi.
- Séparer les identifiants de sauvegarde des identifiants de production.
- Définir une durée de rétention et une procédure de purge des sauvegardes expirées.
- Tester régulièrement une restauration complète dans un environnement isolé.
- Vérifier l'intégrité de la base, des fichiers, des migrations et des permissions après restauration.
- Définir les objectifs RPO (perte de données maximale acceptable) et RTO (durée maximale d'interruption) : [valeurs validées par l'exploitant].

Une sauvegarde qui n'a jamais été restaurée avec succès n'est pas une garantie de reprise.

## 6. Retour au service

Le service ne revient en ligne qu'après :
- correction ou neutralisation de la cause ;
- rotation des secrets et réinitialisation des sessions si nécessaire ;
- contrôle des permissions et des journaux ;
- vérification des sauvegardes ;
- test de santé de l'API, de la base et des fichiers ;
- décision documentée du responsable incident.

En cas de doute sur l'intégrité des données, maintenir le service limité plutôt que de réouvrir trop tôt.

## 7. Communication

Préparer un message simple indiquant :
- les fonctions touchées et la période concernée ;
- les actions immédiates prises ;
- les précautions recommandées aux utilisateurs ;
- le canal officiel d'information ;
- la date de prochaine mise à jour.

Ne pas publier d'informations personnelles, de détails exploitables par un attaquant ou de spéculations. Ne pas minimiser un incident avant d'avoir établi les faits.

## 8. Revue post-incident

Dans les jours suivant la résolution :
- établir la cause racine ;
- évaluer l'impact sur les personnes ;
- vérifier les obligations RGPD et les notifications nécessaires ;
- définir des actions correctives avec responsable et échéance ;
- mettre à jour le registre, les procédures et les tests ;
- faire un exercice de vérification.

## 9. Fiche d'incident à dupliquer

- Identifiant :
- Date/heure de détection :
- Déclarant :
- Niveau :
- Systèmes concernés :
- Données/personnes potentiellement concernées :
- Mesures de confinement :
- Secrets révoqués :
- Sauvegarde/restauration :
- Évaluation du risque :
- Décision de notification :
- Communication :
- Cause racine :
- Actions et responsables :
- Date de clôture :

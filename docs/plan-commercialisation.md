# AGORA — Dossier de préparation à la commercialisation

> Document de travail interne. Il décrit l'état du produit et les décisions à prendre ; il ne constitue ni une offre contractuelle, ni un avis juridique, fiscal ou comptable.

## 1. Objectif commercial

Préparer AGORA à être proposée à des communautés scolaires et étudiantes sans compromettre la sécurité, la confidentialité ou l'accès aux fonctions essentielles.

La commercialisation ne doit commencer qu'après une bêta privée réussie, une revue juridique et de sécurité, et la validation d'une structure habilitée à contracter et à encaisser les paiements.

## 2. Produit existant et limites constatées

### Fonctions déjà présentes dans le dépôt

- Comptes, profils, amis, messages privés et pièces jointes.
- Communautés/serveurs, salons, invitations et permissions.
- Vérification des comptes et rattachement à un établissement.
- Outils de signalement, modération, support et administration.
- Notifications et salons vocaux WebRTC pour petits groupes.
- Formule individuelle AGORA Plus avec personnalisation avancée et durée technique de 30 jours après confirmation du paiement.
- Demande de rendez-vous pour paiement en espèces : demande en attente, confirmation, validation du paiement par un responsable et activation de l'abonnement.

### Ce qui n'est pas encore un produit commercial prêt

- Aucun tarif public validé.
- Aucun parcours de facturation/comptabilité complet n'est établi dans le produit.
- Le flux de rendez-vous en espèces n'est pas une caisse, un logiciel de facturation ou une preuve comptable suffisante à lui seul.
- Le dépôt ne fournit pas encore une offre institutionnelle complète (contrat établissement, gestion de licences par établissement, renouvellement, résiliation, facturation et support contractuel).
- Les applications natives doivent être produites, signées, installées et testées sur des appareils réels.
- La disponibilité, la sauvegarde, la reprise après incident, le dimensionnement et la sécurité doivent être validés en conditions réelles.

Ne pas présenter une fonction comme disponible commercialement si elle n'a pas été vérifiée sur l'environnement de production.

## 3. Offre de lancement à valider

### Accès communautaire

- Accès de base gratuit pendant la bêta.
- Les fonctions essentielles de sécurité, de signalement, de blocage et de recours restent gratuites.
- Aucun ciblage publicitaire fondé sur les conversations et aucune vente de données personnelles.

### AGORA Plus — formule individuelle existante

Fonctions actuellement annoncées dans l'API :
- Couleur de profil personnalisée.
- Bannière et avatar animés.
- Limites de fichiers étendues.
- Options de personnalisation avancées.

La durée technique actuelle est de 30 jours à compter de la confirmation du paiement. Le tarif, les conditions de renouvellement, les conditions de résiliation et les règles de remboursement restent à définir et à faire valider avant toute vente. Le renouvellement n'est pas automatique : une nouvelle demande et un nouveau paiement confirmé sont nécessaires.

### Offre établissement — à concevoir

Une licence destinée à un établissement pourrait couvrir :
- Un espace officiel d'établissement et ses classes/communautés.
- Des rôles de gestion clairement délimités.
- Un interlocuteur support et une procédure de départ/renouvellement.
- Un bilan d'utilisation agrégé, sans accès injustifié aux messages privés ou aux données individuelles.

Cette offre n'est pas considérée comme implémentée tant que les licences, les droits, la facturation, la gestion multi-établissements et les responsabilités contractuelles ne sont pas définis et testés.

## 4. Paiement en espèces sur rendez-vous

Le flux applicatif existant suit ce principe :

1. Le membre demande une formule et propose une disponibilité.
2. La demande reste pending_payment ; aucun droit payant n'est activé.
3. Un responsable examine et confirme le rendez-vous.
4. Le paiement est vérifié lors du rendez-vous.
5. Le responsable marque le rendez-vous terminé et confirme explicitement le paiement.
6. L'abonnement passe alors à active.

Règles impératives :
- Ne jamais activer une formule sur la seule création d'une demande ou la confirmation d'un rendez-vous.
- Ne pas demander ni stocker de données bancaires.
- Limiter l'accès aux informations de paiement aux personnes habilitées.
- Conserver une trace d'audit des changements de statut et de l'identité de l'opérateur.
- Remettre un justificatif conforme aux obligations applicables ; le statut paid de l'application ne remplace pas une facture ou un reçu légal.
- Définir les règles de remboursement, d'annulation et de contestation avant encaissement.
- Ne jamais organiser de rendez-vous isolé avec un mineur pour collecter de l'argent. Le cadre de paiement et la présence d'un représentant légal/adulte responsable doivent être définis avant toute expérimentation.

## 5. Conditions préalables à toute vente

### Gouvernance et cadre contractuel

- Identifier la personne morale ou la structure qui exploite AGORA et peut signer les contrats.
- En France, un mineur de moins de 16 ans ne peut pas être chef d'entreprise. Le projet peut continuer à être développé, mais les contrats, l'encaissement, la responsabilité de l'exploitation et les démarches commerciales doivent être portés par un adulte et une structure juridiquement habilitée. Faire confirmer le montage par un professionnel avant toute vente.
- Ne pas confondre l'âge auquel un mineur peut consentir à certains traitements de données en ligne avec la capacité juridique de créer ou diriger une entreprise.

- Faire valider les conditions générales, les contrats établissements, la propriété intellectuelle, les responsabilités, l'assurance et les modalités de paiement par un professionnel compétent.
- Définir qui est responsable du traitement des données et les rôles éventuels des établissements.
- Vérifier les obligations de facturation, de comptabilité, de fiscalité et de protection des consommateurs applicables.
- Définir un canal officiel de support et un délai de réponse réaliste.

### Protection des utilisateurs et des mineurs

- Finaliser les mentions légales, conditions d'utilisation, politique de confidentialité et règles communautaires.
- Déterminer les bases légales, durées de conservation, destinataires et procédures d'exercice des droits.
- Cartographier les traitements et déterminer, au cas par cas, si AGORA agit comme responsable de traitement, responsable conjoint ou sous-traitant pour chaque établissement.
- Préparer le registre des traitements, les contrats de sous-traitance (article 28 RGPD) et les annexes de sécurité/réversibilité adaptées.
- Évaluer la nécessité d'une AIPD avec une personne compétente ; la présence de mineurs est un facteur de risque important.
- Encadrer la vérification des élèves et du personnel ; supprimer les justificatifs après contrôle lorsque cela est approprié et documenté.
- Mettre en place des procédures de signalement, traitement prioritaire des risques, escalade, recours et conservation proportionnée des preuves.
- Ne pas donner aux personnels scolaires un accès général aux messages privés.
- Prévoir une supervision adulte et des règles adaptées à toute activité commerciale impliquant des mineurs.

### Sécurité et exploitation

- Audit indépendant des autorisations, des sessions, des fichiers, des WebSockets et des frontières entre établissements.
- Limitation de débit, protection contre les abus, analyse antivirus et politique de mise à jour des dépendances.
- TURN opérationnel et tests vocaux sur réseaux mobiles et établissements.
- Sauvegardes chiffrées, restauration testée, supervision, alertes et plan de réponse aux incidents.
- Procédure de déploiement avec migration vérifiée, retour arrière et fenêtre de maintenance.
- Test de charge et définition des limites de service.
- Séparation stricte entre données de démonstration et données réelles.

## 6. Parcours de bêta commerciale

### Étape A — Préparation interne
- Utiliser des comptes fictifs.
- Valider les migrations, les tests automatisés et les clients.
- Tester le parcours complet d'achat sans encaisser d'argent réel.
- Vérifier que les permissions et données restent isolées entre établissements.

### Étape B — Bêta privée encadrée
- Un petit groupe pilote, avec autorisation et supervision adaptées.
- Pas de vente ni de promesse de disponibilité contractuelle.
- Recueillir les incidents, retours et demandes de suppression.
- Mesurer la disponibilité, les délais de modération et les coûts d'exploitation.

### Étape C — Pilote établissement
- Accord écrit avec une structure habilitée.
- Périmètre, durée, interlocuteurs, responsabilités et support définis.
- Données et rôles de l'établissement testés avant invitation d'utilisateurs réels.

### Étape D — Commercialisation
- Ouvrir seulement après validation juridique, sécurité, support, capacité d'exploitation et documents commerciaux.
- Publier des tarifs et conditions complets, sans promesse non mesurée.
- Mettre en place facturation, justificatifs, suivi des paiements et procédure de résiliation.

## 7. Indicateurs à suivre

- Disponibilité du service et incidents par gravité.
- Temps de réponse aux signalements et demandes de support.
- Nombre de comptes vérifiés et taux de demandes rejetées, en données agrégées.
- Coût mensuel d'hébergement, stockage, e-mail et TURN.
- Utilisation des fonctions payantes et demandes de résiliation.
- Nombre de demandes de rendez-vous, rendez-vous honorés et paiements confirmés.
- Nombre de demandes d'accès/suppression et délai de traitement.

Ne pas collecter de métriques individuelles inutiles ni exposer de tableaux de bord permettant de surveiller les élèves.

## 8. Hypothèse tarifaire interne — non publiée

Pour construire un premier modèle, voici une hypothèse à tester, et non un tarif commercial déjà décidé :

- Accès communautaire : gratuit, sans limitation des fonctions essentielles de sécurité, de signalement ou de recours.
- AGORA Plus : 2,99 € pour 30 jours, sans renouvellement automatique. Cette hypothèse doit être confrontée aux coûts réels d'hébergement, stockage, e-mail, TURN, support, frais administratifs et taxes avant d'être retenue.
- Offre établissement : devis après pilote, selon le nombre de comptes actifs, le niveau de support, les exigences d'hébergement et les engagements de service. Ne pas facturer au nombre d'élèves tant que le périmètre et les coûts ne sont pas mesurés.

Aucun prix ne doit être affiché comme définitif ni encaissé avant validation par la structure exploitante. Le code actuel donne à AGORA Plus une durée technique de 30 jours, mais ne constitue pas un système complet de facturation ou de renouvellement.

## 9. Décisions encore nécessaires

| Sujet | État |
|---|---|
| Offre individuelle AGORA Plus | Implémentée techniquement ; période de 30 jours ; prix et conditions à valider |
| Paiement en espèces sur rendez-vous | Flux applicatif présent ; cadre légal/comptable et audit à finaliser |
| Offre établissement | À concevoir |
| Tarifs | Non décidés |
| Durée et renouvellement des abonnements | À décider |
| Remboursement et résiliation | À formaliser |
| Structure contractante et encaissement | À faire valider |
| Politique de confidentialité et conditions | À finaliser |
| Audit indépendant et bêta | À réaliser |

## 10. Critère de feu vert

AGORA ne passe en commercialisation que lorsque toutes les conditions suivantes sont remplies :
- une structure habilitée peut légalement exploiter le service, contracter et encaisser ;
- les documents contractuels et de confidentialité sont validés ;
- les parcours critiques sont testés de bout en bout ;
- les risques de sécurité majeurs sont corrigés et revus indépendamment ;
- les procédures de modération, de support, de sauvegarde et d'incident sont opérationnelles ;
- les tarifs, la facturation, les remboursements et les conditions de résiliation sont clairs ;
- la bêta privée n'a révélé aucun incident bloquant non résolu.


## 11. Références officielles à faire vérifier

- Service-Public Entreprendre — À partir de quel âge peut-on créer une entreprise : https://entreprendre.service-public.gouv.fr/vosdroits/F31627
- CNIL — Outils collaboratifs en ligne dans l'enseignement : https://www.cnil.fr/fr/enseignement-premier-second-degres-bonnes-pratiques-outils-collaboratifs
- CNIL — Identifier le rôle de responsable de traitement et de sous-traitant : https://www.cnil.fr/fr/rgpd-comment-bien-identifier-son-role

Ces références orientent la préparation mais ne remplacent pas une validation juridique du projet et de ses traitements réels.

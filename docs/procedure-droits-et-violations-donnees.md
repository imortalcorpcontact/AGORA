# AGORA — Procédures internes : droits RGPD et violations de données

> **Procédure opérationnelle à faire adopter par le responsable adulte.** Les contacts, personnes d'astreinte et délais internes doivent être renseignés et testés avant ouverture.

## A. Réception d'une demande de droit

Canal unique : [adresse e-mail dédiée] et/ou [formulaire sécurisé]. Ne pas demander d'envoyer une carte scolaire, un mot de passe ou une pièce d'identité par message ordinaire.

1. Enregistrer la date, le type de demande, le compte concerné et le canal, dans un espace restreint.
2. Accuser réception et expliquer les prochaines étapes dans un langage adapté à l'âge.
3. Vérifier l'identité uniquement si un doute raisonnable existe, avec une méthode proportionnée. Pour un mineur, examiner avec prudence la qualité et l'autorité du représentant légal, sans divulguer à un tiers les données privées du jeune sans base valable.
4. Identifier les systèmes concernés : PostgreSQL, fichiers, pièces jointes, audio, journaux, e-mails, outils tiers, sauvegardes.
5. Examiner les droits demandés : accès, rectification, effacement, limitation, opposition, portabilité si applicable, retrait du consentement.
6. Vérifier les exceptions légales et les droits d'autres personnes. Ne jamais promettre un effacement absolu si une conservation légale ou la protection des droits d'autrui s'applique.
7. Répondre sans retard indu et en principe dans un délai d'un mois. Toute prolongation autorisée doit être notifiée dans le premier mois avec ses motifs.
8. Exécuter l'action, contrôler les systèmes et documenter la réponse.
9. Clore le dossier et appliquer la durée de conservation validée pour la preuve de traitement.

## B. Suppression d'un compte

- Confirmer la demande par un canal fiable.
- Révoquer sessions et jetons.
- Supprimer ou anonymiser les données de compte et les contenus selon la règle annoncée et les droits des autres participants.
- Supprimer fichiers, miniatures, avatars, pièces jointes et messages vocaux associés selon la politique retenue.
- Identifier les données conservées pour obligation légale, sécurité ou contentieux ; isoler, restreindre et fixer une échéance.
- Faire expirer les copies dans les sauvegardes selon leur cycle documenté.
- Informer la personne de ce qui a été supprimé et de toute exception.

## C. Violation de données personnelles

Exemples : compte administrateur compromis, exposition de cartes scolaires, accès non autorisé aux messages, sauvegarde volée, fuite de jetons ou envoi de données au mauvais destinataire.

### Réaction immédiate
1. Alerter le responsable de traitement et le référent sécurité : [contacts et remplaçants].
2. Contenir l'incident sans détruire les preuves : révoquer les sessions/clefs compromises, isoler le service ou le stockage, bloquer l'accès exposé.
3. Préserver les journaux utiles et établir une chronologie en limitant les copies de données.
4. Déterminer les catégories de données, personnes concernées, volume, durée d'exposition et conséquences possibles.
5. Évaluer les risques pour les droits et libertés, en tenant particulièrement compte de la vulnérabilité des mineurs.
6. Documenter chaque violation, y compris si aucune notification n'est finalement requise.

### Notification
- Si la violation est susceptible d'engendrer un risque pour les droits et libertés, le responsable notifie la CNIL dans les meilleurs délais et, si possible, dans les 72 heures après en avoir pris connaissance (article 33 RGPD). Si le délai est dépassé, expliquer les motifs.
- Si le risque est élevé, informer les personnes concernées sans retard indu, dans un langage clair, sauf exception de l'article 34.
- Ne pas attendre la fin de l'enquête pour effectuer une notification initiale lorsque le délai légal court ; compléter ensuite si nécessaire.

### Après incident
- Corriger la cause racine, réinitialiser les secrets concernés et vérifier l'absence de persistance.
- Informer les personnes et partenaires concernés selon la décision du responsable.
- Tester les mesures correctives et mettre à jour le registre et l'analyse de risques.
- Organiser un retour d'expérience et attribuer des actions avec responsables et échéances.

## D. Contacts à compléter avant mise en service

- Responsable de traitement : [nom + téléphone sécurisé]
- Référent sécurité : [nom + téléphone]
- Référent protection des mineurs : [nom + téléphone]
- Remplaçant : [nom + téléphone]
- CNIL : https://www.cnil.fr/fr/notifier-une-violation-de-donnees-personnelles
- Registre des incidents : [emplacement protégé]

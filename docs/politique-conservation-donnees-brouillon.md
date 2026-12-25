# AGORA — Politique de conservation des données (brouillon)

> **BROUILLON À VALIDER.** Les durées ci-dessous sont des propositions de travail, pas des durées déjà appliquées. Le responsable de traitement doit les justifier, les valider et les faire respecter techniquement avant ouverture.

| Catégorie | Proposition à décider | Règle opérationnelle attendue |
|---|---|---|
| Justificatif scolaire | Suppression dès décision de vérification/refus | Supprimer fichier et référence en base ; tracer uniquement la décision et la date si nécessaire |
| Compte actif | Durée de vie du compte | Réexaminer la nécessité des champs ; informer sur l'inactivité |
| Compte supprimé | Effacement ou anonymisation après délai défini | Définir délai pour finaliser effacement, sauf conservation légale ou contentieux |
| Messages et pièces jointes | Durée liée au service et au compte, à définir | Définir suppression lors d'effacement du compte, suppression manuelle et éventuelle conservation limitée pour signalement |
| Messages vocaux | Même règle que les pièces jointes audio | Supprimer le fichier physique et ses dérivés |
| Signalements et décisions de modération | Durée nécessaire à la sécurité et à la défense des droits, à définir | Accès restreint, journalisé ; purge à échéance |
| Journaux de sécurité/IP | Durée courte, proportionnée et justifiée | Accès limité ; rotation automatique ; pas d'usage secondaire |
| Support et demandes RGPD | Durée nécessaire au traitement et à la preuve, à définir | Dossier restreint ; supprimer les pièces superflues |
| Sauvegardes | Cycle glissant documenté | Expiration automatique ; données supprimées ne doivent pas être réintroduites durablement lors d'une restauration |
| Données de facturation | Sans objet si aucune collecte de paiement ; sinon durée légale applicable | À confirmer selon modèle réel |

## Règles impératives

1. Chaque catégorie doit avoir un responsable, une finalité, une base légale, une durée et un mécanisme de purge.
2. La suppression doit couvrir la base, les fichiers, les miniatures, les caches et les exports contrôlés par AGORA.
3. Les sauvegardes doivent expirer selon un calendrier documenté ; une restauration doit rejouer les suppressions intervenues depuis la sauvegarde, lorsque nécessaire.
4. Les justificatifs scolaires ne doivent pas être conservés « au cas où ». Supprimer dès la décision, sauf obligation légale précise et validée.
5. Les contenus conservés pour traiter un signalement doivent être isolés, accessibles uniquement aux personnes habilitées et supprimés à l'échéance.
6. Les journaux ne doivent pas contenir de mots de passe, jetons de session, contenu privé ou justificatifs.
7. Les demandes d'effacement et exceptions doivent être tracées sans conserver inutilement les données effacées.

## Contrôles techniques à réaliser

- [ ] Inventaire des répertoires de fichiers et volumes PostgreSQL.
- [ ] Jobs de purge automatiques et alertes en cas d'échec.
- [ ] Suppression des fichiers orphelins et miniatures.
- [ ] Purge des sessions et jetons après suppression/fermeture de compte.
- [ ] Traitement des messages, pièces jointes, messages vocaux, signalements et journaux.
- [ ] Expiration des sauvegardes et procédure de restauration cohérente.
- [ ] Test d'effacement sur compte fictif et vérification qu'aucun fichier n'est accessible après suppression.
- [ ] Registre des exceptions légales et contentieuses, avec date de fin.

## Décisions à faire signer

- Responsable de traitement : [à compléter]
- Durées retenues et justification : [à compléter]
- Date de mise en œuvre : [à compléter]
- Personne chargée de contrôler les purges : [à compléter]
- Validation adulte / juridique : [à compléter]

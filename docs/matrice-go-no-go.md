# AGORA — Matrice de décision GO / NO-GO

> Document de pilotage interne. Une ligne marquée BLOQUÉ ne peut pas être validée par une simple déclaration : une preuve vérifiable doit être fournie. La décision finale appartient au responsable adulte de l'exploitation.

## États

- **BLOQUÉ** : prérequis absent ou risque non accepté.
- **À FAIRE** : tâche identifiée, preuve non fournie.
- **À TESTER** : travail déclaré terminé mais non vérifié.
- **VALIDÉ** : preuve datée et relue par une personne autorisée.
- **NON APPLICABLE** : justification écrite et validée.

## Matrice

| Domaine | Critère de sortie | Responsable attendu | Preuve minimale | État initial |
|---|---|---|---|---|
| Gouvernance | Structure / responsable légal identifié et mandat accepté | Adulte responsable | identité légale et document de désignation | BLOQUÉ |
| Mentions légales | Éditeur, hébergeur, contacts et représentant si requis | Responsable légal | page publiée et vérifiée | BLOQUÉ |
| Mineurs | Âges, capacité contractuelle, information et consentements définis | Responsable + juriste | parcours testé et avis documenté | BLOQUÉ |
| RGPD | Finalités, bases légales, destinataires et durées validés | Responsable de traitement | registre final signé | BLOQUÉ |
| AIPD | Nécessité évaluée ; AIPD achevée si requise | Responsable de traitement | décision motivée / AIPD | BLOQUÉ |
| Sous-traitants | Contrats, lieux de traitement et transferts vérifiés | Responsable | inventaire et contrats | BLOQUÉ |
| DSA | Qualification et obligations applicables analysées | Responsable + juriste | note de qualification | BLOQUÉ |
| Modération | Équipe formée, rôles minimaux, permanence et escalade | Référent protection | exercice P0/P1 et registre de formation | BLOQUÉ |
| Signalements | Canal illicite et suivi opérationnels | Responsable modération | test de bout en bout | À TESTER |
| Suppression | Base, fichiers, caches et sauvegardes traités selon règles | Technique + RGPD | tests d'effacement et restauration | À TESTER |
| Sécurité | Revue des accès, uploads, sessions, API et WebSocket | Référent sécurité | rapport de tests indépendant | BLOQUÉ |
| CI backend | lint, migrations et tests verts sur commit candidat | Technique | workflow GitHub vert | À TESTER |
| CI Web | build réussi sur commit candidat | Technique | workflow GitHub vert | À TESTER |
| Android | APK signé et testé sur appareils physiques | Technique | fiche de test + empreinte SHA-256 | À TESTER |
| Windows | installateur testé et signature vérifiée ou risque documenté | Technique | fiche de test | À TESTER |
| Sauvegardes | copie hors Pi et restauration réussie | Exploitant | procès-verbal de restauration | BLOQUÉ |
| Capacité | charge et limites de service mesurées | Exploitant | rapport de test de charge | BLOQUÉ |
| Support | canal surveillé et procédure de réponse définie | Support | test de réception et planning | BLOQUÉ |
| Communication | page d'état, annonces et procédure incident prêtes | Communication | validation du responsable | À FAIRE |

## Décision de lancement

- Nom de la structure :
- Responsable légal :
- Responsable de traitement :
- Référent protection des mineurs :
- Référent sécurité :
- Commit candidat :
- Date de revue :
- Nombre maximal de comptes en bêta :
- Résultat des exercices :
- Risques résiduels acceptés :
- Décision : **NO-GO / BÊTA PRIVÉE / OUVERTURE PROGRESSIVE**
- Signature du responsable adulte :

Aucune ouverture publique ne doit être décidée tant qu'un critère juridique ou de protection des mineurs reste BLOQUÉ.

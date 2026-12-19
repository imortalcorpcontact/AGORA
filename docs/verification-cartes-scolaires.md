# Vérification des comptes élèves

## Parcours d'inscription

L'inscription AGORA est réservée aux élèves et étudiants. Le formulaire demande une photo de carte scolaire, en plus de l'adresse e-mail et des identifiants. Le compte reste en attente tant que l'adresse e-mail et le statut d'élève n'ont pas été vérifiés.

La carte est envoyée après la création du compte, via une session authentifiée. L'API refuse les comptes qui ne sont pas des élèves et les comptes dont la vérification est déjà terminée.

## Fichiers acceptés et stockage

- Formats raster acceptés : JPEG, PNG et WebP.
- Taille maximale : 5 Mio.
- Le serveur vérifie la signature binaire du fichier et ne fait pas confiance au seul nom ou type déclaré par le navigateur.
- Le nom d'origine n'est pas conservé : le fichier reçoit une clé aléatoire.
- Le dossier privé est créé avec des permissions limitées ; les fichiers sont écrits avec des permissions propriétaire uniquement.
- Les cartes ne sont jamais exposées dans les profils, les messages ou les URL publiques.

## Accès et suppression

Seuls les administrateurs et fondateurs peuvent consulter la carte depuis la file de vérification. Les modérateurs ne disposent pas de cette permission. La carte est supprimée du stockage et de la base dès qu'une décision de validation ou de refus est enregistrée.

L'accès aux images utilise des en-têtes empêchant la mise en cache et le reniflage de type MIME.

## Conseils aux personnes qui s'inscrivent

Avant l'envoi, masque les informations qui ne sont pas nécessaires à la vérification, notamment l'adresse personnelle, la date de naissance, le numéro d'élève et les codes-barres/QR codes. Garde visibles uniquement les éléments nécessaires pour confirmer que la carte est bien la tienne et qu'elle correspond à un établissement scolaire.

N'envoie jamais une carte scolaire dans un salon, un message privé ou un ticket d'assistance.

## Limites à traiter avant une bêta publique

Cette fonction organise une vérification humaine ; elle ne prouve pas automatiquement l'authenticité d'une carte. Le contrôle de signature et de taille ne remplace pas un antivirus, un décodage/réencodage d'image, une politique de conservation complète ou une revue RGPD adaptée aux mineurs. Ces travaux restent requis avant une ouverture à grande échelle.

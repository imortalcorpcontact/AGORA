# Cahier des charges AGORA

## 1. Vision

AGORA est une plateforme communautaire pour élèves et professeurs. Elle rassemble des communautés scolaires, des groupes d'études supérieures, des clubs, des projets et des espaces d'échange. Slogan : **« Un lycée. Une communauté. »**

AGORA possède une identité visuelle propre : sobre, humaine, lisible et professionnelle. Le produit ne doit pas être une copie visuelle de Discord.

## 2. Publics et rôles

- **Élève** : participe aux espaces, crée des serveurs, échange et propose des améliorations.
- **Professeur** : participe et peut créer des espaces pédagogiques, partager des ressources et organiser des échanges.
- **Administrateur AGORA** : rôle interne attribué exclusivement par l'équipe AGORA.

Les rôles de plateforme sont distincts des rôles attribués dans un serveur. Un professeur n'a pas automatiquement de privilèges dans les serveurs d'autres personnes.

## 3. Inscription et vérification

Tous les comptes ordinaires doivent être vérifiés avant d'accéder à la communauté.

### Élèves
Méthodes envisageables : code d'invitation distribué par l'établissement, validation manuelle par une personne autorisée, ou justificatif scolaire lorsque cela est nécessaire.

### Professeurs
Vérification possible via adresse professionnelle, établissement déclaré et validation complémentaire. Une adresse professionnelle seule ne prouve pas toujours le statut.

### Comptes non vérifiés
Accès limité à l'assistance AGORA. Aucun accès à l'annuaire communautaire, aux profils des membres, aux serveurs, aux messages privés ou aux fichiers communautaires.

Les justificatifs doivent être traités avec accès restreint, durée de conservation minimale et suppression documentée. Ne pas conserver une copie d'une pièce d'identité si une preuve moins intrusive suffit.

## 4. Démarrage et navigation

Aucune page d'accueil promotionnelle ou tableau de bord générique après connexion.

- Membre vérifié avec historique : retrouver le dernier serveur visité.
- Nouveau membre vérifié : ouvrir l'annuaire.
- Compte non vérifié : ouvrir uniquement l'assistance.

Navigation principale : Annuaire, Mes serveurs, Messages privés, Amis, Profil, Paramètres, Suggestions.

## 5. Annuaire et serveurs

Types de visibilité :
- Public : visible dans l'annuaire.
- Privé : absent de l'annuaire, accès par invitation.
- Sur demande : visible, adhésion soumise à approbation.

Chaque serveur peut avoir un nom, une description, une icône, une bannière facultative, une ou plusieurs catégories, des salons textuels et vocaux, des membres, des rôles, des invitations, des annonces, des fils de discussion, des messages épinglés, réactions, fichiers et outils de modération.

Le créateur devient propriétaire et peut déléguer des rôles. La création est ouverte aux membres vérifiés, avec limites anti-abus.

Rôles usuels : propriétaire, administrateur, modérateur, professeur (rôle personnalisable), membre, invité. Les permissions comprennent la gestion des salons, publications, fichiers, voix, invitations, membres, rôles et paramètres. Toutes les autorisations sont vérifiées par l'API.

## 6. Catégories de l'annuaire

Catégories principales :
- Scolaire
- Études supérieures
- Gaming
- Art et création
- Clubs et associations
- Communauté
- Projets
- Technologie
- Autres

### Scolaire
Mathématiques, Français, Histoire-Géographie, Anglais, Espagnol, Allemand, Physique-Chimie, SVT, Technologie, Informatique, Arts plastiques, Musique, EPS, Philosophie, SES, Autres matières.

Filtres de niveau : collège, lycée ; classes : 6e, 5e, 4e, 3e, seconde, première, terminale. Types : révisions, entraide, cours, exercices.

### Études supérieures
Droit, Médecine et santé, Informatique, Ingénierie, Commerce et gestion, Économie, Sciences, Lettres et langues, Arts et design, Architecture, Sciences humaines, BTS et BUT, Classes préparatoires, Autres formations.

Les catégories sont une taxonomie de recherche, pas une structure obligatoire imposée aux serveurs.

## 7. Profils, amis et messages

Profil : avatar, bannière, nom d'utilisateur, identifiant unique, présentation, statut (en ligne, absent, ne pas déranger, invisible), badges, préférences et contrôles de confidentialité.

Fonctions prévues : demandes d'amis, blocage, signalement, contrôle des demandes et messages, messages privés, notifications, réactions et partage de fichiers soumis à des règles de sécurité.

Les badges de vérification sont attribués par le système. Ils ne peuvent pas être auto-déclarés.

Les professeurs ne peuvent pas consulter les messages privés d'un élève par défaut. Aucun accès caché ou surveillance générale des conversations.

## 8. Suggestions et retours

Une section dédiée permet de proposer :
- une matière ou catégorie ;
- une fonctionnalité ;
- une amélioration ;
- une modification d'interface ;
- un signalement de bug ;
- une autre idée.

Une suggestion comporte un titre, un type, une description et un auteur. Les membres peuvent voter pour les idées des autres, sous réserve de limites anti-spam.

Statuts : Reçue, En étude, Acceptée, En développement, Terminée, Refusée (avec explication).

Console équipe AGORA : consulter, filtrer, trier par popularité/type, répondre, changer le statut, expliquer un refus, fusionner les doublons et publier des notes de version.

## 9. Identité visuelle

Direction : interface éditoriale, minimaliste, anthracite, typographie claire, bordures discrètes et violet/indigo réservé aux interactions actives. Éviter les gradients excessifs, néons, avatars factices, illustrations décoratives et cartes génériques.

Conserver l'emblème communautaire déjà validé. Ne pas réinventer le logo sans demande.

## 10. Clients

- Application Web.
- Application Windows empaquetée en installateur `AGORA-Setup.exe`.
- Application Android.

Les clients partagent la même API, les mêmes comptes et les mêmes règles d'autorisation. Le packaging intervient après stabilisation et tests.

## 11. Mention de non-affiliation

Afficher dans les mentions légales et le pied de page :

> AGORA n'est pas affiliée à la Croix-Rouge de Brest et ne représente pas cet organisme.

Ne pas utiliser son logo ni suggérer un partenariat.


## 12. Signalement des messages et modération

Chaque message communautaire dispose d'une action **Signaler** accessible à ses lecteurs.

### Dépôt d'un signalement
- Le signalement concerne un message précis et conserve son identifiant, son auteur, son serveur/salon et sa date.
- Le membre choisit un motif : harcèlement, insultes, menace, contenu inapproprié, spam, discrimination ou autre.
- Une capture d'écran est obligatoire pour envoyer le signalement. Une explication complémentaire est facultative.
- La capture est téléversée de façon privée, contrôlée (type MIME réel, taille maximale, nom de fichier généré), stockée hors du répertoire public et liée au signalement.
- L'interface rappelle de masquer les données personnelles non nécessaires visibles dans la capture.
- Le serveur conserve aussi le contexte minimal du message signalé afin que la modération ne dépende pas uniquement d'une image.
- Un membre ne peut pas signaler le même message en boucle ; des limites anti-abus et une détection des signalements répétitifs sont prévues.

### Accès à la file de modération
Les signalements sont visibles uniquement par les modérateurs autorisés, les administrateurs AGORA et les deux comptes fondateurs. L'accès est contrôlé côté API, journalisé et limité au besoin d'en connaître. Une notification interne informe les personnes habilitées ; aucune preuve n'est envoyée dans un canal public ou à des personnes non autorisées.

### Examen et décisions
Un signalement ne déclenche jamais automatiquement une sanction. Le membre habilité peut :
- classer sans suite ;
- demander un complément ou marquer le signalement comme nécessitant un examen supplémentaire ;
- émettre un avertissement ;
- supprimer ou masquer le message selon les règles applicables ;
- appliquer une restriction temporaire ;
- exclure temporairement ou bannir un membre, selon ses permissions.

Toute décision de modération comporte un motif, l'identité du décideur, la date et la mesure appliquée. Les actions sensibles sont inscrites dans un journal d'audit non modifiable depuis l'interface ordinaire. Les permissions de sanction sont vérifiées côté serveur ; un modérateur ne peut pas dépasser les droits qui lui ont été attribués.

### Confidentialité et conservation
Les preuves sont privées, chiffrées en transit et protégées au repos lorsque l'infrastructure le permet. Elles ne sont jamais accessibles par une URL publique prévisible. La durée de conservation doit être définie dans la politique de confidentialité, limitée au traitement du dossier et aux éventuelles contestations ; les preuves sont ensuite supprimées de manière contrôlée. Les personnes signalées ne reçoivent pas l'identité du déclarant par défaut. Les signalements malveillants répétés peuvent eux-mêmes faire l'objet d'une mesure proportionnée.

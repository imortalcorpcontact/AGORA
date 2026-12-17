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

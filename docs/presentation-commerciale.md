# AGORA — Présentation commerciale

> Document de préparation pour la présentation du 18 décembre 2026. Les éléments ci-dessous distinguent les fonctions déjà développées des éléments encore en préparation.

## 1. Pitch en 30 secondes

AGORA est une plateforme communautaire pensée pour les élèves. Elle rassemble dans un même espace les communautés scolaires, les centres d'intérêt, les projets et les échanges entre étudiants. Chaque élève peut rejoindre des serveurs, discuter, créer des liens, participer à des salons vocaux et proposer des améliorations. L'objectif : rendre la vie étudiante plus simple, plus organisée et plus collaborative, sans mélanger cet espace avec les plateformes généralistes.

## 2. Le problème

Les échanges entre élèves sont souvent dispersés entre plusieurs applications et groupes : un outil pour les cours, un autre pour les amis, un autre pour les projets et les centres d'intérêt. Les informations se perdent, les communautés sont difficiles à organiser et les espaces ne sont pas toujours conçus pour les besoins scolaires.

## 3. La réponse AGORA

AGORA propose un espace commun organisé autour de communautés appelées serveurs.

- **Scolaire** : espaces organisés par matière.
- **Études supérieures** : communautés par domaine et parcours.
- **Gaming, art, clubs, projets et technologie** : les élèves peuvent aussi échanger au-delà des cours.
- **Messages et vocal** : échanges dans les serveurs, conversations privées entre amis et salons vocaux.
- **Profils et amis** : chaque membre personnalise son profil et construit son réseau.
- **Suggestions** : les utilisateurs peuvent demander l'ajout d'une matière ou d'une fonctionnalité.

## 4. À qui s'adresse AGORA ?

AGORA est conçue pour les élèves et étudiants. Les comptes élèves sont vérifiés avant l'accès aux espaces communautaires. Des rôles distincts existent également pour certains personnels et autres profils autorisés ; leur activation et leur vérification doivent être strictement encadrées. Les modalités de protection des données et les responsabilités de chaque établissement doivent être validées avant une bêta accueillant de vrais utilisateurs.

## 5. Différenciation

| Plateforme généraliste | AGORA |
|---|---|
| Espaces conçus pour tout public | Organisation pensée pour les besoins des élèves |
| Communautés sans structure scolaire native | Matières, études supérieures et projets |
| Suggestions souvent externes | Suggestions et votes intégrés au produit |
| Modération variable selon les groupes | Rôles, permissions et outils de signalement prévus |

AGORA ne cherche pas à remplacer tous les outils scolaires officiels : elle vise surtout les échanges, l'entraide et les communautés entre élèves.

## 6. Modèle économique envisagé

Le dépôt contient déjà une formule individuelle AGORA Plus, avec personnalisation avancée, et un parcours de demande de rendez-vous pour paiement en espèces. Le paiement n'active pas automatiquement l'abonnement : un responsable doit confirmer le rendez-vous, vérifier le paiement et clôturer la demande.

Les tarifs, la durée, le renouvellement, les remboursements et les conditions de résiliation ne sont pas encore validés. Une offre sous licence pour les établissements reste à concevoir. Aucune vente ne doit commencer avant la validation du cadre contractuel, de facturation et de protection des données.

## 7. État réel du produit

### Développé dans le MVP

- Comptes, profils et relations entre amis.
- Serveurs, messages, invitations et permissions.
- Messages privés avec pièces jointes.
- Salons vocaux WebRTC pour petits groupes.
- Notifications persistées et WebSocket.
- Vérification e-mail, récupération de mot de passe et double authentification TOTP.
- Outils de signalement et de modération déjà présents dans le socle communautaire.
- Client Web installable et projets sources Windows/Android.

### Pas encore prêt pour une ouverture publique

- Validation de l'exploitation en production, des sauvegardes, de la restauration et de la supervision.
- Génération, signature, installation et tests finaux des clients Windows et Android.
- Configuration TURN et infrastructure vocale adaptée à l'usage réel.
- Limitation de débit, analyse antivirus, codes de secours 2FA et audit indépendant.
- Tests réels de bout en bout, documents contractuels et politique de confidentialité adaptés au public visé.
- Validation du modèle de paiement, de la facturation, des remboursements et de la structure habilitée à commercialiser AGORA.

**Formulation à utiliser à l'oral :** « Nous avons développé un MVP technique avec les principales briques fonctionnelles. Nous préparons maintenant une bêta privée et les validations nécessaires avant une ouverture plus large. »

## 8. Démonstration conseillée (3 à 4 minutes)

1. **Accueil et identité** — présenter le nom AGORA et l'idée : une communauté réservée aux élèves.
2. **Serveurs** — montrer les catégories Scolaire, Études supérieures, Gaming, Art et création, Clubs, Projets et Technologie.
3. **Échanges** — ouvrir un serveur de démonstration et montrer un canal de discussion.
4. **Profil** — montrer la personnalisation du profil et les relations entre amis.
5. **Fonctions sociales** — présenter les messages privés, les pièces jointes et le principe des salons vocaux.
6. **Participation** — montrer comment un élève peut proposer une matière ou une fonctionnalité.
7. **Confiance** — expliquer les vérifications, les rôles, les permissions et le signalement.

Ne montrer que les écrans réellement opérationnels dans l'environnement de démonstration. Si une fonction n'est pas configurée, la présenter comme une fonction du MVP en cours de validation, pas comme un service déjà disponible.

## 9. Questions possibles

**Pourquoi ne pas simplement utiliser Discord ?**  
Discord est généraliste. AGORA organise les communautés autour des matières, des études, des projets et des centres d'intérêt des élèves, avec une gouvernance pensée pour cet usage.

**Est-ce déjà disponible pour tous ?**  
Non. Le MVP technique est développé, mais AGORA n'est pas encore ouverte au public. Une bêta privée devra précéder le lancement.

**Les professeurs et personnels peuvent-ils rejoindre AGORA ?**  
Certains rôles de personnel existent dans le produit. Leur activation doit être limitée, vérifiée et définie par les règles de chaque établissement ; ils ne doivent pas disposer d'un accès général aux messages privés des élèves.

**Comment AGORA gagnera-t-elle de l'argent ?**  
Une formule individuelle AGORA Plus et un parcours de paiement en espèces sur rendez-vous existent techniquement. Les tarifs et conditions ne sont pas encore publiés. Une offre établissement reste à concevoir.

**Comment les utilisateurs seront-ils protégés ?**  
Le produit prévoit la vérification des comptes, des rôles et permissions, le signalement et des outils de modération. Avant l'ouverture, il reste à compléter les protections techniques, les règles de conservation et la conformité liée aux mineurs.

**AGORA est-elle liée à la Croix-Rouge de Brest ?**  
Non. AGORA n'est pas affiliée à la Croix-Rouge de Brest et ne représente pas cet organisme.

## 10. Conclusion à prononcer

AGORA part d'une idée simple : les élèves ont besoin d'un espace qui leur ressemble, où ils peuvent s'entraider, apprendre, créer des projets et développer leurs communautés. Le MVP pose les bases techniques de cette vision. La prochaine étape est une bêta privée, avec des tests et des garanties solides avant toute ouverture plus large.

---

## Checklist avant la présentation

- [ ] Ouvrir le dépôt GitHub et vérifier que la branche de démonstration est accessible.
- [ ] Lancer l'API et le client Web sur une base de test, jamais sur des données réelles d'élèves.
- [ ] Préparer deux comptes fictifs et quelques serveurs/messages de démonstration.
- [ ] Tester la connexion, la navigation et les pages à montrer.
- [ ] Prévoir des captures d'écran de secours si le réseau ou la démo échoue.
- [ ] Ne pas afficher de secrets, tokens, adresses personnelles ou données réelles.
- [ ] Ne pas annoncer de date de lancement, de tarif ou de partenariat non confirmé.

# 01. Vision et principes

Projet : **EU Grass Producers**. Version du 28 décembre 2026. Fichier 1 sur 6.

| Fichier | Contenu |
| --- | --- |
| `01_vision_et_principes.md` | Objectif, règles R1 à R20, vocabulaire commun, budget, interdits, points ouverts |
| `02_regles_qualification.md` | Qui est accepté, refusé ou mis en attente, et avec quelles preuves |
| `03_architecture_data.md` | Base Neon, tables, sécurité, sauvegardes |
| `04_pipeline_et_quotas.md` | Robots, découverte, IA, e-mails, quotas |
| `05_fonctionnalites_site.md` | Site Astro, carte MapLibre, filtres, fiches, langues, SEO, administration |
| `06_design.md` | **Seule source du style** : couleurs, polices, composants, budget de vitesse |

## 1. Mode d'emploi pour les agents développeurs

1. Lire les 6 fichiers avant d'écrire du code. **Rien n'est construit** : aucun code, aucun compte, aucun domaine acheté, aucun test lancé.
2. Employer exactement les codes de la section 6. N'en créer aucun autre sans accord du porteur du projet.
3. En cas de conflit : règles R1 à R20, puis `02`, puis `03`, puis `04`, puis `05`, puis `06`. Pour l'apparence, `06` fait seul autorité.
4. Le porteur du projet est novice en informatique : lui parler en français, sans jargon, et lui poser des questions à choix multiples.
5. Revérifier les offres gratuites des services tiers avant de coder : elles changent souvent.

### Origine des informations

| Marque | Sens |
| --- | --- |
| (aucune) | Vient du dossier de passation ou du cahier des charges d'origine |
| `[DEMANDE]` | Vient de la commande des 5 premiers fichiers (28 décembre 2026) ou du fichier de design fourni le 29 décembre |
| `[PROPOSÉ]` | Complément technique absent des sources, applicable par défaut et modifiable |
| `[À VÉRIFIER]` | Information non confirmée, à contrôler avant de s'y fier |
| `[À DÉCIDER]` | Choix réservé au porteur du projet ; appliquer le comportement prudent indiqué |

## 2. Objectif

Un annuaire public, multilingue et autonome des élevages extensifs des **27 pays de l'Union européenne** nourris **uniquement à l'herbe et au foin, sans aucune céréale ni aliment concentré, pendant toute la vie de l'animal, engraissement et finition avant abattage compris**.

L'annuaire démarre vide, découvre lui-même les fermes, vérifie les preuves, pose la question par e-mail en cas de doute, se recontrôle seul et ne coûte presque rien.

**Finalités :**

1. Permettre au public de trouver ces éleveurs en confiance.
2. Donner à ces éleveurs de la visibilité et des ventes directes.

## 3. Proposition de valeur et publics

| Public | Besoin | Réponse du site |
| --- | --- | --- |
| Consommateurs de l'UE | Savoir si « nourri à l'herbe » cache une finition aux céréales | Seules les fermes prouvées sont affichées, avec citation, lien et date |
| Éleveurs 100 % herbe de l'UE | Être trouvés et vendre en direct | Fiche gratuite, badge facultatif, mise à jour par lien unique |
| Journalistes culinaires, agricoles et nutritionnels | Chiffres citables | Observatoire trimestriel avec méthode et taille d'échantillon |
| Associations et labels | Voir leurs exigences décrites exactement | Inventaire des labels et de leur règle sur les céréales |

Ce qui distingue le site : une preuve écrite, consultable et datée pour chaque fiche, et non une simple déclaration commerciale.

## 4. Règle d'or absolue

> **100 % herbe et foin. 0 % céréales. Zéro ensilage de maïs. Zéro soja. Zéro aliment concentré. Toute la vie de l'animal, finition comprise.**

- **Autorisé :** herbe fraîche et pâturage, foin, fourrages d'herbe, y compris **ensilage et enrubannage d'herbe** (D11) ; **sel et minéraux** (D12).
- « 100 % herbe et foin » se lit partout avec ces deux précisions. Un « ensilage » dont la plante n'est pas nommée n'est ni accepté ni refusé : il reste à préciser.
- **Interdit :** toute céréale, maïs sous toutes ses formes (grain, plante entière, ensilage), soja, pulpes, aliments concentrés et granulés contenant ces matières.
- **Tolérance :** aucune. « Un peu de céréales », « seulement en finition », « 95 % herbe » et « occasionnellement » conduisent au refus.
- « Nourri à l'herbe », « grass-fed », « pâturage », « plein air » et « bio » **ne suffisent jamais seuls** : ils peuvent masquer une finition aux céréales.

L'interdiction explicite du soja et de l'ensilage de maïs vient de la commande `[DEMANDE]`. Elle précise l'interdiction des céréales et des concentrés sans la contredire.

## 5. Les 20 règles du projet

Ces numéros sont cités dans les 6 fichiers, dans le code et dans les tests.

| N° | Règle |
| --- | --- |
| **R1** | **Fiabilité avant volume.** Une fiche douteuse ou incomplète n'est pas publiée. Aucune fiche sans preuve écrite. |
| **R2** | **Régime.** 100 % herbe et foin (ensilage d'herbe, sel et minéraux admis), zéro céréale, zéro ensilage de maïs, zéro soja, zéro concentré. |
| **R3** | **Durée.** R2 vaut pour toute la vie de l'animal, engraissement et finition avant abattage compris. |
| **R4** | **Mentions génériques insuffisantes.** Herbe, pâturage, grass-fed, plein air ou bio seuls ne valent jamais preuve. |
| **R5** | **L'IA propose, les règles décident, la preuve tranche.** Seul un programme de règles Python fixe le statut. |
| **R6** | **Citation mot pour mot.** Une citation absente du texte lu annule la réponse de l'IA. |
| **R7** | **Labels.** Un label qui tolère les céréales ne suffit jamais ; il faut une preuve individuelle explicite et vérifiable. |
| **R8** | **Un contact tous les 5 ans.** Au plus un e-mail de vérification par ferme et par adresse en 5 ans, bloqué par la base elle-même. |
| **R9** | **Le silence ne vaut rien.** Sans réponse, aucune publication. |
| **R10** | **Pause par défaut.** IA indisponible, quota atteint ou erreur : le robot s'arrête, il ne publie pas. |
| **R11** | **Zéro dépense automatique.** Aucune carte bancaire enregistrée, aucune bascule payante dans le code. |
| **R12** | **Disjoncteur à 80 %.** Chaque service est coupé au plus tard à 80 % de sa limite gratuite. |
| **R13** | **Pas de suspension sur une panne isolée.** Suspension pour site muet après 3 échecs sur 3 mois civils distincts. |
| **R14** | **Aucune donnée personnelle dans le dépôt public.** Ni dans le code, ni dans l'historique, les journaux d'exécution, les artefacts ou les caches GitHub. |
| **R15** | **Contributions vérifiées.** Un signalement ou une proposition n'est jamais publié comme un fait sans vérification. |
| **R16** | **Double lecture.** Publication automatique seulement si deux modèles d'IA différents concluent pareil. |
| **R17** | **Le doute va à l'humain.** Contradiction ou ambiguïté : revue par l'administrateur. |
| **R18** | **Tout est journalisé.** Chaque création, modification ou changement de statut est écrit dans `audit_logs`. |
| **R19** | **Seul `PUBLISHED` est public.** Aucune ferme candidate, en attente ou refusée n'est nommée sur le site. |
| **R20** | **Rien n'est inventé.** Information absente : valeur vide et affichage « non précisé ». |

## 6. Vocabulaire commun obligatoire

### 6.1 Statuts d'une ferme (`producer_status`)

| Code | Sens | Visible du public |
| --- | --- | --- |
| `CANDIDATE` | Trouvée, pas encore tranchée, ou en revue humaine | Non |
| `PENDING_EMAIL` | Cas B : conformité possible mais incomplète, confirmation attendue | Non |
| `PUBLISHED` | Cas A, ou cas B confirmé par écrit : conforme et prouvé | **Oui** |
| `REJECTED` | Cas C : écart prouvé | Non |
| `SUSPENDED` | Conformité perdue ou indisponibilité durable vérifiée | Non (le badge affiche « Vérification suspendue ») |

La revue humaine n'est pas un statut : c'est l'indicateur `review_required = true`, accompagné de `review_reason`.

### 6.2 Modes de validation (`validation_mode`)

| Code | Libellé public |
| --- | --- |
| `EXPLICIT_WEB_PROOF` | Preuve publiée |
| `EMAIL_CONFIRMED` | Déclaration écrite du producteur |
| `STRICT_LABEL_CERTIFIED` | Certification vérifiée |

### 6.3 Autres codes

| Famille | Codes |
| --- | --- |
| Espèces (`species_code`) | `BOVIN`, `OVIN`, `CAPRIN`, `AUTRE_HERBIVORE` |
| Produits (`product_code`) | `VIANDE`, `LAIT`, `FROMAGE`, `AUTRE_PRODUIT` |
| Règle d'un label sur les céréales (`grain_policy`) | `STRICTLY_FORBIDDEN`, `TOLERATED_OR_ALLOWED`, `UNKNOWN` |
| Verdict d'un e-mail (`email_verdict`) | `CONFIRMED_100_GRASS`, `USES_GRAIN_REJECTED`, `AMBIGUOUS_NEEDS_HUMAN` |
| État d'exploration (`queue_status`) | `TODO`, `IN_PROGRESS`, `COMPLETED` |
| Réponse à trois valeurs (`tri_state`) | `YES`, `NO`, `UNKNOWN` (affiché « non précisé ») |
| Conclusion de qualification (`qualification_case`) | `A`, `B`, `C`, `REVIEW` |

`AUTRE_HERBIVORE` et `AUTRE_PRODUIT` traduisent le « etc. » du cahier des charges `[PROPOSÉ]` et s'accompagnent d'un texte précis. `UNKNOWN` pour un label signifie « cahier des charges pas encore contrôlé » et se traite comme `TOLERATED_OR_ALLOWED` `[PROPOSÉ]`.

## 7. Qualités attendues du système

| Qualité | Traduction concrète |
| --- | --- |
| Organique | Démarre vide, grandit région par région sur les 244 régions NUTS 2 |
| Vivant | Compteurs d'accueil recalculés à chaque passage du robot |
| Autonome | Les robots tournent chez GitHub, pas sur l'ordinateur de l'administrateur |
| Souple | IA, carte, recherche et e-mail se remplacent par un réglage |
| Intelligent | Une IA lit toutes les langues, puis des règles strictes décident |
| Initiateur | Le robot écrit aux éleveurs et propose chaque semaine des améliorations |
| Adaptatif | Recherches sans résultat et retours visiteurs orientent les explorations |
| Automatisé | Découverte, audit, e-mails, statistiques et sauvegardes suivent un horaire |

## 8. Bon sens et ton éditorial

**Bon sens :**

1. Préférer 30 producteurs réellement conformes à 3 000 fiches incertaines.
2. Choisir la solution la plus simple qui respecte R1 à R20.
3. Commencer par les sources fiables (labels, associations, annuaires), puis élargir.
4. Une panne passagère n'est pas une preuve.
5. Un robot en panne doit se voir : alarme extérieure et rapport du dimanche.

**Ton : sobre, factuel, transparent** `[DEMANDE]`.

| Faire | Ne pas faire |
| --- | --- |
| « Vérifié il y a 12 jours. Source : page Élevage du site de la ferme. » | « La meilleure viande d'Europe ! » |
| « Non précisé » | Deviner ou compléter |
| « Selon la réponse écrite de l'éleveur du 3 mars 2027 » | « Certifié par EU Grass Producers » |
| « Nous n'avons pas trouvé de preuve suffisante » | Accuser une ferme nommée de tromperie |
| Donner la taille d'échantillon et la date d'un chiffre | Présenter les fermes analysées comme toutes les fermes d'Europe |

Aucune promesse de santé, aucun superlatif, aucun classement de qualité entre éleveurs.

## 9. Budget

| Poste | Budget |
| --- | --- |
| Fonctionnement mensuel | **0 €** |
| Domaine avec boîte e-mail, seule dépense acceptée | Environ 7,50 € par an (exemple : `.eu` chez Infomaniak, 4,25 € la première année) |
| Carte bancaire chez un service tiers | Aucune, sauf l'achat du domaine |

- Si un service demande une carte pour vérifier le compte (Exa peut le faire), ne pas la donner et se passer du service.
- Un quota atteint provoque une pause, jamais une facture (R10, R11).
- Pas de dépendance à un essai temporaire.
- Variante à 0 € strict, non retenue : adresse Gmail et site en `workers.dev`, moins crédible pour les éleveurs.
- Option possible plus tard, seulement sur décision humaine : achat unique de 10 $ chez OpenRouter, qui porte ses modèles gratuits de 50 à 1 000 demandes par jour.

## 10. Interdits absolus

1. Inventer une ferme, une preuve, une citation, une race, une coordonnée ou une statistique (R20).
2. Mettre de fausses fiches en production. Les données d'essai restent dans les tests, avec des noms manifestement fictifs.
3. Publier sur le seul avis d'une IA (R5).
4. Contourner la règle des 5 ans (R8).
5. Écrire une clé secrète dans le code, ou une donnée personnelle dans le dépôt public (R14).
6. Créer un compte ou collecter automatiquement sur Facebook ou Instagram.
7. Activer un service payant ou une bascule payante (R11).
8. Contourner un `robots.txt`, une connexion ou un blocage.
9. **Pas de sur-ingénierie** `[DEMANDE]` : pas de microservices, de Kubernetes, de file de messages externe, de comptes visiteurs, d'application mobile ni de bibliothèque ajoutée « au cas où ».
10. Laisser croire à un site officiel de l'Union européenne ou à une certification officielle.

## 11. Hors périmètre

- Certification physique sur place et audit vétérinaire.
- Paiement en ligne et place de marché : le site renvoie vers les canaux de l'éleveur.
- Garantie juridique européenne attachée au nom du site.

## 12. Stack

| Couche | Choix | Origine |
| --- | --- | --- |
| Site | Astro 7, pages fabriquées à l'avance | Dossier et commande |
| Hébergement | Cloudflare Workers, formule gratuite | Dossier |
| Base | **Neon** (PostgreSQL, PostGIS dans le schéma `extensions`) | Dossier, confirmé le 28 décembre 2026 |
| Carte | **MapLibre** | Dossier, confirmé le 28 décembre 2026 |
| Fond de carte | OpenFreeMap | Dossier |
| Adresse vers point GPS | Nominatim, une fois par fiche | Dossier |
| Robots | GitHub Actions, dépôt public, Python | Dossier |
| Recherche | Carnet de sources, puis Bright Data, Exa, Tavily | Dossier |
| Lecture | Lecture légère, puis Crawl4AI, puis Firecrawl | Dossier |
| IA | Gemini 3.1 Flash-Lite, puis Groq, puis OpenRouter `:free` | Dossier |
| E-mails | Boîte du domaine (SMTP pour envoyer, IMAP pour lire) | Dossier |
| Formulaires et admin | Cloudflare Worker, Turnstile, connexion GitHub | Dossier |

### Choix confirmés et écart avec le dossier

- **Neon et MapLibre.** La commande des 5 fichiers citait Supabase et Leaflet. Interrogé sur cette différence, le porteur du projet a choisi le 28 décembre 2026 de garder **Neon et MapLibre**. Ne pas réintroduire Supabase ni Leaflet.
- **Un seul écart avec le dossier.** La recette 14 rangeait les fiches publiées dans le dépôt public, ce qui contredit R14. Ici, elles sont exportées seulement pendant la fabrication du site (`03`, section 6.2).

## 13. Ordre de construction

| Étape | Contenu | Condition pour passer à la suite |
| --- | --- | --- |
| 1. Comptes | GitHub, Cloudflare, Neon, Google AI Studio, Groq, OpenRouter, Tavily, Bright Data, Exa, Firecrawl, puis domaine et boîte | Aucune carte donnée ; offres revérifiées |
| 2. Coquille vide en ligne | 6 langues, compteurs à zéro, méthodologie, carte vide, 244 régions en base | Site accessible, base sécurisée |
| 3. Robots à blanc | Découverte et qualification sur 2 régions pilotes, tout passe en revue humaine | Aucune fiche non conforme proposée à la publication |
| 4. E-mails et audit | Envoi et relève des réponses | Modèles relus et points légaux validés |
| 5. Autonomie | Publication automatique en double lecture, 27 pays, rapport du dimanche, puis 24 langues | Décision explicite de l'administrateur |

**Rien n'est publié automatiquement avant l'étape 5** (`auto_publish_enabled = false`).

## 14. À décider par le porteur du projet

| N° | Question | Comportement en attendant |
| --- | --- | --- |
| D1 | Un seul administrateur ? | Oui |
| D2 | Code écrit par une IA dans un dépôt GitHub public ? | Oui |
| D3 | 6 langues au départ (FR, EN, DE, NL, ES, IT), puis 24 ? | Oui |
| D4 | Hors périmètre de la section 11 confirmé ? | Oui |
| D5 | Nom du site et du domaine, sans confusion avec un site officiel de l'UE ? | Nom provisoire dans un seul réglage |
| D6 | Vendeur du domaine ? | Infomaniak est un exemple |
| D7 | Quelles 2 régions pilotes ? | Étape 3 bloquée |
| D8 | Quel service d'alarme ? | À choisir à l'étape 3 |
| D9 | Qui valide les points légaux ? | Envoi d'e-mails bloqué |
| D10 | Quand autoriser la publication automatique ? | `auto_publish_enabled = false` |

### Décidé par le porteur du projet le 28 décembre 2026

| N° | Question | Décision |
| --- | --- | --- |
| D11 | Ensilage ou enrubannage d'**herbe** ? | **Accepté** |
| D12 | Sel et minéraux ? | **Acceptés**, sans céréales, soja ni autre concentré dans leur composition |
| D13 | Validité maximale d'une preuve ? | **7 ans**, voir `02`, section 8 |

Les vitamines n'ont pas fait l'objet de la question : revue humaine si une page en parle.

## 15. Éléments douteux ou non vérifiés

| Élément | Doute |
| --- | --- |
| Limites gratuites de Gemini | Relevés d'utilisateurs, à lire dans Google AI Studio le jour de l'installation |
| Limites de Groq | Une baisse à 100 demandes par jour est évoquée, sans confirmation |
| Bright Data, 5 000 crédits par mois | Source : le vendeur ; crédits partagés avec ses autres outils |
| Exa, environ 1 400 recherches | Estimation d'après le tarif ; carte parfois demandée |
| Total d'environ 7 000 recherches par mois | Maximum théorique |
| Boîte Infomaniak en IMAP et SMTP | Non confirmé, à vérifier avant l'achat |
| GitHub Actions pour un robot d'exploration | Conditions d'usage non lues en détail ; les programmes Python doivent pouvoir tourner ailleurs |
| Moteurs interrogés par intermédiaire, extraits Facebook et Instagram compris | Les conditions des plateformes peuvent l'interdire |
| E-mails à des adresses relevées sur le web | Règles différentes selon les pays, à faire valider par un juriste |
| RGPD | Une ferme tenue par une personne est concernée, à faire valider |
| Données OpenStreetMap | Licence ODbL avec obligations en cas de réutilisation |
| Cloudflare Access demanderait un paiement | Source tierce ; outil non retenu |
| Badge chez les éleveurs | Gain de référencement non garanti |
| Capacité de recherche notée 5 sur 10 | Estimation jamais mesurée ; faire le test du fichier `04`, section 5.5 |
| ScrapingAnt, ZenRows, Apify, Jina | Non retenus ou non vérifiés |

## 16. Définition de « terminé »

Une tâche est terminée quand : le code respecte R1 à R20 ; les tests automatiques passent ; aucun secret ni donnée personnelle n'entre dans le dépôt ; les textes visibles existent dans les langues actives ; le porteur du projet a reçu une explication simple de ce qui change.

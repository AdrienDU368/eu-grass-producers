# 04. Robots, découverte et quotas

Projet : **EU Grass Producers**. Version du 28 décembre 2026. Fichier 4 sur 6.
Les règles R1 à R20, les codes et les marques `[DEMANDE]`, `[PROPOSÉ]`, `[À VÉRIFIER]`, `[À DÉCIDER]` sont définis dans `01_vision_et_principes.md`.

## 1. Les robots

Les robots sont des programmes Python lancés à heures fixes par GitHub Actions, gratuit pour un dépôt public. Ils ne dépendent pas de l'ordinateur de l'administrateur.

| Fichier dans `.github/workflows/` | Robot | Rythme | Horaire UTC `[PROPOSÉ]` | Travail |
| --- | --- | --- | --- | --- |
| `01_drip_discovery.yml` | `DISCOVERY` | **Quotidien**, toutes les 6 heures | `17 1,7,13,19 * * *` | Région suivante, recherche, lecture, qualification, enregistrement |
| `02_periodic_audit.yml` | `AUDIT` | **Quotidien** | `43 4 * * *` | Recontrôle des 10 fiches vérifiées depuis le plus longtemps |
| `03_email_pipeline.yml` | `EMAILS` | **Quotidien**, deux fois, et à la demande | `23 6,15 * * *` | Envoi des questions, relève et classement des réponses, liens uniques |
| `04_community_and_product_analyst.yml` | `ANALYST` | **Hebdomadaire**, dimanche | `37 17 * * 0` | Signalements, idées, dictionnaire, test des services, rapport |
| `05_backup.yml` | `BACKUP` | **Hebdomadaire** | `11 2 * * 1` | Copie chiffrée de la base |
| `06_publish.yml` | `PUBLISH` | Après chaque changement public | Déclenché | Export, fabrication et envoi du site |
| `07_monthly_labels.yml` | `LABELS` | **Mensuel** `[DEMANDE]` | `31 3 2 * *` | Cahiers des charges, appartenances, carnet de sources, mesure des moteurs |

Le rapport du dimanche ajoute **chaque trimestre** l'Observatoire et le rappel d'essai de restauration.

### 1.1 Règles communes

1. **Un seul robot écrit à la fois.** Verrou global : dans une transaction protégée par un verrou consultatif PostgreSQL, vérifier qu'aucune ligne de `worker_state` n'a `locked_until > now()`, puis poser le sien pour 45 minutes. Si la place est prise : réessayer 3 fois à 5 minutes d'intervalle, puis sortir sans erreur.
2. Ne pas compter sur `concurrency` de GitHub pour ce verrou : une exécution en attente peut être remplacée par la suivante. L'utiliser seulement pour éviter deux exécutions du même fichier.
3. Fixer `timeout-minutes: 40`.
4. Déroulement : vérifier `paused` ; lire le `checkpoint` ; vérifier les quotas ; travailler par petits lots ; enregistrer après **chaque** lot ; libérer le verrou ; signaler « vivant » à l'alarme.
5. Relancer un robot interrompu ne doit créer ni doublon, ni second e-mail.
6. Les horaires GitHub sont approximatifs : ne jamais dépendre de la minute exacte.
7. GitHub coupe les tâches planifiées d'un dépôt public après 60 jours sans activité. `DISCOVERY` enregistre donc `site/public/data/stats.json` à chaque passage. Contrôler au bout d'un mois que cela suffit `[À VÉRIFIER]`.
8. Droits GitHub minimaux dans chaque fichier : `contents: read`, et `contents: write` seulement pour l'enregistrement de `stats.json`.
9. Épingler les actions externes sur une empreinte de version. Aucun déclenchement par une demande de modification venue d'un tiers ne doit accéder aux secrets.
10. Journaux publics : identifiants numériques seulement (R14).

### 1.2 Organisation du code

```text
automation/
├── core/           database.py  quota_manager.py  checkpoint.py  lock.py  heartbeat.py  settings.py
├── discovery/      regional_search.py  source_registry.py  search_engines.py  osm_farms.py  alerts.py  deduplicator.py
├── reading/        robots_txt.py  light_reader.py  crawl4ai_reader.py  firecrawl_reader.py
├── intelligence/   llm_client.py  query_generator.py  evidence_extractor.py
├── qualification/  models.py  ai_qualifier.py  evidence_validator.py  rules_engine.py
├── email/          email_sender.py  reply_processor.py  magic_link.py  templates/{langue}.txt
├── auditing/       website_audit.py  label_audit.py
├── community/      weekly_analyst.py  barometer.py
├── publishing/     export_site_data.py
└── backup/         backup.py  restore.py
tests/
```

Bibliothèques de départ : `httpx`, `selectolax`, `pydantic`, `psycopg`, `crawl4ai`. Crawl4AI n'est installé que si une page en a besoin, car il télécharge un navigateur.

## 2. Vue d'ensemble

```text
Carnet de sources, moteurs, alertes, visiteurs, OpenStreetMap
  -> déduplication -> lecture (5 pages au plus) -> IA -> citation vérifiée -> règles
       cas A  -> double lecture ou humain -> PUBLISHED -> publication du site
       cas B  -> PENDING_EMAIL -> 1 e-mail -> réponse -> règles
       cas C  -> REJECTED
       REVIEW -> administration
PUBLISHED -> audit quotidien -> maintien, PENDING_EMAIL ou SUSPENDED
```

Le site se remplit au goutte-à-goutte : un quota épuisé ralentit la croissance, il ne casse rien.

## 3. Découverte : les sources, par ordre de priorité

1. **Carnet de sources (`sources`).** Labels, associations d'éleveurs, annuaires de vente directe, réseaux de prairies permanentes. Le robot lit leurs listes de membres : gratuit, et la source la plus riche.
2. **Exploration en chaîne.** Chaque association ou annuaire livre ses membres, puis ses partenaires, qui rejoignent le carnet (`found_via_source_id`). Un nouveau domaine est approuvé par l'administrateur avant lecture régulière `[PROPOSÉ]`.
3. **Plans de site et flux RSS** (`sitemap.xml`, `/feed`) des sources et fermes connues, sans consommer de recherche.
4. **Moteurs de recherche**, section 5.
5. **OpenStreetMap** : points `shop=farm`, qui donnent des noms à vérifier, avec mention de la source. Vérifier les obligations de la licence ODbL `[À VÉRIFIER]`.
6. **Google Alerts** : alertes par langue, par exemple « élevage 100 % herbe sans céréales », envoyées à la boîte du projet et relevées par `EMAILS`.
7. **Personnes** : repérages de l'administrateur, formulaire « Inscrire ma ferme », propositions des visiteurs, recommandations d'éleveurs demandées dans chaque e-mail.

Une source fait découvrir une ferme. Elle ne la publie jamais.

**Réseaux sociaux.** Ni compte, ni connexion, ni collecte sur Facebook ou Instagram. Seule possibilité : des recherches du type `site:facebook.com "sans céréales" élevage`, dont on lit uniquement l'extrait affiché par le moteur. Vérifier les conditions des plateformes avant usage `[À VÉRIFIER]`. Un tel extrait n'est jamais une preuve.

## 4. Les 27 pays

244 régions NUTS 2, nomenclature 2024. Total recompté le 28 décembre 2026 à partir des codes d'Eurostat.

| Pays | Code | Régions | Langues de recherche |
| --- | --- | --- | --- |
| Allemagne | DE | 38 | de |
| Autriche | AT | 9 | de |
| Belgique | BE | 11 | nl, fr, de selon la région |
| Bulgarie | BG | 6 | bg |
| Chypre | CY | 1 | el, en |
| Croatie | HR | 4 | hr |
| Danemark | DK | 5 | da |
| Espagne | ES | 19 | es, plus ca, gl, eu selon la région |
| Estonie | EE | 1 | et |
| Finlande | FI | 5 | fi, sv |
| France | FR | 27 | fr |
| Grèce | GR (`EL` chez Eurostat) | 13 | el |
| Hongrie | HU | 8 | hu |
| Irlande | IE | 3 | en, ga |
| Italie | IT | 21 | it, plus de au Tyrol du Sud |
| Lettonie | LV | 1 | lv |
| Lituanie | LT | 2 | lt |
| Luxembourg | LU | 1 | fr, de |
| Malte | MT | 1 | en, mt |
| Pays-Bas | NL | 12 | nl |
| Pologne | PL | 17 | pl |
| Portugal | PT | 9 | pt |
| Roumanie | RO | 8 | ro |
| Slovaquie | SK | 4 | sk |
| Slovénie | SI | 2 | sl |
| Suède | SE | 8 | sv |
| Tchéquie | CZ | 8 | cs |
| **Total** | **27** | **244** | |

La langue de recherche est indépendante des langues du site : toute l'Europe est explorée dès l'étape 5, même si le site n'est affiché qu'en 6 langues.

### 4.1 Ordre d'exploration

1. Étape 3 : uniquement les 2 régions pilotes (D7).
2. Étape 5 : ligne `IN_PROGRESS`, puis `TODO`. Alterner les pays pour ne pas remplir un seul pays `[PROPOSÉ]`.
3. Toutes les lignes `COMPLETED` : reprendre la plus ancienne, au plus tôt 180 jours après `[PROPOSÉ]`.
4. Une région où des visiteurs cherchent sans résultat passe devant (`search_logs`).

`COMPLETED` signifie « recherches prévues effectuées », pas « toutes les fermes trouvées ». Le site doit employer cette nuance.

## 5. Recherche multilingue

### 5.1 Moteurs

| Moteur | Rôle | Gratuit par mois | Plafond mensuel | Plafond par jour | Par passage |
| --- | --- | --- | --- | --- | --- |
| Bright Data SERP | Résultats de vrais moteurs, pays par pays | 5 000 crédits | 4 000 | 129 | 32 |
| Exa | Trouve par le sens, sans les mots exacts | 10 $, environ 1 400 recherches | 1 120 | 36 | 9 |
| Tavily | Complément | 1 000 crédits, 1 par recherche simple | 800 | 25 | 6 |

- Les plafonds quotidiens respectent le plafond mensuel, même sur 31 jours. Environ 5 900 recherches par mois après application de R12, sur 7 000 théoriques.
- Bright Data partage ses crédits avec ses autres outils : n'en utiliser aucun autre.
- Commencer par un seul moteur, puis brancher les suivants après le test 5.5.
- L'extrait affiché par un moteur sert seulement à choisir les pages à ouvrir.

### 5.2 Requêtes

- **3 à 5 recherches ciblées** par ligne de la file, dans la langue de la région.
- Construction : expression du dictionnaire + espèce ou produit + nom de la région ou d'une grande ville.
- L'IA peut proposer des requêtes. Elles restent courtes et sont enregistrées dans `search_queries`.
- Ne pas rejouer une requête identique avant 180 jours `[PROPOSÉ]`.

### 5.3 Dictionnaire de départ (`search_expressions`)

Expressions issues du projet :

| Langue | Expressions |
| --- | --- |
| fr | `bœuf 100% herbe sans céréales`, `élevage 100 % herbe sans céréales` |
| de | `weidefleisch ohne kraftfutter`, `ohne Kraftfutter` |
| nl | `100% grasgevoerd geen krachtvoer`, `100% grasgevoerd zonder krachtvoer`, `zonder krachtvoer` |
| it | `senza cereali` |
| es | `sin piensos` |
| pl | `bez zbóż` |

Propositions pour les autres langues `[PROPOSÉ]`, **à faire relire par une personne parlant la langue avant usage** :

| Langue | Expression | Langue | Expression |
| --- | --- | --- | --- |
| en | `100% grass-fed no grain farm` | hu | `gabona nélkül legeltetett` |
| pt | `alimentado a pasto sem cereais` | hr | `bez žitarica ispaša` |
| da | `græsfodret uden korn` | sl | `brez žit paša` |
| sv | `gräsbete utan spannmål` | lt | `be grūdų žole šeriami` |
| fi | `ruoholla ruokittu ilman viljaa` | lv | `bez graudiem zāles barība` |
| et | `rohumaaveis ilma teraviljata` | ro | `hrănit cu iarbă fără cereale` |
| cs | `bez obilí pastva` | bg | `без зърно пасищно` |
| sk | `bez obilia pastva` | el | `χωρίς δημητριακά βοσκή` |

Le maltais, l'irlandais, le catalan, le galicien et le basque sont à compléter avec un locuteur. D'ici là, utiliser l'anglais à Malte et en Irlande, l'espagnol en Espagne.

### 5.4 Un dictionnaire qui apprend

Chaque dimanche, comparer pour chaque expression `uses` et `new_farms`. Après 20 essais sans nouvelle ferme, la désactiver `[PROPOSÉ]`. Garder toujours au moins 2 expressions actives par langue. Proposer de nouvelles expressions à partir des citations vérifiées, avec accord de l'administrateur.

### 5.5 Mesure des moteurs

- **Avant branchement :** tester chaque moteur sur une liste de fermes déjà connues, vérifiées par l'administrateur.
- **Mesure :** `nouvelles fermes documentées ÷ recherches × 100`. « Documentée » : cas A ou B avec une page lue.
- **Chaque mois :** un moteur qui n'apporte rien après 300 recherches est proposé au retrait `[PROPOSÉ pour le seuil]`.
- La note de 5 sur 10 attribuée à la recherche est une estimation. Ce test la remplace.

## 6. Traitement d'un candidat

### 6.1 Déduplication, avant toute lecture

Dans l'ordre : domaine présent dans `suppression_list` (arrêt définitif) ; même site ; même e-mail ; même nom normalisé dans la même commune. Après géocodage : autre ferme à moins de 200 mètres, à signaler.

Une ferme `REJECTED` n'est jamais relue automatiquement. Pour les pages hébergées sur une plateforme partagée, comparer l'adresse complète et laisser `website_domain` vide.

### 6.2 Lecture des pages

1. Respecter `robots.txt`. Se présenter sous un nom de robot avec l'adresse d'une page d'explication, sans adresse personnelle.
2. **Lecture légère** : `httpx` et `selectolax`, sans navigateur.
3. Texte vide ou inférieur à 200 caractères `[PROPOSÉ]` : **Crawl4AI**.
4. Encore en échec : **Firecrawl**, 25 pages par jour au plus.
5. **5 pages au plus par ferme** : accueil, présentation, élevage, alimentation, questions fréquentes.
6. Attendre au moins 5 secondes entre deux pages d'un même site, délai d'abandon de 20 secondes, 5 Mo au plus par page `[PROPOSÉ]`.
7. Refuser les adresses internes ou privées, y compris après redirection, pour empêcher un lien piégé d'atteindre le serveur.
8. Nettoyer le texte, calculer l'empreinte, enregistrer dans `evidence_texts`.
9. Ne jamais contourner une connexion, un captcha ou un blocage.

### 6.3 Géocodage

- Nominatim, **une seule fois par fiche**, résultat gardé définitivement. Jamais pendant un audit.
- Règle officielle pour les programmes planifiés : **4 demandes par minute au plus**. Attendre 20 secondes entre deux demandes, soit 3 par minute, et 20 demandes par jour au plus.
- Nom de programme identifiable, mention d'OpenStreetMap obligatoire.
- Vérifier que le point tombe dans le bon pays et la bonne région, sinon laisser vide et demander à l'administrateur de placer le marqueur.

Géocoder seulement les fermes `PENDING_EMAIL` ou en cas A, pour économiser les 20 demandes.

## 7. Intelligence artificielle

### 7.1 Fournisseurs

| Ordre | Fournisseur | Limites gratuites relevées | Plafonds |
| --- | --- | --- | --- |
| 1 | Gemini 3.1 Flash-Lite | Environ 500 demandes par jour, 15 par minute | 400 par jour, 12 par minute |
| 2 | Groq, `gpt-oss-120b` | 1 000 demandes et 200 000 *tokens* par jour, soit une quarantaine de pages | 800 et 160 000 |
| 3 | OpenRouter, modèles `:free` | 50 demandes par jour, 20 par minute | 40 par jour, 16 par minute |

Un *token* est un petit morceau de mot, l'unité de mesure des IA.

- Un seul module, `llm_client.py`. Fournisseur et modèle dans les réglages, jamais dans le reste du code.
- Température 0, sortie JSON stricte, validation Pydantic, un seul nouvel essai si le format est faux.
- N'envoyer que le texte de la page, sans e-mail, téléphone ni nom de personne quand ils sont repérables.
- Aucune recherche web par l'IA.

### 7.2 Étapes de qualification

1. Première lecture par le premier fournisseur disponible.
2. Vérification mot pour mot de chaque citation (R6).
3. `rules_engine.py` applique `02`, section 2.1.
4. Si le résultat est `A` : seconde lecture par un **modèle différent**, sur la **même empreinte de texte** (R16).
5. Enregistrement de chaque lecture dans `ai_readings`.
6. Accord des deux : publication si autorisée. Désaccord : `REVIEW`.
7. Aucun fournisseur disponible : pause, point de reprise (R10).

La seconde lecture est réservée aux cas A : Groq ne permet qu'une quarantaine de pages par jour, ce qui limite d'autant les publications automatiques.

### 7.3 Score de priorité `[PROPOSÉ]`

Ce score, demandé dans la commande, range la file d'attente. **Il ne décide jamais d'un statut** (R5).

| Élément trouvé | Points |
| --- | --- |
| Exclusion explicite des céréales ou des concentrés | 40 |
| Finition ou vie entière mentionnée | 25 |
| Herbe, foin ou pâturage mentionné | 15 |
| Site propre à la ferme | 10 |
| Adresse e-mail professionnelle publique | 10 |
| **Total maximal** | **100** |

Enregistré dans `priority_score`. Il est calculé par le programme sur des éléments vérifiés, pas estimé par l'IA. Les candidats les plus hauts sont lus et contactés en premier. Aucun score n'est affiché au public.

## 8. E-mails de vérification

### 8.1 Avant le premier envoi

- [ ] Domaine acheté, accès IMAP et SMTP confirmés avec le vendeur (exemple étudié : Infomaniak, 200 envois par 24 heures).
- [ ] SPF, DKIM et DMARC activés sur le domaine : ils prouvent que le message vient bien du projet.
- [ ] Message d'essai envoyé aux adresses de l'administrateur, reçu hors du dossier spam.
- [ ] Modèles relus dans chaque langue utilisée.
- [ ] Points légaux validés (D9).
- [ ] Page « Confidentialité » en ligne.
- [ ] `email_sending_enabled = true`, réglé à la main.

### 8.2 Envoi

1. Sélectionner les fermes (`03`, section 8), puis réserver chaque envoi avec `consume_quota('MAILBOX','EMAILS')` : **10 envois par jour au plus, tous messages confondus**.
2. **Insérer d'abord** la ligne `RESERVED` dans `contact_history`. La base applique R8 et refuse les oppositions.
3. Envoyer par SMTP, puis passer à `SENT`. Erreur certaine avant acceptation : `FAILED`. **Doute sur l'envoi : rester `RESERVED`**, qui bloque tout renvoi pendant 5 ans.
4. Un message à la fois, à une personne, sans pièce jointe ni pixel de suivi. Espacer les envois.
5. Langue de la ferme, avec un modèle fixe et relu. Aucune traduction improvisée. Langue sans modèle relu : attendre.
6. **Jamais de relance** : le silence ne vaut rien (R9).

Le rapport du dimanche et les liens uniques partent de la même boîte. Ils comptent dans les 10 envois : 2 leur sont réservés, il reste donc 8 e-mails de vérification par jour `[PROPOSÉ]`.

### 8.3 Modèle de référence en français `[PROPOSÉ]`

```text
Objet : Question sur l'alimentation de vos animaux [Ref: #EGP-{id}]

Bonjour,

EU Grass Producers est un annuaire gratuit des élevages européens nourris uniquement
à l'herbe et au foin. Nous avons découvert {nom_ferme} sur {adresse_de_la_page}, où
votre adresse e-mail est publiée.

Avant toute publication, pourriez-vous répondre à trois questions, par une phrase chacune ?

1. Vos animaux sont-ils engraissés aux céréales avant leur abattage ?
2. Reçoivent-ils, à un autre moment de leur vie, des céréales, du maïs (ensilage compris),
   du soja ou des aliments concentrés ?
3. Leur alimentation se compose-t-elle uniquement d'herbe, de foin ou d'ensilage d'herbe
   (sel et minéraux acceptés) ?
   Merci de préciser les espèces concernées.

Sans réponse de votre part, rien ne sera publié et nous ne vous relancerons pas.
Votre réponse pourra être citée sur votre fiche, avec sa date.

Vous connaissez d'autres éleveurs 100 % herbe ? Leur nom ou leur site nous aiderait.

Pour ne plus être contacté ou demander l'effacement de vos données, répondez « STOP ».
Origine et utilisation des données : {lien_confidentialite}

{nom_du_responsable}, EU Grass Producers
```

La question 1 est la question centrale : ne pas la reformuler. Le message ne vend rien.

Question centrale dans les 6 langues de départ, traductions à relire :

| Langue | Question |
| --- | --- |
| fr | Vos animaux sont-ils engraissés aux céréales avant leur abattage ? |
| en | Are your animals fattened on grain before slaughter? |
| de | Werden Ihre Tiere vor der Schlachtung mit Getreide gemästet? |
| nl | Worden uw dieren vóór de slacht met granen afgemest? |
| es | ¿Se engorda a sus animales con cereales antes del sacrificio? |
| it | I vostri animali vengono ingrassati con cereali prima della macellazione? |

### 8.4 Réception

1. Relever la boîte par IMAP. Traiter chaque message une seule fois (`reply_message_id`).
2. **Rattacher** par les en-têtes `In-Reply-To` et `References`, puis par `[Ref: #EGP-{id}]`. L'expéditeur diffère de l'adresse contactée : revue humaine.
3. Mettre de côté les réponses automatiques d'absence. Une adresse invalide : `BOUNCED`.
4. **Retirer le message d'origine cité** avant l'analyse : il contient les mots « céréales » et « soja ».
5. Retirer nom, adresse, téléphone et signature, puis classer par l'IA : `CONFIRMED_100_GRASS`, `USES_GRAIN_REJECTED` ou `AMBIGUOUS_NEEDS_HUMAN`.
6. Vérifier la citation mot pour mot dans la réponse, puis appliquer `02`, section 7.3, piège du oui et du non compris.
7. Réponse positive : enregistrer la preuve (`EMAIL_CONFIRMED`, date, citation), renseigner `finishing_protocol`, `last_written_confirmation_at` et `last_verified_at`, puis double lecture et règles.
8. « STOP » ou équivalent : `suppression_list`, puis effacement si demandé. Effet immédiat.
9. Pièce jointe : jamais ouverte par un programme. L'administrateur la contrôle.
10. Recommandation d'autres éleveurs : ajout à la découverte, jamais à la publication.
11. Alerte Google : ajout des liens à la découverte.

### 8.5 Lien unique de l'éleveur (« Magic Link »)

1. Bouton « Vous êtes cet éleveur ? Mettre à jour vos infos ». Le visiteur **ne saisit aucune adresse**.
2. Le Worker insère une ligne `magic_links` et déclenche `03_email_pipeline.yml`. Il affiche toujours la même réponse, que l'adresse existe ou non.
3. Le déclenchement utilise une clé GitHub limitée à ce seul dépôt et aux actions, rangée dans les secrets Cloudflare. **Aucune donnée dans les paramètres**, car l'exécution est publique.
4. Le robot crée le lien, n'enregistre que son empreinte et l'envoie à l'adresse déjà connue.
5. Lien valable **24 heures**, **une seule utilisation**. L'ouverture de la page ne le consomme pas ; l'envoi du formulaire, oui.
6. 2 demandes par fiche et par jour au plus `[PROPOSÉ]`.
7. Hors règle des 5 ans, car l'éleveur le demande (`kind = MAGIC_LINK`).
8. Modifiables directement : horaires, produits, rupture de stock temporaire, logement. Alimentation, finition et adresse e-mail : vérification obligatoire. Le journal note ces changements avec l'auteur `PRODUCER` (réglage `egp.actor` de la transaction).

## 9. Audit quotidien

1. Prendre les 10 fiches `PUBLISHED` les plus anciennes, triées par dernière **tentative** (`03`, section 8).
2. **Échec de lecture** : `record_read_failure`. Un seul échec compté par mois civil, suspension au troisième (R13).
3. **Succès, empreinte identique** : `record_read_success`, renouvellement de `last_confirmed_at`, sans appel à l'IA.
4. **Succès, empreinte différente** : si la citation est toujours présente et qu'aucun mot éliminatoire nouveau n'apparaît, renouveler. Sinon, nouvelle qualification et tableau 8.3 du fichier `02`.
5. Contrôler activité, coordonnées et liens. Une différence de coordonnées est proposée à l'administrateur.
6. Chercher les preuves périmées et appliquer `PROOF_EXPIRED`.
7. Une fiche sans site web garde sa date de confirmation écrite ; `last_verified_at` n'est pas modifié.

**Limite à surveiller.** À 10 fiches par jour, 1 800 fiches demandent 180 jours. Au-delà, passer à `nombre de fiches ÷ 180`, arrondi au-dessus `[PROPOSÉ]` : une page inchangée ne coûte aucun appel à l'IA. Une fiche en échec est aussi retentée après 30 jours, sinon trois mois distincts ne seraient jamais atteints.

## 10. Rapport du dimanche

Envoyé à l'administrateur, en français simple :

1. **À décider** : revues en attente, signalements, ré-évaluations, demandes de suppression avec leur date limite.
2. **Cette semaine** : fermes trouvées, publiées, refusées, suspendues ; régions explorées.
3. **Santé** : quotas, espace de la base, erreurs, robots en retard, dernière sauvegarde.
4. **Test de chaque service** : accès et modèle toujours disponibles, car les offres gratuites changent.
5. **Demandes des visiteurs** : recherches sans résultat, idées regroupées, 3 améliorations proposées au plus.
6. **Dictionnaire** : expressions gardées et abandonnées.
7. **Chaque trimestre** : Observatoire à relire, essai de restauration à faire.

Le robot détecte les spams et les doublons, vérifie les preuves, puis **propose**. Il ne modifie jamais une fiche sur la seule parole d'un visiteur (R15), et n'ajoute aucune fonction de lui-même.

## 11. Robot mensuel des labels

1. Relire chaque cahier des charges et comparer son empreinte.
2. Changement : `grain_policy` repasse à `UNKNOWN` jusqu'à validation par l'administrateur, et les fiches concernées passent en revue.
3. Vérifier que les fermes `STRICT_LABEL_CERTIFIED` figurent toujours sur la liste officielle.
4. Relire les sources, repérer celles qui ont disparu.
5. Produire la mesure des moteurs (section 5.5).

## 12. Publication du site

1. Déclenchée par un robot ou l'administration si une fiche publique ou un compteur a changé.
2. Regrouper les changements : une fabrication par heure au plus. Une suppression de profil passe immédiatement `[PROPOSÉ]`.
3. Exporter depuis le schéma `export` vers un dossier temporaire.
4. Contrôler : aucun statut autre que `PUBLISHED`, aucune chute de plus de 20 %, total de fichiers sous 16 000, soit 80 % des 20 000 acceptés par Cloudflare.
5. Fabriquer avec Astro, tester, envoyer avec `npx wrangler deploy`.
6. Effacer l'export, y compris en cas d'échec.
7. En cas d'échec, l'ancien site reste en ligne.

## 13. Quotas et disjoncteur

### 13.1 Tableau général (R12)

| Service | Limite gratuite | Plafond ou arrêt | Si atteint |
| --- | --- | --- | --- |
| Gemini | Environ 500 demandes par jour | 400 | Groq |
| Groq | 200 000 *tokens* et 1 000 demandes par jour | 160 000 et 800 | OpenRouter |
| OpenRouter `:free` | 50 demandes par jour | 40 | Pause de la qualification |
| Bright Data | 5 000 crédits par mois | 4 000, et 129 par jour | Exa, puis Tavily |
| Exa | Environ 1 400 recherches par mois | 1 120, et 36 par jour | Tavily |
| Tavily | 1 000 crédits par mois | 800, et 25 par jour | Carnet de sources seul |
| Firecrawl | 1 000 pages par mois | 800, et 25 par jour | Page reportée |
| Boîte e-mail | 200 envois par 24 heures | 10 par jour | Lendemain |
| Nominatim | 4 demandes par minute | 3 par minute, 20 par jour | Lendemain |
| Cloudflare Worker | 100 000 appels par jour, 10 ms de calcul par appel | Alerte à 50 000, formulaires d'idées coupés à 80 000 | Pages statiques toujours en ligne |
| Cloudflare, fichiers | 20 000 par version | 16 000 | Fiches fabriquées à la demande |
| Neon, stockage | 1 Go | Alerte 700 Mo, arrêt 800 Mo | Découverte arrêtée |
| Neon, calcul | 100 CU-heures par mois | Alerte 70, arrêt 80 | Découverte arrêtée |
| Neon, trafic | 5 Go par mois | Alerte 3,5 Go, arrêt 4 Go | Publications regroupées |
| GitHub Actions | Gratuit pour un dépôt public | 40 minutes par passage | Reprise au passage suivant |

Turnstile et OpenFreeMap n'annoncent pas de plafond de vérifications ou de vues. OpenFreeMap ne garantit pas sa disponibilité.

### 13.2 Fonctionnement

```text
avant CHAQUE appel :
  si consume_quota(service, unité, quantité) est faux :
      enregistrer le point de reprise
      service de secours gratuit disponible ? -> l'utiliser
      sinon -> arrêter ce travail, code PAUSED_QUOTA, sortie sans erreur
appel
  si réponse 429 ou « quota dépassé » :
      blocked_until = date indiquée par le service, sinon prochaine remise à zéro
      même suite que ci-dessus
```

1. Compter **avant** l'appel : un appel raté consomme aussi.
2. Pour les *tokens*, réserver une estimation haute.
3. Les compteurs journaliers et mensuels changent à minuit UTC. Le service peut avoir un autre horaire : `blocked_until` a toujours le dernier mot.
4. Les limites par minute sont tenues par une attente dans le programme.
5. Un plafond ne se relève que par une migration relue, jamais par un robot. La base refuse un plafond supérieur à 80 % de la limite enregistrée.
6. Trois erreurs de suite d'un service : pause de ce service pendant 6 heures `[PROPOSÉ]`.
7. Aucune bascule payante n'existe dans le code (R11). Un essai automatique vérifie que `ALLOW_PAID_FALLBACKS` vaut `false`.
8. Un modèle local peut servir de secours s'il tient dans GitHub Actions. Ce n'est pas prévu au lancement.

## 14. Services écartés

| Service | Raison relevée en décembre 2026 |
| --- | --- |
| Brevo | Interdit d'écrire à des adresses relevées sur Internet |
| Envoi d'e-mails par Cloudflare | Gratuit seulement vers ses propres adresses |
| Cloudflare Email Worker | Inutile : la boîte du domaine reçoit déjà les réponses |
| Recherche Google dans Gemini | Pas gratuite sur les modèles actuels |
| OpenRouter Web Search | De 0,001 à 0,007 $ par recherche |
| Brave Search | Carte bancaire exigée |
| Google Custom Search | Fermé aux nouveaux clients, arrêt annoncé au 1er janvier 2027 |
| Mistral | Clés gratuites refusées sans crédits prépayés |
| Cerebras | Moyen de paiement exigé |
| GitHub Models | Arrêté le 30 juillet 2026 |
| Cloudflare Access | Paiement demandé selon une source tierce |
| Apify sur Facebook et Instagram | Collecte automatique exclue du projet |

## 15. Réglages et secrets

**Secrets GitHub :** `DATABASE_URL_ROBOT`, `DATABASE_URL_OWNER_DIRECT` (sauvegarde et migrations seulement), `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `BRIGHT_DATA_API_KEY`, `EXA_API_KEY`, `TAVILY_API_KEY`, `FIRECRAWL_API_KEY`, `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `IMAP_HOST`, `IMAP_USER`, `IMAP_PASSWORD`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `HASH_PEPPER`, `BACKUP_PASSPHRASE`, `BACKUP_REPO_TOKEN`, `HEARTBEAT_URL`, `ADMIN_EMAIL`.

**Secrets Cloudflare :** `DATABASE_URL_WORKER`, `TURNSTILE_SECRET_KEY`, `GITHUB_OAUTH_CLIENT_ID`, `GITHUB_OAUTH_CLIENT_SECRET`, `ADMIN_GITHUB_ID`, `SESSION_SECRET`, `GITHUB_DISPATCH_TOKEN`, `HASH_PEPPER`.

**Réglages non secrets :**

```text
ALLOW_PAID_FALLBACKS=false
OPENROUTER_WEB_SEARCH_ENABLED=false
OPENROUTER_MAX_SEARCHES_PER_DAY=0
MAX_PAGES_PER_FARM=5
AUDIT_BATCH_SIZE=10
MAX_EMAILS_PER_DAY=10
MAX_VERIFICATION_EMAILS_PER_DAY=8
```

`auto_publish_enabled` et `email_sending_enabled` sont dans la base (`app_settings`), pour être coupés depuis l'administration. Le fichier `.env` n'entre jamais dans le dépôt ; `.env.example` ne contient que des noms.

## 16. Alarme

- À la fin de chaque passage réussi, `heartbeat.py` appelle un service de surveillance gratuit extérieur à GitHub (D8). Sans nouvelle pendant **une journée**, il écrit à l'administrateur.
- Ne pas envoyer d'information sur les fermes à ce service.
- Une pause volontaire ou un quota atteint n'est pas une panne : le signal est envoyé.

## 17. Tests obligatoires

1. Interrompre `DISCOVERY` au milieu d'un lot, relancer : aucun doublon.
2. Simuler une réponse 429 pour chaque service : bascule gratuite ou pause.
3. Simuler la panne de toutes les IA : aucun statut modifié.
4. Couper l'envoi entre `RESERVED` et `SENT` : aucun second e-mail.
5. Réponse citant le message d'origine : la question n'est pas prise pour la réponse.
6. Lien unique utilisé deux fois, ou après 24 heures : refusé.
7. Lancer deux robots ensemble : un seul écrit.
8. Rechercher adresses e-mail et numéros dans les journaux et le dépôt : aucun.
9. Exécution à blanc complète sur les 2 régions pilotes sans aucune publication ni e-mail.

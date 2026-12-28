# 05. Fonctionnalités du site

Projet : **EU Grass Producers**. Version du 28 décembre 2026. Fichier 5 sur 6.
Les règles R1 à R20, les codes et les marques `[DEMANDE]`, `[PROPOSÉ]`, `[À VÉRIFIER]`, `[À DÉCIDER]` sont définis dans `01_vision_et_principes.md`.

## 1. Principes

1. **Astro 7**, pages fabriquées à l'avance : rapides, gratuites à servir, lisibles par les moteurs de recherche.
2. Filtres, recherche, distances et comparateur fonctionnent **dans le navigateur** du visiteur.
3. Hébergement sur **Cloudflare Workers** : pages statiques gratuites et illimitées ; seuls les formulaires et `/admin` utilisent du calcul, 100 000 appels par jour et 10 millisecondes chacun.
4. Le site est utile **même vide** : méthode, progression, glossaire, formulaires.
5. Seules les fermes `PUBLISHED` apparaissent (R19).
6. Téléphone d'abord, puis grand écran. Contenu lisible sans JavaScript, sauf carte et filtres.
7. Aucun compte visiteur, aucune publicité, aucun cookie de suivi.

## 2. Arborescence du site public

`{l}` est la langue : `fr`, `en`, `de`, `nl`, `es`, `it`, puis les autres.

| Adresse | Page | Indexée |
| --- | --- | --- |
| `/` | Choix de langue, sans redirection forcée ; version `x-default` | Oui |
| `/{l}/` | Accueil vivant | Oui |
| `/{l}/producers/` | Annuaire : carte et liste, filtres | Oui, sans paramètres |
| `/{l}/producers/{slug}/` | Fiche producteur | Oui |
| `/{l}/countries/{code}/` | Page d'un pays | Oui si au moins 1 ferme publiée |
| `/{l}/compare/` | Comparateur | Non |
| `/{l}/methodology/` | Charte et méthodologie | Oui |
| `/{l}/glossary/` | « Comprendre les mots » | Oui |
| `/{l}/observatory/` | Observatoire du 100 % Herbe en Europe | Oui |
| `/{l}/contribute/` | Formulaire à choix, dont « Inscrire ma ferme » | Oui |
| `/{l}/reevaluation/` | Demander une ré-évaluation | Oui |
| `/{l}/farmer/update/` | Mise à jour par lien unique | Non |
| `/{l}/badge/` | Explication du badge | Oui |
| `/{l}/robot/` | Qui est notre robot, comment le bloquer | Oui |
| `/{l}/privacy/` | Confidentialité | Oui |
| `/{l}/legal/` | Mentions légales | Oui |
| `/badges/{slug}.svg` | Image du badge | Non |
| `/data/producers.json`, `/data/stats.json` | Données du navigateur | Non |
| `/admin/*` | Administration | Non |
| `/api/*` | Formulaires | Non |
| `/404` | Page introuvable, avec lien vers l'annuaire | Non |

Les adresses restent en anglais dans toutes les langues `[PROPOSÉ]` : un seul jeu de routes à entretenir. Titres et contenus sont traduits.

## 3. Organisation du code

```text
site/
├── astro.config.mjs
├── public/
│   ├── data/stats.json            compteurs seulement, enregistré dans le dépôt
│   └── robots.txt
├── .data/                         export temporaire, ignoré par Git (R14)
└── src/
    ├── config/site.ts             nom provisoire, adresse, langues actives, fond de carte
    ├── i18n/{l}.json              textes de l'interface
    ├── i18n/codes/{l}.json        traduction des codes : espèces, produits, modes
    ├── content/                   méthodologie, glossaire, textes légaux
    ├── styles/base.css            feuille de style, voir 06
    ├── layouts/BaseLayout.astro
    ├── components/
    │   ├── SeoHead.astro          LanguageSwitcher.astro    ProgressBar.astro
    │   ├── StatCounters.astro     NewProducers.astro        ProducerCard.astro
    │   ├── EvidenceBlock.astro    ValidationBadge.astro     FreshnessBadge.ts
    │   ├── ProducerMap.ts         ProducerList.ts           FilterPanel.ts
    │   ├── NearMe.ts              ViewToggle.ts             CompareTray.ts
    │   └── CompareTable.ts        ContributionForm.astro    IdeaBox.astro
    ├── lib/                       filters.ts  distance.ts  jsonld.ts  urls.ts  freshness.ts
    └── pages/[lang]/...
worker/
└── src/
    ├── index.ts                   routes /api et /admin
    ├── forms.ts   magic.ts   auth.ts   admin/   db.ts   ratelimit.ts
db/
├── migrations/0001_init.sql
└── seed/nuts2_2024.csv
automation/                        voir 04, section 1.2
```

TypeScript simple, sans React ni autre cadre d'interface `[PROPOSÉ]`.

## 4. Données fournies au navigateur

`producers.json` contient, par ferme : `slug`, `farm_name`, `country_code`, `nuts2_code`, `region_name`, `commune`, `lat`, `lng`, `species`, `products`, `farming_modes`, `direct_sale`, `online_order`, `delivery`, `farm_stay`, `farm_stay_types`, `validation_mode`, `label_names`, `last_verified_at`, `last_written_confirmation_at`, `published_at`, `stock_out_until`.

- **Absents volontairement :** e-mail, téléphone, adresse exacte, citations. Ils figurent sur la fiche.
- Textes sous forme de codes, traduits par `i18n/codes/{l}.json`.
- Un seul fichier pour toutes les langues. Objectif : moins de 1 Mo compressé `[PROPOSÉ]`. Au-delà, découper par pays.

`stats.json` : `generated_at`, `published_total`, `by_country`, `by_region`, `by_validation_mode`, `regions_total` (244), `regions_explored`, `analysed_total`. Aucun nom de ferme.

## 5. Accueil vivant

Dans l'ordre :

1. Une phrase : ce qu'est le site, avec la règle d'or.
2. Deux actions : « Trouver un éleveur » et « Autour de moi ».
3. **Compteurs** recalculés à chaque passage : producteurs validés, pays et régions couverts, part de chaque mode de validation.
4. **Barre de progression** : `régions explorées ÷ 244`, avec la mention « explorée ne veut pas dire que toutes les fermes ont été trouvées ».
5. Répartition par pays et région, et **nouveaux arrivants** : les 6 derniers `[PROPOSÉ]`.
6. Résumé de la méthode en trois étapes, avec lien vers la méthodologie.
7. « Proposer un éleveur » et « Inscrire ma ferme », bien visibles.

**Site vide :** afficher `0` et « Exploration en cours », jamais de fausses fiches ni de compteurs simulés (R20).

## 6. Carte interactive : MapLibre

La commande citait Leaflet ; le porteur du projet a confirmé **MapLibre** le 28 décembre 2026. Les fonctions demandées sont toutes conservées.

### 6.1 Affichage

| Élément | Règle |
| --- | --- |
| Bibliothèque | `maplibre-gl`, chargée seulement sur les pages avec carte |
| Fond | OpenFreeMap, sans clé ; style de carte dans `06` |
| Réglage | Adresse du fond dans **une seule ligne** de `config/site.ts` |
| Mentions | OpenFreeMap, OpenMapTiles et **OpenStreetMap**, toujours visibles |
| Départ | Europe entière ; France d'outre-mer, Canaries, Açores et Madère accessibles par raccourcis `[PROPOSÉ]` |
| Panne du fond | Message clair et bascule sur la liste, qui reste complète |
| Plan B | Héberger soi-même le fond, ce qu'OpenFreeMap documente |

### 6.2 Regroupement des marqueurs

Source GeoJSON avec `cluster: true`, `clusterRadius: 50`, `clusterMaxZoom: 12` `[PROPOSÉ]`. Le groupe affiche le nombre de fermes. Un clic zoome. Des fermes au même point s'ouvrent en liste.

### 6.3 Marqueurs par statut

**Carte publique.** Seul `PUBLISHED` est montré. Le marqueur distingue donc le mode de validation :

| Mode | Texte |
| --- | --- |
| `EXPLICIT_WEB_PROOF` | Preuve publiée |
| `EMAIL_CONFIRMED` | Déclaration écrite du producteur |
| `STRICT_LABEL_CERTIFIED` | Certification vérifiée |

Couleurs et formes : `06`, section 3.1. Un contour distinct signale une vérification de plus de 6 mois. La forme et le texte complètent toujours la couleur. Une légende est visible.

**Carte d'administration.** Un marqueur différent pour chaque statut : `CANDIDATE`, `PENDING_EMAIL`, `PUBLISHED`, `REJECTED`, `SUSPENDED`. Couleurs et formes : `06`, section 3.1.

### 6.4 Fenêtre d'un marqueur

Nom, commune, espèces, produits, mode de validation, fraîcheur, lien « Voir la fiche », bouton « Comparer ».

### 6.5 « Autour de moi » et rayon

1. Demander la position **seulement après un clic**.
2. Rayons : **20, 50 ou 100 km**.
3. Distance à vol d'oiseau, formule de Haversine, **calculée sur l'appareil** : `d = 2R × asin(√(sin²(Δφ/2) + cos φ1 × cos φ2 × sin²(Δλ/2)))`, avec `R = 6 371 km`.
4. Trier par distance, afficher le cercle et la distance arrondie au kilomètre, avec « à vol d'oiseau ».
5. **La position ne quitte jamais l'appareil** : ni envoi, ni enregistrement, ni présence dans l'adresse de la page.
6. Position refusée : choisir un point sur la carte, un pays ou une région.
7. Aucun résultat : proposer le rayon supérieur et la ferme la plus proche.

Pas de recherche d'adresse libre au lancement : les 20 demandes Nominatim par jour servent aux fiches.

### 6.6 Carte et liste

Bascule fluide « Carte / Liste » sur téléphone, côte à côte sur grand écran. Moment de chargement de la carte : `06`, section 8. Mêmes filtres, mêmes résultats. Les fermes sans point GPS apparaissent dans la liste avec « position non précisée ».

## 7. Filtres combinés

| Filtre | Valeurs | Paramètre |
| --- | --- | --- |
| Texte | Nom, commune, région | `q` |
| Pays | 27 pays | `country` |
| Région | NUTS 2 du pays choisi | `region` |
| Espèce | `BOVIN`, `OVIN`, `CAPRIN`, `AUTRE_HERBIVORE` | `species` |
| Produit | `VIANDE`, `LAIT`, `FROMAGE`, `AUTRE_PRODUIT` | `product` |
| Mode d'élevage | `PATURAGE_TOUTE_ANNEE`, `PATURAGE_SAISONNIER`, `PATURAGE_TOURNANT`, `PRAIRIE_PERMANENTE` | `mode` |
| Vente directe | Oui | `direct` |
| Commande en ligne | Oui | `online` |
| Livraison | Oui | `delivery` |
| Logement à la ferme | Oui, puis type | `stay` |
| Mode de validation | 3 modes | `validation` |
| Rayon | 20, 50, 100 km | Jamais dans l'adresse |

**Logique :**

- plusieurs choix dans un même filtre : **ou** ; entre filtres : **et** ;
- un filtre « Oui » n'inclut que `YES`, jamais `UNKNOWN` ;
- recherche sans tenir compte des accents ni des majuscules ;
- nombre de résultats mis à jour et annoncé aux lecteurs d'écran ; étiquettes retirables une à une ; « Tout effacer » ;
- filtres dans l'adresse, pour partager une recherche ou revenir en arrière ;
- tri : distance si position connue, sinon vérification la plus récente, ou nom ;
- pagination de 24 fiches `[PROPOSÉ]` ; les 24 premières sont écrites dans la page, sans JavaScript (`06`, section 9).

**Zéro résultat :** proposer d'enlever le dernier filtre, d'élargir la zone ou de proposer un éleveur. Envoyer la recherche de façon **anonyme** vers `search_logs`, sans position, adresse IP ni identifiant. Ne pas envoyer un texte contenant un e-mail ou un numéro.

## 8. Fiche producteur

| Bloc | Contenu |
| --- | --- |
| **En-tête** | Nom, commune, région, pays, espèces, mode de validation, badge de fraîcheur, rupture de stock éventuelle |
| **Pourquoi cette ferme est publiée** | Citations exactes, langue d'origine, lien vers la source, date, label éventuel ; traduction marquée « Traduction automatique » |
| **Élevage** | Espèces, races, régime détaillé, pâturage, modes d'élevage, **finition avant abattage** |
| **Produits et vente** | Produits, vente directe, commande en ligne, livraison, points de vente, horaires |
| **Logement à la ferme** | Oui, non ou non précisé ; type ; lien de réservation |
| **Contact** | Adresse, lien « Voir sur la carte », itinéraire, site, téléphone et e-mail professionnels publics |
| **Traçabilité** | « Dernier audit automatique » et « Dernière confirmation écrite de l'éleveur » |
| **Actions** | Comparer ; « Signaler une erreur / Demander la suppression de ce profil » ; « Vous êtes cet éleveur ? Mettre à jour vos infos » |
| **Aide** | Liens vers la méthodologie et le glossaire |

- Donnée absente : « non précisé ».
- Citations courtes, jamais modifiées.
- Avertissement : « Cette fiche reflète les preuves recueillies par l'annuaire. Ce n'est pas une certification officielle. »
- E-mail et téléphone affichés par un petit script pour limiter l'aspiration automatique, avec un repli lisible sans JavaScript `[PROPOSÉ]`.

### 8.1 Badge de fraîcheur

1. Texte : « Vérifié il y a 12 jours », calculé dans le navigateur, sans refabriquer le site. La date complète reste écrite dans la page.
2. Deux dates distinctes : audit automatique et confirmation écrite.
3. La date ne change que si la source a été **réellement relue avec succès**.
4. Au-delà de **6 mois** : mention « Vérification ancienne », mise en forme dans `06`.

## 9. Comparateur

- **2 à 4 producteurs**, choisis depuis une carte, une liste ou une fiche.
- Choix gardé sur l'appareil et dans l'adresse (`?ids=slug-a,slug-b`).
- Lignes : pays et région, espèces, races, produits, régime, pâturage, modes d'élevage, finition, labels, mode de validation, dates de vérification, vente directe, commande, livraison, logement.
- Option « Afficher seulement les différences ».
- Sur téléphone : première colonne fixe, défilement horizontal.
- « Non précisé » n'est jamais présenté comme un défaut. Aucune note, aucun gagnant.
- Une ferme qui n'est plus publiée est retirée, avec un message neutre.

Les textes longs absents de `producers.json` viennent d'un petit fichier par ferme et par langue seulement si le total reste sous la limite de fichiers ; sinon, le comparateur lit la page de la fiche `[PROPOSÉ]`.

## 10. Méthodologie et charte

1. La règle d'or, la liste des aliments interdits et celle des aliments admis : herbe, foin, ensilage d'herbe, sel et minéraux.
2. Pourquoi « nourri à l'herbe » ou « bio » ne suffit pas.
3. Les trois faits F1, F2 et F3.
4. Les cas A, B et C, avec des exemples **fictifs signalés comme tels**.
5. Les trois modes de validation et ce qu'ils valent.
6. La règle des labels.
7. L'e-mail unique, la règle des 5 ans, le silence qui ne vaut rien.
8. Les audits, la fraîcheur, la validité de 7 ans des preuves, la suspension.
9. Le rôle de l'IA : elle lit, des règles décident, un humain tranche les doutes.
10. Les limites : pas d'audit sur place, pas de garantie juridique, erreurs possibles, comment les signaler.

## 11. Glossaire « Comprendre les mots »

Termes : « nourri à l'herbe », « élevé en plein air », « bio », « ensilage de maïs », « 100 % herbe et foin sans céréales ».

Pour chacun : ce qu'il garantit, ce qu'il permet encore, une **source officielle** avec lien et date de lecture. Pas de source trouvée : terme non publié (R20). Page liée depuis chaque fiche et la méthodologie.

## 12. Observatoire du 100 % Herbe en Europe

- Mise à jour **trimestrielle**, relue par l'administrateur.
- Part conforme : `fermes PUBLISHED ÷ fermes analysées × 100`, par pays. « Analysée » : au moins une page lue et une conclusion enregistrée.
- Toujours afficher : nombre de fermes analysées, date, méthode, et « Ces chiffres ne décrivent pas toutes les fermes d'Europe ».
- **Aucun classement d'un pays sous 30 fermes analysées** : « échantillon insuffisant ».
- Chiffres (CSV) et graphiques (SVG) à télécharger, avec mention de la source. Aucune ferme refusée n'est nommée.

## 13. Formulaires et participation

### 13.1 Formulaire unique

| Choix affiché | `kind` |
| --- | --- |
| Non-respect des critères | `CRITERIA_BREACH` |
| Fermeture | `CLOSED` |
| Correction d'adresse ou de contact | `CORRECTION` |
| Changement d'alimentation | `DIET_CHANGE` |
| Proposer un producteur | `NEW_PRODUCER` |
| Inscrire ma ferme | `REGISTER_MY_FARM` |
| Supprimer un profil | `PROFILE_DELETION` |
| Demander une ré-évaluation | `REEVALUATION` |
| Commentaire ou idée | `IDEA` |

- Une boîte à idées discrète ouvre ce formulaire depuis toutes les pages.
- Message de fin : « Merci. Nous vérifions avant toute modification. »
- Rien n'est publié comme un fait sans vérification (R15). L'historique est conservé.
- Suppression : priorité, 30 jours au plus. Vérifier l'identité du demandeur avec le minimum d'informations.
- Un refus n'est jamais révélé à un tiers : la réponse du formulaire est toujours neutre.

### 13.2 Protection

1. Turnstile, vérifié côté serveur.
2. Champ piège invisible.
3. Limite : 5 envois par heure et par visiteur `[PROPOSÉ]`, au moyen d'une empreinte renouvelée chaque jour, jamais de l'adresse IP en clair.
4. Doublons repérés par `content_hash`.
5. Longueurs limitées, liens `http` et `https` seulement, texte toujours affiché comme du texte.
6. Pas de pièce jointe : lien, ou envoi à la boîte du projet.

### 13.3 Routes du Worker

| Route | Rôle |
| --- | --- |
| `POST /api/feedback` | Formulaire unique |
| `POST /api/search-log` | Recherche sans résultat |
| `POST /api/magic/request` | Demande de lien unique, avec `slug` seulement |
| `POST /api/magic/submit` | Modifications de l'éleveur |
| `GET /admin/login`, `/admin/callback` | Connexion GitHub |
| `/admin/api/*` | Actions d'administration |

Ne jamais faire tourner l'IA ni la lecture de sites dans le Worker : 10 millisecondes de calcul par appel.

### 13.4 Mise à jour par l'éleveur

Règles dans `04`, section 8.5. L'adresse e-mail complète n'est jamais montrée au visiteur. Le code du lien est lu depuis la partie de l'adresse située après `#`, qui n'est pas envoyée au serveur ni aux sites externes `[PROPOSÉ]`.

## 14. Badge « Verified 100% Grass-Fed — Zero Grain »

1. Une image SVG par ferme, servie par le site et liée à la fiche. L'éleveur copie un petit code HTML.
2. Proposé uniquement aux fiches `PUBLISHED`. **Facultatif** : il ne conditionne jamais la publication.
3. Ferme `SUSPENDED` : la même image devient « Vérification suspendue », sans action de l'éleveur. Profil effacé : image neutre.
4. Phrase voisine obligatoire : « Ce badge reflète les preuves recueillies par l'annuaire. Ce n'est pas une certification officielle. »
5. Lien visible et sobre, sans mots-clés cachés. Google peut classer comme spam les liens diffusés par des widgets : ajouter `rel="nofollow"` `[PROPOSÉ]` et ne promettre aucun gain de référencement.
6. Image gardée en mémoire 24 heures au plus.

```html
<a href="https://{domaine}/en/producers/{slug}/" rel="nofollow">
  <img src="https://{domaine}/badges/{slug}.svg" width="180" height="60"
       alt="Verified 100% Grass-Fed — Zero Grain, EU Grass Producers">
</a>
<small>Reflects evidence collected by the directory. Not an official certification.</small>
```

## 15. Langues

| Étape | Langues |
| --- | --- |
| Lancement | `fr`, `en`, `de`, `nl`, `es`, `it` |
| Ensuite | Les 24 langues officielles de l'UE : ajout de `bg`, `cs`, `da`, `el`, `et`, `fi`, `ga`, `hr`, `hu`, `lt`, `lv`, `mt`, `pl`, `pt`, `ro`, `sk`, `sl`, `sv` |

1. Textes écrits en français, traduits par l'IA, enregistrés dans le dépôt, **relus une fois par langue**.
2. Faits des fiches sous forme de codes : traduction par dictionnaire, sans IA.
3. Citations toujours dans leur langue d'origine, avec traduction marquée comme automatique.
4. Fabrication refusée si une clé de traduction manque dans une langue active.
5. Changer de langue conserve la page et les filtres.
6. Dates, nombres et noms de pays au format local (`Intl`).
7. Une langue s'ouvre entièrement ou pas du tout. Les 27 pays sont présents dès le départ dans les filtres, quelle que soit la langue.

**Nombre de pages.** Cloudflare accepte 20 000 fichiers : environ 3 000 fiches en 6 langues, mais seulement environ 800 en 24 langues. À **16 000 fichiers** (80 %), passer les fiches en fabrication à la demande, ce qu'Astro permet page par page. Décider de ce passage **avant** d'ouvrir les 24 langues. Les fiches à la demande consomment alors les 100 000 appels par jour : les garder en mémoire cache.

## 16. Référencement (SEO)

### 16.1 Balises de chaque page

- `title` unique, environ 60 caractères : `{Ferme} : {espèces} 100 % herbe, {région}`.
- `meta description` factuelle, environ 155 caractères.
- `link rel="canonical"` vers la page elle-même, sans filtres.
- `html lang`, Open Graph (`og:title`, `og:description`, `og:locale`, `og:image`).
- Un seul `h1`, titres dans l'ordre.
- `noindex` sur les pages marquées « Non » en section 2. Une page `noindex` doit rester lisible par les robots : ne pas la bloquer dans `robots.txt`. `/admin` et `/api` sont protégés par la connexion, pas par `robots.txt`.

### 16.2 hreflang

1. Générées automatiquement : toutes les versions de la page, **elle-même comprise**, plus `x-default`.
2. Codes de langue seuls (`fr`, `de`, `nl`). Ajouter un pays seulement si le texte diffère vraiment.
3. Au lancement, dans la page. **Au-delà de 6 langues, dans le sitemap uniquement** `[PROPOSÉ pour le seuil]`.
4. Liens réciproques contrôlés automatiquement.

```html
<link rel="alternate" hreflang="fr" href="https://{domaine}/fr/producers/{slug}/">
<link rel="alternate" hreflang="de" href="https://{domaine}/de/producers/{slug}/">
<link rel="alternate" hreflang="x-default" href="https://{domaine}/en/producers/{slug}/">
```

### 16.3 Sitemap et robots.txt

- `@astrojs/sitemap` : index et fichiers découpés, pages indexables seulement, `lastmod` correspondant au vrai changement de contenu.
- `robots.txt` indique l'adresse du sitemap.
- Ferme retirée : adresse en `404` ou `410`, sans redirection vers l'accueil. Ne pas y afficher le nom de la ferme.

### 16.4 Données structurées JSON-LD

| Page | Types |
| --- | --- |
| Accueil | `WebSite`, `Organization` |
| Annuaire, pays | `CollectionPage`, `ItemList` |
| Fiche | `LocalBusiness`, `BreadcrumbList` |
| Glossaire | `DefinedTermSet`, `DefinedTerm` |
| Observatoire | `Dataset` |

```json
{
  "@context": "https://schema.org",
  "@type": "LocalBusiness",
  "@id": "https://{domaine}/fr/producers/{slug}/#farm",
  "name": "{farm_name}",
  "url": "{website_url}",
  "telephone": "{public_phone}",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "{address}",
    "postalCode": "{postal_code}",
    "addressLocality": "{commune}",
    "addressCountry": "{country_code}"
  },
  "geo": {"@type": "GeoCoordinates", "latitude": 0, "longitude": 0},
  "mainEntityOfPage": "https://{domaine}/fr/producers/{slug}/"
}
```

Les valeurs entre accolades et les coordonnées `0` sont à remplacer. **Supprimer tout champ sans valeur** (R20). Le contenu doit correspondre à ce que la page affiche. Interdits : `Review`, `AggregateRating`, prix inventés, ou toute mention de certification officielle. Neutraliser `</script>` dans les textes insérés.

## 17. Administration (`/admin`)

**Accès :** connexion GitHub ; **un seul identifiant numérique de compte accepté** (`ADMIN_GITHUB_ID`), contrôlé à chaque requête. Session de 12 heures `[PROPOSÉ]`, cookie `HttpOnly`, `Secure`, `SameSite=Lax`, paramètre `state` vérifié, jeton anti-CSRF sur chaque action.

| Écran | Actions |
| --- | --- |
| Cas ambigus | Voir textes, citations et lectures des IA côte à côte ; publier, passer en e-mail, refuser |
| Signalements et ré-évaluations | Accepter, refuser, spam, doublon ; suppressions en tête avec date limite |
| Labels | Lire l'extrait, fixer `grain_policy`, approuver |
| Sources | Ajouter, approuver, désactiver |
| Repérage | Coller un nom ou une adresse de ferme à explorer |
| Robots | Pause, reprise, dernier passage, lancement manuel |
| Quotas | Consommation, plafond, remise à zéro |
| Carte | Toutes les fermes par statut, déplacement d'un marqueur |
| Interrupteurs | Publication automatique et envoi d'e-mails, avec confirmation |
| Journal | `audit_logs` d'une ferme |

- Chaque décision demande une raison et passe par `change_status` avec `ADMIN` (R18).
- Les conditions de preuve P1 à P6 restent obligatoires, même pour l'administrateur.
- Secours : la console Neon permet de voir et corriger les tables. Toute correction de statut y passe aussi par `change_status`.

## 18. Pages légales

- **Mentions légales :** responsable du site, contact, hébergeur.
- **Confidentialité :** données traitées, origine, but, durée, services utilisés (hébergeur, base, IA, e-mail), droits, correction, suppression sous 30 jours.
- Mention d'OpenStreetMap et de sa licence.
- Contenus exacts à faire valider (D9). Avant validation : pas de mise en service des e-mails.

## 19. Qualité

| Sujet | Exigence `[PROPOSÉ]` |
| --- | --- |
| Accessibilité | WCAG 2.2 niveau AA : clavier, contraste, textes de remplacement ; la liste remplace entièrement la carte |
| Vitesse | Budget et objectifs de `06`, section 8 |
| Sécurité | HTTPS, politique CSP, `X-Content-Type-Options`, `Referrer-Policy: strict-origin-when-cross-origin` |
| Mise en page | De 320 pixels de large au grand écran, sans défilement horizontal hors comparateur |
| Style | `06_design.md`, seule source |

## 20. Critères d'acceptation

1. Le site fonctionne avec 0 ferme, dans les 6 langues.
2. Aucune ferme non `PUBLISHED` dans les pages, fichiers JSON, sitemap ou code source.
3. Chaque fiche affiche au moins une citation, un lien ou la mention « réponse écrite », et une date.
4. Les filtres combinés donnent le même résultat en carte et en liste.
5. « Autour de moi » n'envoie la position à personne : vérifié dans les échanges réseau.
6. `producers.json` ne contient ni e-mail ni téléphone.
7. Le badge d'une ferme suspendue change sans action de l'éleveur.
8. hreflang réciproques, sitemap et JSON-LD valides.
9. `/admin` refuse tout autre compte GitHub.
10. Le site reste consultable quand la base est arrêtée.
11. Formulaires refusés sans Turnstile valide.
12. Un essai avec 3 000 fermes fictives, en local seulement, confirme le nombre de fichiers et la vitesse.

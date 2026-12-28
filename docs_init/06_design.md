# 06. Design

Projet : **EU Grass Producers**. Version du 29 décembre 2026. Fichier 6 sur 6.
Les règles R1 à R20, les codes et les marques `[DEMANDE]`, `[PROPOSÉ]`, `[À VÉRIFIER]` sont définis dans `01_vision_et_principes.md`.

**Ce fichier est la seule source du style.** Aucune couleur, police, taille ni marge n'est définie ailleurs. Les autres fichiers disent *quoi* afficher, celui-ci dit *comment*.

## 1. Origine et adaptation

Le style vient du fichier `DESIGN-oracle.md` fourni par le porteur du projet `[DEMANDE]` : une analyse du site d'Oracle. On garde son langage visuel, pas l'identité de cette entreprise.

### 1.1 Ce qui est conservé

- L'échelle de neutres chauds, du blanc au presque noir, qui structure les pages.
- Des bandes pleine largeur, à angles droits, avec 48 px de marge verticale.
- Un seul anthracite chaud pour les actions, avec des boutons à coins de 4 px.
- De grands titres en Georgia, graisse normale, et des sous-titres très gras.
- Un unique filet doré de 40 × 4 px sous le titre principal.
- Des bandes sarcelle ou vert forêt, rares et entières.
- Aucune ombre, aucun dégradé, aucun espacement de lettres.

### 1.2 Ce qui change, et pourquoi

| Dans l'original | Ici | Raison |
| --- | --- | --- |
| Nom, logo et rouge `#c74634` d'Oracle | Supprimés. Nom du site en Georgia, vert forêt | Marque d'une autre entreprise |
| Police Oracle Sans | Polices déjà présentes sur l'appareil | Police propriétaire ; aucun téléchargement |
| Graisses 350 et 800 | 400 et 700 | Absentes de la plupart des polices d'appareil |
| Deux familles de titres | Georgia seule pour les grands titres | Un seul type de site |
| Boutons de 37 px | 44 px au moins | Faciles à toucher au doigt |
| Liens sans soulignement | Soulignés dans les textes | Repérables sans percevoir la couleur |
| Bordure de champ `#d4cfca` (contraste 1,55) | `#8a827b` (3,29 au moins sur les fonds neutres) | Seuil de 3 pour un champ |
| Contour de sélection unique `#227e9e` | Blanc sur fond sombre | Contraste de 1,81 seulement sur le vert |
| Erreur `#d63b25` (4,06 sur fond chaud) | `#b3301d` (5,45) | Seuil de 4,5 pour un texte |
| Textes de 12 px | 14 px au moins | Lisibilité |
| Largeur de 1 744 px | 1 280 px, textes à 68 caractères par ligne | Lecture plus facile |
| Rayons de 8, 12 et 15 px | 8 px pour toutes les cartes | L'original interdit lui-même le mélange |
| Photos et motifs dans l'en-tête | Aucun | Poids, vitesse, et pas de fausse photo de ferme (R20) |
| Barre secondaire fixe à l'écran | Non reprise | Place perdue sur téléphone |
| Tarifs, panier, vidéo, colonnes de contact | Non repris | Sans usage ici |

## 2. Principes

1. **Le texte d'abord.** Le plus grand élément du premier écran est un titre, jamais une image.
2. **La vitesse est une règle de design.** Un effet qui dépasse le budget de la section 8 est refusé.
3. **La couleur vive n'est pas un décor.** Elle existe en bande entière, ou pour porter une information : mode de validation, fraîcheur, erreur.
4. **Jamais la couleur seule** : toujours une forme et un texte.
5. **Une page = un `h1`, une action principale, un filet doré.**

## 3. Couleurs

| Variable | Valeur | Usage |
| --- | --- | --- |
| `--canvas` | `#ffffff` | En-tête, pied de page, cartes |
| `--canvas-soft` | `#fbf9f8` | Bande claire |
| `--canvas-tint` | `#f5f4f2` | Bande secondaire, en-tête de tableau |
| `--canvas-warm` | `#f1efed` | Bande du titre principal |
| `--hairline` | `#e4e1dd` | Bord décoratif des cartes |
| `--divider` | `#e9e7e4` | Séparateurs |
| `--field-border` | `#8a827b` | Bord des champs |
| `--ink` | `#161513` | Tous les textes |
| `--ink-muted` | `#5c5650` | Textes secondaires |
| `--ink-deep` | `#211e1c` | Bande sombre |
| `--primary` | `#312d2a` | Boutons principaux |
| `--primary-pressed` | `#47423e` | Bouton survolé ou pressé |
| `--link` | `#006b8f` | Liens |
| `--focus` | `#227e9e` | Contour au clavier, fonds clairs |
| `--error` | `#b3301d` | Erreurs |
| `--gold` | `#f0cc71` | Filet doré seulement, jamais un texte sur fond clair |
| `--band-teal` | `#d6e5e5` | Bande courte |
| `--band-forest` | `#33553c` | Bande forte, nom du site |

### 3.1 Couleurs qui portent une information

| Sens | Couleur | Forme |
| --- | --- | --- |
| `EXPLICIT_WEB_PROOF` | `#33553c` vert forêt | Rond |
| `EMAIL_CONFIRMED` | `#006b8f` bleu sarcelle | Carré |
| `STRICT_LABEL_CERTIFIED` | `#6b4a8f` violet | Losange |
| Vérification de plus de 6 mois | `#8a5300` ambre foncé | Contour, avec le texte « Vérification ancienne » |

**Administration seulement :**

| Statut | Couleur | Forme |
| --- | --- | --- |
| `CANDIDATE` | `#5c5650` gris chaud | Rond vide |
| `PENDING_EMAIL` | `#8a5300` ambre foncé | Triangle |
| `PUBLISHED` | `#33553c` vert forêt | Rond plein |
| `REJECTED` | `#b3301d` rouge | Croix |
| `SUSPENDED` | `#161513` presque noir | Carré |

Contrastes calculés : tous les textes et couleurs d'information de ce fichier dépassent 4,5 sur les quatre fonds neutres et sur la bande sarcelle. Sur `--band-forest` et `--ink-deep`, le texte est toujours blanc (8,38 et 16,57).

## 4. Typographie

- **Titres :** `Georgia, "Noto Serif", "Times New Roman", serif`. Android n'a pas Georgia et affiche sa propre police à empattements : c'est accepté.
- **Reste :** `system-ui, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`.
- **Aucune police téléchargée**, ni Google Fonts, ni fichier hébergé. Les alphabets grec et cyrillique sont ainsi couverts par l'appareil.

| Rôle | Taille | Graisse | Interligne | Balise |
| --- | --- | --- | --- | --- |
| Titre de page | 32 à 56 px selon l'écran | 400, Georgia | 1,2 | `h1` |
| Titre de section | 28 à 40 px | 400, Georgia | 1,2 | `h2` |
| Sous-titre, nom de ferme en liste | 20 px | 700 | 1,3 | `h3` |
| Chapeau | 18 à 24 px | 400 | 1,4 | `p` |
| Texte | 16 px | 400 | 1,5 | `p` |
| Libellé, bouton | 16 px | 600 | 1,3 | |
| Mention | 14 px | 400 | 1,5 | |

La balise suit le sens, pas l'apparence. Espacement des lettres nul. Pas de titre tout en majuscules.

## 5. Espaces, formes, largeurs

- Espaces : 4, 8, 12, 16, 24, 32, 48 et 72 px.
- Bandes : 48 px en haut et en bas, 32 px sur téléphone.
- Marges latérales : 16 px sur téléphone, 32 px sur tablette, 72 px sur grand écran.
- Rayons : 0 pour les bandes, 4 px pour les boutons, 6 px pour les champs, 8 px pour les cartes.
- Profondeur : un niveau de neutre ou un bord de 1 px. **Aucune ombre.**
- Grilles : 1 colonne, puis 2 à partir de 640 px, puis 3 à partir de 1 000 px.

## 6. Feuille de style de base

À enregistrer dans `site/src/styles/base.css`. Elle est insérée directement dans chaque page (`build.inlineStylesheets: 'always'` dans Astro) : aucun fichier de style ne retarde l'affichage.

```css
:root {
  color-scheme: light;
  --canvas: #ffffff; --canvas-soft: #fbf9f8; --canvas-tint: #f5f4f2; --canvas-warm: #f1efed;
  --hairline: #e4e1dd; --divider: #e9e7e4; --field-border: #8a827b;
  --ink: #161513; --ink-muted: #5c5650; --ink-deep: #211e1c;
  --primary: #312d2a; --primary-pressed: #47423e;
  --link: #006b8f; --focus: #227e9e; --error: #b3301d;
  --gold: #f0cc71; --band-teal: #d6e5e5; --band-forest: #33553c;
  --proof-web: #33553c; --proof-email: #006b8f; --proof-label: #6b4a8f; --stale: #8a5300;
  --serif: Georgia, "Noto Serif", "Times New Roman", serif;
  --sans: system-ui, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --gutter: 16px;
}
@media (min-width: 640px) { :root { --gutter: 32px; } }
@media (min-width: 1200px) { :root { --gutter: 72px; } }

*, *::before, *::after { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; scroll-padding-top: 16px; }
body { margin: 0; background: var(--canvas); color: var(--ink); font: 400 16px/1.5 var(--sans); overflow-wrap: break-word; }
h1, h2 { font-family: var(--serif); font-weight: 400; line-height: 1.2; margin: 0 0 18px; text-wrap: balance; }
h1 { font-size: clamp(2rem, 1.4rem + 2.6vw, 3.5rem); }
h2 { font-size: clamp(1.75rem, 1.4rem + 1.4vw, 2.5rem); }
h3 { font-size: 1.25rem; font-weight: 700; line-height: 1.3; margin: 0 0 8px; }
p, ul, ol, dl, blockquote { margin: 0 0 16px; }
p, li, blockquote { max-width: 68ch; }
img, svg { max-width: 100%; height: auto; }
a { color: var(--link); text-underline-offset: 0.15em; }
a:hover { text-decoration-thickness: 2px; }
:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }

.wrap { max-width: calc(1280px + 2 * var(--gutter)); margin-inline: auto; padding-inline: var(--gutter); }
.skip { position: absolute; left: -9999px; }
.skip:focus { left: 8px; top: 8px; z-index: 2; background: var(--canvas); padding: 12px; }

.masthead { border-bottom: 1px solid var(--hairline); }
.masthead .wrap { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 24px; min-height: 72px; }
.wordmark { font: 700 1.375rem/1.2 var(--serif); color: var(--band-forest); text-decoration: none; margin-inline-end: auto; }
.masthead nav { display: flex; flex-wrap: wrap; gap: 0 20px; }
.masthead a { display: inline-flex; align-items: center; min-height: 44px; }
.masthead nav a { color: var(--ink); text-decoration: none; }
.masthead nav a:hover, .masthead nav a[aria-current] { text-decoration: underline; text-decoration-thickness: 2px; }

.band { padding-block: 32px; }
@media (min-width: 640px) { .band { padding-block: 48px; } }
.band-soft { background: var(--canvas-soft); }
.band-tint { background: var(--canvas-tint); }
.band-warm { background: var(--canvas-warm); }
.band-teal { background: var(--band-teal); }
.band-forest { background: var(--band-forest); }
.band-forest, .band-forest a { color: #ffffff; }
.band-forest :focus-visible { outline-color: #ffffff; }
.rule::after { content: ""; display: block; width: 40px; height: 4px; margin-top: 18px; background: var(--gold); }
.lead { font-size: clamp(1.125rem, 1rem + 0.6vw, 1.5rem); line-height: 1.4; }
.note { font-size: 0.875rem; color: var(--ink-muted); }

.actions { display: flex; flex-wrap: wrap; gap: 12px; }
.btn { display: inline-flex; align-items: center; justify-content: center; min-height: 44px; padding: 10px 16px;
  border: 1px solid var(--primary); border-radius: 4px; background: var(--primary); color: #ffffff;
  font: 600 1rem/1.3 var(--sans); text-decoration: none; cursor: pointer; }
.btn:hover, .btn:active { background: var(--primary-pressed); }
.btn-secondary { background: transparent; color: var(--ink); border-color: var(--ink); }
.btn-secondary:hover, .btn-secondary:active { background: rgb(22 21 19 / 8%); }
.band-forest .btn { background: #ffffff; border-color: #ffffff; color: var(--ink); }

label { display: block; font-weight: 600; margin-bottom: 4px; }
input, select, textarea { width: 100%; min-height: 46px; padding: 10px 14px; border: 1px solid var(--field-border);
  border-radius: 6px; background: var(--canvas); color: var(--ink); font: inherit; }
input[type="checkbox"], input[type="radio"] { width: 24px; min-height: 24px; height: 24px; accent-color: var(--primary); }
.error { color: var(--error); font-weight: 600; }

.grid { display: grid; gap: 24px; grid-template-columns: minmax(0, 1fr); list-style: none; padding: 0; margin: 0; }
@media (min-width: 640px) { .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (min-width: 1000px) { .grid { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 32px; } }
.card { background: var(--canvas); border: 1px solid var(--hairline); border-radius: 8px; padding: 24px; max-width: none; }
.card h3 a { color: var(--ink); display: inline-block; padding-block: 2px; }
.card > :last-child { margin-bottom: 0; }
.stat { display: block; font: 400 2.5rem/1.2 var(--serif); font-variant-numeric: tabular-nums; }

.proof { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; }
.proof::before { content: ""; flex: none; width: 12px; height: 12px; background: currentColor; }
.proof-web { color: var(--proof-web); }
.proof-web::before { border-radius: 50%; }
.proof-email { color: var(--proof-email); }
.proof-label { color: var(--proof-label); }
.proof-label::before { transform: rotate(45deg); }
.stale { display: inline-block; color: var(--stale); border: 2px solid currentColor; border-radius: 4px; padding: 2px 8px; font-weight: 600; }

blockquote { padding: 16px 24px; background: var(--canvas-warm); border-radius: 8px; font: 400 1.125rem/1.5 var(--serif); }
.band-warm blockquote { background: var(--canvas); }
.facts { display: grid; grid-template-columns: minmax(0, 1fr); gap: 0 32px; margin: 0; }
.facts dt { font-weight: 700; padding-top: 12px; border-top: 1px solid var(--divider); }
.facts dd { margin: 0; padding-bottom: 12px; }
@media (min-width: 640px) { .facts { grid-template-columns: 14rem minmax(0, 1fr); } .facts dd { padding-top: 12px; border-top: 1px solid var(--divider); } }

.table-scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; }
th { background: var(--canvas-tint); text-align: start; }
th, td { padding: 12px 16px; border-bottom: 1px solid var(--hairline); vertical-align: top; }
.map-frame { height: min(70vh, 560px); border: 1px solid var(--hairline); border-radius: 8px; overflow: hidden; background: var(--canvas-tint);
  display: grid; place-content: center; justify-items: center; gap: 12px; padding: 24px; text-align: center; }
.progress { height: 16px; border: 1px solid var(--field-border); border-radius: 4px; background: var(--canvas); overflow: hidden; }
.progress > span { display: block; height: 100%; background: var(--band-forest); }

.footer { border-top: 1px solid var(--hairline); padding-block: 24px; font-size: 0.875rem; }
.footer a { display: inline-flex; align-items: center; min-height: 44px; margin-inline-end: 20px; color: var(--ink); }

@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; scroll-behavior: auto !important; } }
@media (forced-colors: active) { .proof::before, .progress > span { forced-color-adjust: none; } }
@media print { .masthead nav, .footer, .actions, .map-frame { display: none; } }
```

La politique CSP du site (`05`, section 19) autorise ce style inséré par son empreinte, pas par une ouverture générale.

Pas de Tailwind ni de bibliothèque de composants : cette feuille suffit. Un composant peut ajouter quelques lignes avec les variables ci-dessus, jamais une nouvelle couleur.

## 7. Application aux pages

### 7.1 Correspondance

| Original | Ici |
| --- | --- |
| `hero-band` et filet doré | Titre de l'accueil et des pages principales : `.band-warm`, `h1.rule` |
| `stat-panel` | Compteurs : `.stat` |
| `product-card` | Carte d'une ferme : `.card` |
| `section-band-teal` | Progression de l'exploration |
| `section-band-forest` | « Vous êtes éleveur ? » |
| `ex-data-table-cell` | Comparateur, Observatoire |
| `ex-empty-state-card` | Annuaire vide, zéro résultat |
| `ex-auth-form-card` | Formulaires |
| `product-subnav` | Non repris |

### 7.2 Enchaînement des bandes

| Page | Bandes, de haut en bas |
| --- | --- |
| Accueil | Chaud : titre et 2 actions. Blanc : compteurs. Sarcelle : progression. Blanc cassé : nouveaux arrivants. Blanc : méthode. Vert : éleveurs |
| Annuaire | Chaud : titre court. Blanc : filtres, puis liste et carte |
| Fiche | Chaud : nom et preuve. Blanc : pourquoi elle est publiée. Blanc cassé : élevage. Blanc : vente et contact. Sarcelle : mise à jour et signalement |
| Méthodologie, glossaire | Chaud : titre. Blanc : texte sur une colonne |

Au plus une bande verte et une bande sarcelle par page.

### 7.3 Composants propres à l'annuaire

- **Carte d'une ferme :** nom en `h3` avec lien, commune et pays, espèces et produits, mode de validation, fraîcheur. Pas de photo ni d'image de remplacement.
- **Preuve :** citation dans `blockquote` avec son attribut `lang`, puis source et date juste dessous.
- **Fraîcheur :** texte simple si récent, `.stale` au-delà de 6 mois.
- **Filtres :** ouverts à gauche sur grand écran ; dans un `<details>` sur téléphone. Étiquettes retirables sous le champ.
- **Carte :** cadre `.map-frame` de taille fixe. Fond **Positron** d'OpenFreeMap, neutre, assorti au style : `https://tiles.openfreemap.org/styles/positron`. Groupes de marqueurs en `--primary`, chiffre blanc.
- **Comparateur :** tableau dans `.table-scroll`, première colonne fixe.
- **Badge des éleveurs :** SVG de 180 × 60, fond blanc, bord `--band-forest`, texte `--ink`. État suspendu : bord `--ink-muted`.
- **Fenêtre de dialogue :** à éviter ; sinon élément `<dialog>`, bord de 1 px, sans ombre.
- **Icônes :** SVG dans la page, trait simple, toujours avec un texte. Pas de police d'icônes.
- **Mode sombre :** non prévu au lancement.

## 8. Budget de vitesse

Poids **compressés**, contrôlés à chaque publication. Un dépassement bloque la mise en ligne.

| Élément | Maximum |
| --- | --- |
| Style, inséré dans la page | 6 Ko |
| Page complète, style compris (hors annuaire) | 40 Ko |
| Première page de l'annuaire | 60 Ko |
| JavaScript hors carte | 15 Ko sur l'annuaire, 5 Ko ailleurs |
| Polices | **0** |
| Images du premier écran | **0** |
| Services extérieurs au premier affichage | **0** |

Objectifs sur téléphone, plus stricts que les seuils « bons » de Google (2,5 s, 200 ms, 0,1) :

| Mesure | Sens | Objectif |
| --- | --- | --- |
| LCP | Temps d'affichage du plus grand élément | 1,8 seconde au plus |
| INP | Délai de réponse à un geste | 150 millisecondes au plus |
| CLS | Éléments qui bougent pendant le chargement | 0,05 au plus |

**La carte est l'élément le plus lourd.** MapLibre 6.23.1 pèse environ **425 Ko compressés**, soit 270 Ko de programme, 144 Ko de calcul en arrière-plan et 10 Ko de style, sans compter les images de carte. Règles :

1. Jamais chargée sur l'accueil ni sur une fiche. À la place : un lien « Voir sur la carte ».
2. Annuaire sur téléphone : la **liste** s'affiche d'abord, la carte se charge à l'appui sur « Carte ».
3. Annuaire sur grand écran : cadre réservé, carte chargée après l'affichage du texte, quand le navigateur est au repos.
4. Connexion lente ou économie de données : bouton « Afficher la carte ».
5. La taille du cadre ne change jamais.

`producers.json` se charge au premier usage d'un filtre ou de la carte, pas avant. Turnstile se charge seulement quand le visiteur commence un formulaire.

## 9. Le SEO dans le design

1. **Tout le contenu utile est dans le HTML** : textes, preuves, liens. Rien d'important n'attend JavaScript.
2. **Annuaire :** les 24 premières fermes sont écrites dans la page. Les pages de pays listent **toutes** leurs fermes avec de vrais liens, réparties sur plusieurs pages numérotées si besoin. Chaque fiche est ainsi à 3 clics au plus de l'accueil.
3. Un seul `h1`, puis `h2` et `h3` dans l'ordre. Balises `header`, `nav`, `main`, `article`, `footer`.
4. **Fil d'Ariane visible** : Accueil, pays, région, ferme. Il correspond au `BreadcrumbList`.
5. Liens explicites : « Voir la fiche de {ferme} », jamais « cliquez ici ».
6. Fiche : lien vers son pays, les fermes proches, la méthodologie et le glossaire.
7. Premier écran : le nom de la ferme, l'espèce, le lieu et la preuve, en texte.
8. Le contenu d'un `<details>` reste présent dans la page.
9. Mêmes contenus sur téléphone et grand écran.
10. Image de partage (`og:image`) : une seule image commune par langue, 1 200 × 630, moins de 100 Ko. Elle n'est pas chargée par la page.

Un design rapide et clair aide le référencement ; il ne garantit aucune position. Le contenu et les preuves comptent davantage.

## 10. Accessibilité

- Niveau WCAG 2.2 AA. Zones à toucher de 44 px au moins, hors liens dans une phrase.
- Tout s'utilise au clavier, contour toujours visible, lien d'évitement `.skip` en premier.
- Texte agrandi à 200 % sans perte, page utilisable à 320 px de large.
- Mots longs, allemands ou finnois : `lang` correct et `hyphens: auto` sur les titres si nécessaire.
- Résultats de filtre annoncés avec `aria-live="polite"`.
- La liste donne les mêmes informations que la carte.

## 11. À faire et à éviter

| À faire | À éviter |
| --- | --- |
| Alterner les neutres pour séparer les sections | Ajouter une ombre, un dégradé ou une nouvelle teinte |
| Un bouton anthracite par zone, un second au contour | Un bouton de couleur vive |
| Bandes à angles droits | Arrondir une bande, l'en-tête ou le pied de page |
| Un filet doré par page | Répéter le filet ou le colorer autrement |
| Laisser vide ce qui est inconnu : « non précisé » | Photos d'illustration présentées comme une vraie ferme |
| Vert forêt pour l'identité du site | Couleurs, étoiles ou drapeau évoquant l'UE |
| | Tout élément rappelant Oracle : nom, logo, rouge, police |

## 12. Contrôles automatiques

1. Contrastes et accessibilité avec `axe-core` sur chaque type de page, dans 2 langues.
2. Budget de la section 8, mesuré sur les fichiers fabriqués.
3. Lighthouse sur téléphone, 3 mesures, valeur médiane : 95 au moins en performance, 100 en SEO et en accessibilité pour l'accueil et une fiche.
4. Aucun appel à un autre domaine au premier affichage de l'accueil et d'une fiche.
5. Captures à 360, 768 et 1 280 px, sans défilement horizontal.
6. Aucune couleur écrite en dehors de `base.css`, sauf dans le SVG du badge et le style de la carte, avec les mêmes valeurs.
7. Aucune occurrence de « Oracle » ni de `#c74634` dans le site.

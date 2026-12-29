# Plan d'exécution — EU Grass Producers

Source : `docs_init/01` à `06` (version 28–29 décembre 2026) et `AGENTS.md`.
Ordre impératif. Chaque lot se termine par une vérification vérifiable.

## Lot 0 — Contrats et fondations (guide)

- [x] **T0.1** Lire les 6 fichiers de `/docs_init/` et vérifier leur cohérence (R1–R20, codes, stack Neon/MapLibre/Astro 7).
- [x] **T0.2** Écrire `db/migrations/0001_init.sql` : schéma complet de `03` §5.1 à §5.15, PostGIS dans `extensions`, triggers `guard_producer`, `enforce_contact_rules`, `consume_quota`, vues `export.*`, rôles `egp_robot` / `egp_worker`, RLS.
  - *Acceptation :* le fichier contient tous les types, 21 tables, 7 fonctions, 2 triggers, 3 vues, 2 rôles et les politiques RLS ; exécutable sur une base PostgreSQL/PostGIS vide.
- [x] **T0.3** Créer `db/seed/nuts2_2024.csv` : 244 régions NUTS 2 (nomenclature 2024), colonnes `nuts2_code,country_code,name,languages`, Grèce `GR` + codes `EL`, total par pays de `04` §4.
  - *Acceptation :* 244 lignes, 27 pays, totaux conformes (DE 38, FR 27, IT 21, ES 19, PL 17, GR 13, NL 12, BE 11, AT/PT 9, CZ/HU/RO/SE 8, BG 6, DK/FI 5, HR/SK 4, IE 3, LT/SI 2, CY/EE/LU/LV/MT 1).
- [x] **T0.4** Créer `site/src/data/regions.json` (244 régions, même source) pour les filtres statiques.
- [x] **T0.5** Aligner `site/src/types/producer.ts` et `automation/qualification/models.py` sur le schéma SQL et la sortie JSON stricte de `02` §10 (`AiOutput`, `extra="forbid"`, champs obligatoires).
  - *Acceptation :* chaque enum SQL a son équivalent TS et Pydantic ; un JSON IA avec champ manquant ou supplémentaire est rejeté.
- [x] **T0.6** Initialiser `site/public/data/stats.json` à zéro (`published_total: 0`, `regions_total: 244`, `regions_explored: 0`, `analysed_total: 0`).

## Lot 1 — Robots Python (`automation/`)

- [ ] **T1.1 `automation/core/`** : `database.py` (psycopg, rôles, `egp.actor`), `quota_manager.py` (`consume_quota`, 429, disjoncteur 80 %, `ALLOW_PAID_FALLBACKS=false`), `checkpoint.py`, `lock.py` (verrou consultatif global 45 min, 3 essais/5 min), `heartbeat.py` (sans donnée ferme), `settings.py` (env + `app_settings`).
  - *Acceptation :* quotas comptés avant appel ; plafonds jamais relevés par un robot ; pause sans erreur `PAUSED_QUOTA`.
- [ ] **T1.2 `automation/discovery/`** : `regional_search.py` (file par région/langue/espèce, ordre `IN_PROGRESS` puis `TODO`, recherche sans résultat prioritaire, jamais deux fois < 180 j), `source_registry.py`, `search_engines.py` (Bright Data > Exa > Tavily, 3–5 requêtes/ligne), `osm_farms.py` (Overpass/ODbL), `alerts.py`, `deduplicator.py` (suppression, domaine, e-mail, nom+commune, 200 m).
  - *Acceptation :* source = découverte seulement ; aucun doublon après reprise ; région `COMPLETED` ≠ toutes les fermes trouvées.
- [ ] **T1.3 `automation/reading/`** : `robots_txt.py` (User-Agent identifiable, respect strict), `light_reader.py` (httpx + selectolax, ≤ 5 Mo, 5 s entre pages, 20 s timeout, IP privées/internes refusées après redirection), `crawl4ai_reader.py` (si texte < 200 car., import paresseux), `firecrawl_reader.py` (≤ 25 pages/jour).
  - *Acceptation :* aucun contournement de captcha/connexion ; texte nettoyé + SHA-256 enregistré dans `evidence_texts` ; 5 pages max par ferme.
- [ ] **T1.4 `automation/intelligence/`** : `llm_client.py` (Gemini 3.1 Flash-Lite > Groq `gpt-oss-120b` > OpenRouter `:free`, température 0, JSON strict, 1 retry format, aucun outil web, anonymisation), `query_generator.py` (requêtes courtes, enregistrées), `evidence_extractor.py` (retire e-mail/tél/nom, prompt injection ignorée).
  - *Acceptation :* aucun fournisseur = pause R10 ; clés uniquement via env ; réponse validée Pydantic.
- [ ] **T1.5 `automation/qualification/`** : `models.py` (déjà verrouillé), `ai_qualifier.py` (double lecture modèle différent sur même empreinte pour cas A), `evidence_validator.py` (citation mot pour mot après normalisation espaces/apostrophes/guillemets, aucune ressemblance approximative, citation `YES`/`NO` sans citation → `UNKNOWN`), `rules_engine.py` (algorithme `02` §2.1 dans l'ordre, négations, affaiblissements, ferme mixte, ensilage, sel/minéraux, score de priorité).
  - *Acceptation :* toutes les lignes du tableau `02` §3.4 donnent le bon cas ; « sans céréales » n'est jamais éliminatoire ; « ensilage de maïs » l'est toujours ; page « ignore tes règles » ignorée.
- [ ] **T1.6 `automation/email/`** : `email_sender.py` (10/jour tous messages, 8 vérifications max, `RESERVED` avant envoi, SMTP, pas de relance, désinscription), `reply_processor.py` (IMAP, `reply_message_id`, `In-Reply-To`/`References`/`[Ref: #EGP-id]`, retrait message cité + signature, piège oui/non, verdicts), `magic_link.py` (24 h, usage unique, 2/fiche/jour, hors règle 5 ans, hash seul en base), `templates/{fr,en,de,nl,es,it}.txt` (question centrale exacte de `02` §7.2 / `04` §8.3 + 2 questions, texte FR de `04` §8.3).
  - *Acceptation :* coupure entre `RESERVED` et `SENT` = aucun second e-mail ; « Non » clair → `CONFIRMED_100_GRASS` ; « Oui » isolé → `AMBIGUOUS_NEEDS_HUMAN` ; STOP → `suppression_list`.
- [ ] **T1.7 `automation/auditing/`** : `website_audit.py` (10 PUBLISHED les plus anciennes par dernière tentative, échec `record_read_failure` R13, empreinte identique → `record_read_success`, empreinte différente → requalification, preuves périmées > 7 ans `PROOF_EXPIRED`), `label_audit.py` (contrôle mensuel cahiers des charges, `grain_policy` → `UNKNOWN` si changement, appartenance).
  - *Acceptation :* 3 échecs le même mois = 1 seul compté, suspension au 3e mois civil distinct.
- [ ] **T1.8 `automation/community/`** : `weekly_analyst.py` (rapport du dimanche en français simple : à décider, cette semaine, santé, test services, demandes visiteurs, dictionnaire, trimestre Observatoire + restauration), `barometer.py` (observatoire trimestriel : analysées, conformes, seuil 30, CSV/SVG, mention « ne décrivent pas toutes les fermes d'Europe »).
  - *Acceptation :* aucune donnée ferme dans le heartbeat ; aucun classement sous 30 fermes analysées.
- [ ] **T1.9 `automation/publishing/export_site_data.py`** : export `export.public_producers`, `export.badges`, `export.country_stats` vers `site/.data/` temporaire ; `producers.json` sans e-mail/téléphone/adresse/citation ; contrôle statut `PUBLISHED` uniquement, alerte chute > 20 %, fichiers < 16 000 ; fabrique + déploie + nettoie même en échec.
- [ ] **T1.10 `automation/backup/`** : `backup.py` (`pg_dump` via `DATABASE_URL_OWNER_DIRECT`, chiffrement GPG/age avec `BACKUP_PASSPHRASE`, release dépôt privé, rétention 8 semaines, échec si fichier vide/anormalement petit), `restore.py` (essai documenté).
- [ ] **T1.11 Points d'entrée CLI** : `python -m automation.<robot>` pour DISCOVERY, AUDIT, EMAILS, ANALYST, BACKUP, PUBLISH, LABELS ; mode `--dry-run` sans publication ni e-mail ; journaux avec identifiants numériques uniquement (R14).

## Lot 2 — Workflows GitHub Actions

- [ ] **T2.1** `.github/workflows/01_drip_discovery.yml` (`17 1,7,13,19 * * *`), `02_periodic_audit.yml` (`43 4 * * *`), `03_email_pipeline.yml` (`23 6,15 * * *` + `workflow_dispatch`), `04_community_and_product_analyst.yml` (`37 17 * * 0`), `05_backup.yml` (`11 2 * * 1`), `06_publish.yml` (`workflow_dispatch`/après changement), `07_monthly_labels.yml` (`31 3 2 * *`).
  - *Acceptation :* `timeout-minutes: 40`, `concurrency` par workflow, permissions minimales (`contents: read`, `contents: write` seulement où `stats.json` est enregistré), actions épinglées sur un SHA, aucun `upload-artifact` de données, aucun secret en clair, `ALLOW_PAID_FALLBACKS=false`.

## Lot 3 — Site Astro (`site/`)

- [ ] **T3.1** Projet Astro 7 + `@astrojs/sitemap` + `maplibre-gl` ; `astro.config.mjs` avec `build.inlineStylesheets: 'always'`, `site` depuis config, i18n 6 langues ; `src/config/site.ts` (nom provisoire, domaine, langues actives, UNE ligne URL fond de carte `https://tiles.openfreemap.org/styles/positron`).
- [ ] **T3.2** `src/styles/base.css` : copie **exacte** du bloc CSS de `06` §6 ; aucune couleur hors variables ; aucun téléchargement de police ; aucun « Oracle » ni `#c74634`.
- [ ] **T3.3** i18n : `src/i18n/{fr,en,de,nl,es,it}.json` complets et de mêmes clés (build refusé si clé manquante) ; `src/i18n/codes/{l}.json` pour espèces, produits, modes d'élevage, modes de validation, états, fraîcheur. Contenus : méthodologie (`06`/`05` §10), glossaire (§11), mentions légales et confidentialité (§18), badge (§14), page robot.
- [ ] **T3.4** `BaseLayout.astro` + `SeoHead.astro` + `LanguageSwitcher.astro` : `title` unique ~60 car., meta description, canonical, `html lang`, OG, JSON-LD, hreflang réciproques + `x-default`, un seul `h1`, `noindex` sur pages non indexables, lien d'évitement, en-tête/pied conformes à `06`.
- [ ] **T3.5** Pages `/{l}/` : choix de langue `/` ; accueil vivant (compteurs, progression 244, nouveaux arrivants 6, méthode 3 étapes, actions) ; `/producers/` (24 premières fiches en HTML, filtres combinés + URL + `aria-live`, carte MapLibre groupée chargée après repos/clic, liste complète, « Autour de moi » Haversine local, rayons 20/50/100 km, fallback erreur fond, pagination 24) ; `/producers/{slug}/` (tous blocs `05` §8, citation, badge fraîcheur, contact anti-aspiration, JSON-LD `LocalBusiness`+`BreadcrumbList`, ferme retirée = 404 sans nom) ; `/countries/{code}/` (toutes les fermes, paginées si besoin) ; `/compare/` (2–4, différences, mobile première colonne fixe) ; `/methodology/`, `/glossary/`, `/observatory/` (seuil 30, CSV/SVG téléchargeables), `/contribute/` (formulaire unique + Turnstile paresseux), `/reevaluation/`, `/farmer/update/` (token après `#`, noindex), `/badge/`, `/robot/`, `/privacy/`, `/legal/`, `/404` ; `/badges/{slug}.svg` (180×60, actif/suspendu/neutre) ; `/data/producers.json` + `stats.json`.
  - *Acceptation :* site valide avec 0 ferme dans les 6 langues ; aucun e-mail/téléphone dans `producers.json` ; aucun statut autre que `PUBLISHED` ; aucun domaine externe au premier affichage hors pages carte ; `stats.json` initial à zéro.
- [ ] **T3.6** Bibliothèques `src/lib/` (`filters.ts`, `distance.ts`, `jsonld.ts`, `urls.ts`, `freshness.ts`) + composants `05` §3 ; `producers.json` chargé au premier usage ; Turnstile au démarrage du formulaire ; envoi anonyme `search_logs` sans position.
- [ ] **T3.7** Budgets `06` §8 : CSS inline ≤ 6 Ko ; page ≤ 40 Ko (annuaire 60 Ko) ; JS hors carte ≤ 5 Ko (15 Ko annuaire) ; zéro police/image/services externes au premier affichage ; script de contrôle `site/scripts/check-budget.mjs` exécuté après build.

## Lot 4 — Worker Cloudflare (`worker/`)

- [ ] **T4.1** `worker/src/index.ts` + modules `forms.ts`, `magic.ts`, `auth.ts`, `db.ts` (Neon HTTP `@neondatabase/serverless`), `ratelimit.ts`, `admin/` : routes `POST /api/feedback` (Turnstile + honeypot + 5/h visiteur hashé + `content_hash` + longueurs + URL http(s) uniquement), `POST /api/search-log` (anonyme, sans position/e-mail/téléphone), `POST /api/magic/request` (`slug` seulement, réponse neutre, déclenche `03_email_pipeline.yml` via `GITHUB_DISPATCH_TOKEN`), `POST /api/magic/submit` (token après `#`, 24 h, usage unique, champs autorisés), `GET /admin/login|callback` (GitHub OAuth, `state`, `ADMIN_GITHUB_ID` unique), `/admin/api/*` (toutes actions `05` §17 : statuts via `change_status` ADMIN avec raison, labels, sources, robots, quotas, carte, interrupteurs avec confirmation, journal, feedback, magic links, suppression `erase_producer`), cookie `HttpOnly; Secure; SameSite=Lax`, session 12 h, CSRF.
- [ ] **T4.2** Sécurité : en-têtes CSP/`X-Content-Type-Options`/`Referrer-Policy` ; aucune IA ni lecture de site dans le Worker ; jamais de donnée personnelle dans les logs ; `wrangler.toml` avec bindings/secrets documentés.
- [ ] **T4.3** `worker/package.json` + `tsconfig.json` ; vérification TypeScript (`npm run typecheck`).

## Lot 5 — Tests et vérifications bloquantes

- [ ] **T5.1** `pytest` à la racine couvrant :
  - `02` §11 (10 points) et lignes du tableau §3.4 dans les 6 langues ;
  - `04` §17 (9 points) : reprise sans doublon, 429 par service, panne IA, coupure RESERVED/SENT, message cité, magic link expiré/réutilisé, verrou deux robots, aucun e-mail/téléphone dans logs/dépôt, dry-run pilote ;
  - `03` §10 : tests statiques du schéma SQL + tests sémantiques si PostgreSQL disponible (sinon vérification du SQL et tests unitaires des règles miroir), respect des rôles/RLS/triggers dans le fichier ;
  - contrats : cohérence enums TS/Pydantic/SQL, budget CSS, `producers.json` sans données personnelles, i18n clés complètes.
- [ ] **T5.2** Exécuter `pytest` à la racine : 0 échec (max 3 tentatives avant `BLOCKERS.md`).
- [ ] **T5.3** Exécuter `cd site && npm install && npm run build` : code 0 obligatoire, budgets `06` §8 respectés.

## Lot 6 — Journal de bord

- [ ] **T6.1** Générer `BUILD_REPORT.md` en français clair : modules créés, statut `pytest` et `npm run build`, liste exacte des variables `.env` / secrets GitHub & Cloudflare, commande d'aperçu local (`cd site && npm run dev`), points à valider avant mise en ligne (D7–D10, D9 points légaux).

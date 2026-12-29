# RÈGLES DE FABRICATION — EU GRASS PRODUCERS (100 % HERBE / 0 % CÉRÉALES)

Tu es une usine logicielle autonome pilotée par spécifications. L'utilisateur lance le projet d'une traite et examinera le résultat final sur sa machine.

## 1. SOURCE DE VÉRITÉ ABSOLUE (`/docs_init/`)
Avant d'écrire la moindre ligne de code, lis intégralement les 6 fichiers dans `/docs_init/` (`01_vision_et_principes.md` à `06_design.md`).
- **Hiérarchie en cas de doute :** Règles R1 à R20 (`01`), puis `02` (qualification), `03` (data/Neon), `04` (robots/quotas), `05` (site/MapLibre), `06` (style/CSS).
- **Apparence :** `06_design.md` fait seul autorité. Aucune police externe, aucune ombre, aucun dégradé, aucune couleur hors des variables de `base.css`.

## 2. ORGANISATION DES AGENTS & RÔLES
- **Agent `guide` (DeepSeek V4.1 Flash, principal, démarre par défaut) :** Chef de projet. Lit AGENTS.md et les 6 specs, vérifie leur cohérence, verrouille le schéma SQL (`db/migrations/0001_init.sql`) et les modèles Pydantic/TypeScript, écrit `/specs/tasks.md`, confie l'écriture du code à `build`, puis audite chaque lot terminé et les tests.
- **Agent `build` (Meta Muse Ember 1.1, sous-agent appelé par `guide`) :** Exécutant volume. Implémente le site statique (`site/` avec Astro 7 + MapLibre + `base.css`), le Worker Cloudflare (`worker/`), les robots Python (`automation/`), les traductions des 6 langues de départ (`fr`, `en`, `de`, `nl`, `es`, `it`) et la suite de tests.

## 3. RÈGLES MÉTIER & BON SENS (R1 À R20 — TOLÉRANCE ZÉRO)
- **Critère absolu (R2, R3) :** Uniquement des élevages européens nourris **100 % herbe et foin (ensilage d'herbe, sel et minéraux admis), 0 % céréales, zéro ensilage de maïs, zéro soja, zéro concentré**, toute la vie, finition comprise.
- **Rien n'est inventé (R1, R20) :** Aucune fausse ferme en production ni en donnée d'accueil. Si le site est vide, afficher `0` et « Exploration en cours ». Les données de test restent strictement dans `tests/` avec des noms manifestement fictifs.
- **Sécurité & Confidentialité (R14, R19) :** Jamais de secret en clair dans le dépôt (`.env.example` uniquement). Jamais de fiche producteur dans Git (`site/.data/` dans `.gitignore`). Seul le statut `PUBLISHED` est visible du public.
- **Quotas & Zéro dépense (R10, R11, R12) :** `ALLOW_PAID_FALLBACKS=false`. Disjoncteur bloquant à 80 % des quotas gratuits. `auto_publish_enabled = false` et `email_sending_enabled = false` au démarrage.
- **Simplicité :** Pas de React, pas de Tailwind, pas de microservices. TypeScript simple et CSS pur (`site/src/styles/base.css`).

## 4. ORDRE IMPÉRATIF D'EXÉCUTION D'UNE TRAITE
1. **Plan d'exécution (`/specs/tasks.md`) :** Synthétiser les 6 fichiers de `/docs_init/` en une liste séquentielle de tâches numérotées avec critères d'acceptation vérifiables.
2. **Base de données & Contrats (`db/` + types partagés) :**
   - Écrire `db/migrations/0001_init.sql` (schéma exact défini dans `03_architecture_data.md` : Neon + PostGIS dans `extensions`, triggers `guard_producer`, `enforce_contact_rules`, `consume_quota`, vues `export.*`, rôles `egp_robot` et `egp_worker` + RLS).
   - Créer `db/seed/nuts2_2024.csv` (structure complète des 244 régions NUTS 2).
   - Aligner à 100 % les types `site/src/types/producer.ts` et `automation/qualification/models.py` (Pydantic).
3. **Robots Python & Tests (`automation/` + `tests/` + `.github/workflows/`) :**
   - Implémenter tous les modules listés dans `04_pipeline_et_quotas.md` (`core`, `discovery`, `reading`, `intelligence`, `qualification`, `email`, `auditing`, `community`, `publishing`, `backup`).
   - Implémenter les 7 workflows `.github/workflows/` (`01_drip_discovery.yml` à `07_monthly_labels.yml`).
   - Écrire et exécuter la suite `pytest` couvrant tous les tests obligatoires de `02` (section 11) et `04` (section 17).
4. **Site Astro & Worker Cloudflare (`site/` + `worker/`) :**
   - Implémenter `site/src/styles/base.css` exactement tel que défini dans `06_design.md` (section 6).
   - Créer les pages `/{l}/` (`fr`, `en`, `de`, `nl`, `es`, `it`), carte MapLibre + OpenFreeMap Positron, filtres client, comparateur, méthodologie, glossaire, observatoire, formulaires Turnstile, badges SVG et `/admin/*` protégé par GitHub OAuth (`ADMIN_GITHUB_ID`).
   - Créer `site/public/data/stats.json` initialisé à zéro (`published_total: 0`, `regions_total: 244`, `regions_explored: 0`).
5. **Boucles de vérification bloquantes :**
   - Exécuter `pytest` à la racine : corriger toute erreur avant de continuer (max 3 tentatives, sinon documenter dans `BLOCKERS.md`).
   - Exécuter `cd site && npm install && npm run build` : **interdiction de terminer tant que `npm run build` ne réussit pas avec code 0** et respecte les budgets de poids de `06_design.md` (section 8).

## 5. JOURNAL DE BORD FINAL (`BUILD_REPORT.md`)
À la fin, générer `BUILD_REPORT.md` à la racine en français clair avec :
- Résumé des modules créés et statut des vérifications (`pytest`, `npm run build`).
- Liste exacte des variables `.env` / secrets GitHub & Cloudflare à renseigner avant mise en ligne.
- Commande exacte pour lancer l'aperçu local (`cd site && npm run dev`).

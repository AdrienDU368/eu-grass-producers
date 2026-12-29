-- 5.1 Extension et types
create schema if not exists extensions;
create extension if not exists postgis with schema extensions;

create type public.producer_status as enum ('CANDIDATE','PENDING_EMAIL','PUBLISHED','REJECTED','SUSPENDED');
create type public.validation_mode as enum ('EXPLICIT_WEB_PROOF','EMAIL_CONFIRMED','STRICT_LABEL_CERTIFIED');
create type public.species_code as enum ('BOVIN','OVIN','CAPRIN','AUTRE_HERBIVORE');
create type public.product_code as enum ('VIANDE','LAIT','FROMAGE','AUTRE_PRODUIT');
create type public.grain_policy as enum ('STRICTLY_FORBIDDEN','TOLERATED_OR_ALLOWED','UNKNOWN');
create type public.email_verdict as enum ('CONFIRMED_100_GRASS','USES_GRAIN_REJECTED','AMBIGUOUS_NEEDS_HUMAN');
create type public.queue_status as enum ('TODO','IN_PROGRESS','COMPLETED');
create type public.tri_state as enum ('YES','NO','UNKNOWN');
create type public.qualification_case as enum ('A','B','C','REVIEW');

create domain public.eu_country as text check (value in (
  'AT','BE','BG','HR','CY','CZ','DK','EE','FI','FR','DE','GR','HU','IE',
  'IT','LV','LT','LU','MT','NL','PL','PT','RO','SK','SI','ES','SE'));

-- 5.2 Réglages, régions, labels
create table public.app_settings (
  key text primary key,
  value jsonb not null,
  updated_at timestamptz not null default now()
);
insert into public.app_settings (key, value) values
  ('auto_publish_enabled', 'false'),
  ('email_sending_enabled', 'false');

create table public.regions (
  nuts2_code text primary key check (nuts2_code ~ '^[A-Z]{2}[A-Z0-9]{2}$'),
  country_code public.eu_country not null,
  name text not null,
  languages text[] not null check (cardinality(languages) > 0)
);

create table public.labels (
  id bigint generated always as identity primary key,
  name text not null,
  country_code public.eu_country,
  official_url text,
  spec_url text,
  spec_summary text,
  spec_content_hash text,
  grain_policy public.grain_policy not null default 'UNKNOWN',
  proof_excerpt text,
  approved_by_admin_at timestamptz,
  last_checked_at timestamptz,
  check (grain_policy <> 'STRICTLY_FORBIDDEN'
         or (spec_url is not null and proof_excerpt is not null))
);

-- 5.3 Fermes
create table public.producers (
  id bigint generated always as identity primary key,
  slug text not null unique check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  farm_name text not null,
  normalized_name text not null,
  country_code public.eu_country not null,
  nuts2_code text references public.regions (nuts2_code),
  commune text,
  postal_code text,
  address text,
  location extensions.geography(Point, 4326),
  location_source text check (location_source in ('NOMINATIM','ADMIN','SOURCE')),
  website_url text,
  website_domain text,
  website_content_hash text,
  public_email text,
  public_phone text,
  email_source_url text,
  source_language text,
  species public.species_code[] not null default '{}',
  species_other text,
  breeds text[] not null default '{}',
  products public.product_code[] not null default '{}',
  products_other text,
  diet_details text,
  grazing_practices text,
  farming_modes text[] not null default '{}' check (farming_modes <@ array[
    'PATURAGE_TOUTE_ANNEE','PATURAGE_SAISONNIER','PATURAGE_TOURNANT','PRAIRIE_PERMANENTE']),
  finishing_protocol text,
  direct_sale public.tri_state not null default 'UNKNOWN',
  online_order public.tri_state not null default 'UNKNOWN',
  delivery public.tri_state not null default 'UNKNOWN',
  delivery_info text,
  sales_points jsonb not null default '[]',
  opening_hours text,
  stock_out_until date,
  farm_stay public.tri_state not null default 'UNKNOWN',
  farm_stay_types text[] not null default '{}' check (farm_stay_types <@ array['CHAMBRE_HOTES','GITE','CAMPING']),
  farm_stay_url text,
  translations jsonb not null default '{}',
  validation_mode public.validation_mode,
  status public.producer_status not null default 'CANDIDATE',
  status_reason text,
  review_required boolean not null default false,
  review_reason text,
  priority_score smallint not null default 0 check (priority_score between 0 and 100),
  dead_link_strikes smallint not null default 0 check (dead_link_strikes >= 0),
  last_strike_month date,
  last_verified_at timestamptz,
  last_audit_attempt_at timestamptz,
  last_written_confirmation_at timestamptz,
  discovery_source text,
  published_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (not ('AUTRE_HERBIVORE' = any (species)) or species_other is not null)
);
create unique index producers_domain_uq on public.producers (website_domain) where website_domain is not null;
create unique index producers_name_commune_uq on public.producers (country_code, lower(commune), normalized_name) where commune is not null;
create index producers_email_idx on public.producers (lower(public_email));
create index producers_status_idx on public.producers (status, last_audit_attempt_at nulls first);
create index producers_location_idx on public.producers using gist (location);

-- 5.4 Preuves et lectures de l'IA
create table public.evidence (
  id bigint generated always as identity primary key,
  producer_id bigint not null references public.producers (id) on delete cascade,
  kind public.validation_mode not null,
  species_code public.species_code,              -- vide = toutes les espèces de la ferme
  supports text[] not null check (supports <@ array['F1','F2','F3'] and cardinality(supports) > 0),
  source_url text,
  quote text not null check (length(quote) between 3 and 1000),
  quote_language text not null,
  verified_verbatim boolean not null default false,
  content_hash text,                             -- renvoie à evidence_texts
  label_id bigint references public.labels (id),
  collected_at timestamptz not null default now(),
  last_confirmed_at timestamptz not null default now(),
  revoked_at timestamptz,
  check (kind <> 'EXPLICIT_WEB_PROOF' or source_url is not null),
  check (kind <> 'STRICT_LABEL_CERTIFIED' or (label_id is not null and source_url is not null))
);
create index evidence_producer_idx on public.evidence (producer_id);

create table public.evidence_texts (
  id bigint generated always as identity primary key,
  producer_id bigint references public.producers (id) on delete cascade,
  label_id bigint references public.labels (id) on delete cascade,
  source_url text not null,
  content_hash text not null,
  body text not null check (length(body) <= 200000),
  collected_at timestamptz not null default now(),
  check (num_nonnulls(producer_id, label_id) = 1),
  unique nulls not distinct (producer_id, label_id, source_url, content_hash)
);

create table public.evidence_files (
  id bigint generated always as identity primary key,
  producer_id bigint references public.producers (id) on delete cascade,
  label_id bigint references public.labels (id) on delete cascade,
  mime_type text not null check (mime_type in ('application/pdf','image/jpeg','image/png')),
  content bytea not null check (octet_length(content) <= 5242880),
  content_hash text not null,
  received_at timestamptz not null default now(),
  check (num_nonnulls(producer_id, label_id) = 1)
);

create table public.ai_readings (
  id bigint generated always as identity primary key,
  producer_id bigint not null references public.producers (id) on delete cascade,
  content_hash text not null,
  provider text not null,
  model text not null,
  conclusion public.qualification_case not null,
  payload jsonb not null,
  created_at timestamptz not null default now(),
  unique (producer_id, content_hash, model)
);

-- 5.5 Contacts
create table public.suppression_list (
  value_hash text primary key,
  kind text not null check (kind in ('EMAIL','DOMAIN')),
  reason text not null check (reason in ('OPT_OUT','ERASURE')),
  created_at timestamptz not null default now()
);

create table public.contact_history (
  id bigint generated always as identity primary key,
  producer_id bigint not null references public.producers (id) on delete cascade,
  kind text not null default 'VERIFICATION' check (kind in ('VERIFICATION','MAGIC_LINK')),
  email_address text not null,
  email_hash text not null,
  language text not null,
  message_id text unique,
  delivery_status text not null default 'RESERVED' check (delivery_status in ('RESERVED','SENT','FAILED','BOUNCED')),
  sent_at timestamptz not null default now(),
  reply_received_at timestamptz,
  reply_message_id text unique,
  reply_raw_text text,
  ai_verdict public.email_verdict,
  ai_extracted_quote text
);
create index contact_producer_idx on public.contact_history (producer_id, sent_at desc);
create index contact_email_idx on public.contact_history (email_hash, sent_at desc);

create function public.enforce_contact_rules() returns trigger
language plpgsql set search_path = '' as $$
begin
  if new.kind <> 'VERIFICATION' then return new; end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtext('egp_contact'));
  if exists (select 1 from public.suppression_list s where s.value_hash = new.email_hash) then
    raise exception 'EGP_CONTACT_OPT_OUT';
  end if;
  if exists (
    select 1 from public.contact_history c
    where c.kind = 'VERIFICATION' and c.delivery_status <> 'FAILED'
      and (c.producer_id = new.producer_id or c.email_hash = new.email_hash)
      and c.sent_at > new.sent_at - interval '5 years'
  ) then
    raise exception 'EGP_CONTACT_5_YEARS';
  end if;
  return new;
end $$;
create trigger contact_rules before insert on public.contact_history
  for each row execute function public.enforce_contact_rules();

create table public.magic_links (
  id bigint generated always as identity primary key,
  producer_id bigint not null references public.producers (id) on delete cascade,
  token_hash text unique,                        -- rempli par le robot, jamais le lien en clair
  requested_at timestamptz not null default now(),
  expires_at timestamptz,
  used_at timestamptz,
  check (token_hash is null or expires_at is not null)
);

-- 5.6 Découverte
create table public.sources (
  id bigint generated always as identity primary key,
  kind text not null check (kind in ('LABEL','ASSOCIATION','DIRECTORY','OPEN_DATA','ALERT')),
  name text not null,
  url text not null unique,
  country_code public.eu_country,
  language text,
  feed_url text,
  sitemap_url text,
  label_id bigint references public.labels (id),
  found_via_source_id bigint references public.sources (id) on delete set null,
  enabled boolean not null default true,
  content_hash text,
  last_read_at timestamptz,
  producers_found_count integer not null default 0
);

create table public.exploration_queue (
  id bigint generated always as identity primary key,
  nuts2_code text not null references public.regions (nuts2_code),
  language text not null,
  species_code public.species_code not null,
  search_queries jsonb not null default '[]',
  status public.queue_status not null default 'TODO',
  checkpoint jsonb not null default '{}',
  last_explored_at timestamptz,
  producers_found_count integer not null default 0,
  unique (nuts2_code, language, species_code)
);
create index queue_status_idx on public.exploration_queue (status, last_explored_at nulls first);

create table public.search_expressions (
  id bigint generated always as identity primary key,
  language text not null,
  species_code public.species_code,
  expression text not null,
  enabled boolean not null default true,
  uses integer not null default 0,
  new_farms integer not null default 0,
  unique nulls not distinct (language, species_code, expression)
);

create table public.search_runs (
  id bigint generated always as identity primary key,
  engine text not null check (engine in ('BRIGHT_DATA','EXA','TAVILY')),
  expression_id bigint references public.search_expressions (id) on delete set null,
  queue_id bigint references public.exploration_queue (id) on delete set null,
  query text not null,
  results_count integer not null default 0,
  new_documented_farms integer not null default 0,
  created_at timestamptz not null default now()
);

-- 5.7 Visiteurs
create table public.user_feedback (
  id bigint generated always as identity primary key,
  producer_id bigint references public.producers (id) on delete set null,
  kind text not null check (kind in ('CRITERIA_BREACH','CLOSED','CORRECTION','DIET_CHANGE',
    'NEW_PRODUCER','REGISTER_MY_FARM','PROFILE_DELETION','REEVALUATION','IDEA')),
  message text not null check (length(message) <= 4000),
  proof_url text,
  honor_statement boolean not null default false,
  contact_email text,
  language text,
  sender_hash text,
  content_hash text,
  state text not null default 'NEW' check (state in ('NEW','IN_REVIEW','ACCEPTED','REFUSED','SPAM','DUPLICATE')),
  due_at timestamptz,
  created_at timestamptz not null default now(),
  handled_at timestamptz,
  check (kind <> 'REEVALUATION' or honor_statement)
);

create table public.search_logs (
  id bigint generated always as identity primary key,
  query text check (length(query) <= 200),
  filters jsonb not null default '{}',
  language text,
  created_at date not null default current_date
);

-- 5.8 Robots et quotas
create table public.worker_state (
  robot text primary key check (robot in ('DISCOVERY','AUDIT','EMAILS','PUBLISH','ANALYST','BACKUP','LABELS')),
  paused boolean not null default false,
  pause_reason text,
  checkpoint jsonb not null default '{}',
  locked_until timestamptz,
  last_run_at timestamptz,
  last_success_at timestamptz
);
insert into public.worker_state (robot) values
  ('DISCOVERY'),('AUDIT'),('EMAILS'),('PUBLISH'),('ANALYST'),('BACKUP'),('LABELS');

create table public.quota_limits (
  service text not null,
  metric text not null,
  period text not null check (period in ('DAY','MONTH')),
  free_limit bigint,
  internal_cap bigint not null check (internal_cap >= 0),
  primary key (service, metric, period),
  check (free_limit is null or internal_cap <= free_limit * 0.8)
);
insert into public.quota_limits (service, metric, period, free_limit, internal_cap) values
  ('GEMINI','REQUESTS','DAY',500,400),
  ('GROQ','REQUESTS','DAY',1000,800),
  ('GROQ','TOKENS','DAY',200000,160000),
  ('OPENROUTER','REQUESTS','DAY',50,40),
  ('BRIGHT_DATA','CREDITS','MONTH',5000,4000),
  ('BRIGHT_DATA','CREDITS','DAY',null,129),
  ('EXA','SEARCHES','MONTH',1400,1120),
  ('EXA','SEARCHES','DAY',null,36),
  ('TAVILY','CREDITS','MONTH',1000,800),
  ('TAVILY','CREDITS','DAY',null,25),
  ('FIRECRAWL','PAGES','MONTH',1000,800),
  ('FIRECRAWL','PAGES','DAY',null,25),
  ('MAILBOX','EMAILS','DAY',200,10),
  ('NOMINATIM','REQUESTS','DAY',null,20);

create table public.api_quotas (
  service text not null,
  metric text not null,
  period text not null,
  period_start date not null,
  used bigint not null default 0,
  blocked_until timestamptz,
  primary key (service, metric, period, period_start),
  foreign key (service, metric, period) references public.quota_limits (service, metric, period)
);

-- Réserve une consommation. Renvoie false au plafond : le robot doit alors s'arrêter.
create function public.consume_quota(p_service text, p_metric text, p_amount bigint default 1)
returns boolean language plpgsql set search_path = '' as $$
declare
  l record;
  v_start date;
  v_today date := (now() at time zone 'UTC')::date;
begin
  if p_amount < 1 then raise exception 'EGP_QUOTA_AMOUNT'; end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtext('egp_quota_' || p_service));
  if not exists (select 1 from public.quota_limits q where q.service = p_service and q.metric = p_metric) then
    raise exception 'EGP_QUOTA_UNKNOWN %/%', p_service, p_metric;
  end if;
  if exists (select 1 from public.api_quotas a where a.service = p_service and a.blocked_until > now()) then
    return false;
  end if;
  for l in select * from public.quota_limits q where q.service = p_service and q.metric = p_metric loop
    v_start := case l.period when 'DAY' then v_today else date_trunc('month', v_today)::date end;
    if coalesce((select a.used from public.api_quotas a where a.service = l.service and a.metric = l.metric
                 and a.period = l.period and a.period_start = v_start), 0) + p_amount > l.internal_cap then
      return false;
    end if;
  end loop;
  insert into public.api_quotas (service, metric, period, period_start, used)
  select q.service, q.metric, q.period,
         case q.period when 'DAY' then v_today else date_trunc('month', v_today)::date end, p_amount
  from public.quota_limits q where q.service = p_service and q.metric = p_metric
  on conflict (service, metric, period, period_start) do update set used = public.api_quotas.used + excluded.used;
  return true;
end $$;

-- 5.9 Journal en ajout seul (sans lien vers producers : il survit à une suppression)
create table public.audit_logs (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  producer_id bigint,
  action text not null check (action in ('CREATED','UPDATED','STATUS_CHANGED','DELETED')),
  old_status public.producer_status,
  new_status public.producer_status,
  reason text,
  source text,
  actor text not null check (actor in ('ROBOT','ADMIN','PRODUCER')),
  changed_fields text[] not null default '{}'
);
create index audit_producer_idx on public.audit_logs (producer_id, created_at desc);

create function public.forbid_change() returns trigger
language plpgsql set search_path = '' as $$
begin raise exception 'EGP_AUDIT_APPEND_ONLY'; end $$;
create trigger audit_append_only before update or delete on public.audit_logs
  for each row execute function public.forbid_change();

-- 5.10 Contrôle des statuts et de la publication
create function public.guard_producer() returns trigger
language plpgsql set search_path = '' as $$
declare
  v_actor text := coalesce(nullif(current_setting('egp.actor', true), ''), 'ROBOT');
  v_species public.species_code;
  v_supports text[];
begin
  new.updated_at := now();
  if tg_op = 'INSERT' then
    if new.status <> 'CANDIDATE' then raise exception 'EGP_MUST_START_AS_CANDIDATE'; end if;
    return new;
  end if;

  if new.status is distinct from old.status and (old.status::text || '>' || new.status::text) not in (
    'CANDIDATE>PUBLISHED','CANDIDATE>PENDING_EMAIL','CANDIDATE>REJECTED',
    'PENDING_EMAIL>PUBLISHED','PENDING_EMAIL>REJECTED',
    'PUBLISHED>PENDING_EMAIL','PUBLISHED>SUSPENDED',
    'SUSPENDED>PUBLISHED','SUSPENDED>PENDING_EMAIL','SUSPENDED>REJECTED',
    'REJECTED>CANDIDATE') then
    raise exception 'EGP_FORBIDDEN_TRANSITION % > %', old.status, new.status;
  end if;
  if old.status = 'REJECTED' and new.status = 'CANDIDATE' and v_actor <> 'ADMIN' then
    raise exception 'EGP_ADMIN_ONLY';
  end if;

  if new.status = 'PUBLISHED' and (old.status <> 'PUBLISHED' or new.species is distinct from old.species) then
    if cardinality(new.species) = 0 then raise exception 'EGP_P1_SPECIES'; end if;
    foreach v_species in array new.species loop
      select coalesce(array_agg(distinct f), '{}') into v_supports
      from public.evidence e
      left join public.labels l on l.id = e.label_id
      cross join lateral unnest(e.supports) as f
      where e.producer_id = new.id and e.verified_verbatim and e.revoked_at is null
        and e.last_confirmed_at > now() - interval '7 years'
        and (e.species_code is null or e.species_code = v_species)
        and (e.kind <> 'STRICT_LABEL_CERTIFIED'
             or (l.grain_policy = 'STRICTLY_FORBIDDEN' and l.approved_by_admin_at is not null));
      if not (v_supports @> array['F1','F2','F3']) then
        raise exception 'EGP_P4_P5_EVIDENCE %', v_species;
      end if;
    end loop;
  end if;

  if new.status = 'PUBLISHED' and old.status <> 'PUBLISHED' then
    if coalesce(btrim(new.finishing_protocol), '') = '' then raise exception 'EGP_P2_FINISHING'; end if;
    if new.validation_mode is null or not exists (
      select 1 from public.evidence e where e.producer_id = new.id and e.kind = new.validation_mode
        and e.verified_verbatim and e.revoked_at is null) then
      raise exception 'EGP_P3_VALIDATION_MODE';
    end if;
    if new.review_required then raise exception 'EGP_P6_REVIEW'; end if;
    if new.source_language is null or new.last_verified_at is null then raise exception 'EGP_P1_METADATA'; end if;
    if v_actor <> 'ADMIN' then
      if not exists (select 1 from public.app_settings s where s.key = 'auto_publish_enabled' and s.value = 'true'::jsonb) then
        raise exception 'EGP_P7_AUTO_PUBLISH_OFF';
      end if;
      if not exists (
        select 1 from public.ai_readings r
        where r.producer_id = new.id
          and r.content_hash = (select r2.content_hash from public.ai_readings r2
                                where r2.producer_id = new.id order by r2.created_at desc, r2.id desc limit 1)
        having count(distinct r.model) >= 2 and bool_and(r.conclusion = 'A')) then
        raise exception 'EGP_P7_DOUBLE_READING';
      end if;
    end if;
    new.published_at := coalesce(new.published_at, now());
  end if;
  return new;
end $$;
create trigger producers_guard before insert or update on public.producers
  for each row execute function public.guard_producer();

create function public.log_producer() returns trigger
language plpgsql set search_path = '' as $$
declare
  v_actor text := coalesce(nullif(current_setting('egp.actor', true), ''), 'ROBOT');
  v_source text := nullif(current_setting('egp.source', true), '');
  v_fields text[];
begin
  if tg_op = 'INSERT' then
    insert into public.audit_logs (producer_id, action, new_status, reason, source, actor)
    values (new.id, 'CREATED', new.status, new.status_reason, coalesce(v_source, new.discovery_source), v_actor);
  elsif tg_op = 'DELETE' then
    insert into public.audit_logs (producer_id, action, old_status, reason, source, actor)
    values (old.id, 'DELETED', old.status, 'ERASURE', v_source, v_actor);
  else
    -- Seuls les noms des champs modifiés sont notés, jamais leurs valeurs (données personnelles)
    select coalesce(array_agg(n.key order by n.key), '{}') into v_fields
    from jsonb_each(to_jsonb(new)) n join jsonb_each(to_jsonb(old)) o on o.key = n.key
    where n.value is distinct from o.value
      and n.key not in ('updated_at','last_audit_attempt_at','last_verified_at');
    if cardinality(v_fields) > 0 then
      insert into public.audit_logs (producer_id, action, old_status, new_status, reason, source, actor, changed_fields)
      values (new.id, case when new.status is distinct from old.status then 'STATUS_CHANGED' else 'UPDATED' end,
              old.status, new.status, new.status_reason, v_source, v_actor, v_fields);
    end if;
  end if;
  return null;
end $$;
create trigger producers_log after insert or update or delete on public.producers
  for each row execute function public.log_producer();

-- Seul chemin prévu pour changer un statut
create function public.change_status(p_id bigint, p_status public.producer_status, p_reason text, p_source text, p_actor text)
returns void language plpgsql set search_path = '' as $$
begin
  if p_actor not in ('ROBOT','ADMIN') or coalesce(btrim(p_reason), '') = '' then raise exception 'EGP_BAD_CALL'; end if;
  perform set_config('egp.actor', p_actor, true);
  perform set_config('egp.source', coalesce(p_source, ''), true);
  update public.producers set status = p_status, status_reason = p_reason where id = p_id;
  if not found then raise exception 'EGP_NOT_FOUND'; end if;
  perform set_config('egp.actor', '', true);
  perform set_config('egp.source', '', true);
end $$;

-- 5.11 Audit : au plus un échec compté par mois civil, suspension au troisième (R13)
create function public.record_read_failure(p_id bigint) returns smallint
language plpgsql set search_path = '' as $$
declare
  v_month date := date_trunc('month', now() at time zone 'UTC')::date;
  v_strikes smallint;
  v_status public.producer_status;
begin
  update public.producers set
    dead_link_strikes = dead_link_strikes + case when last_strike_month is distinct from v_month then 1 else 0 end,
    last_strike_month = v_month, last_audit_attempt_at = now()
  where id = p_id returning dead_link_strikes, status into v_strikes, v_status;
  if v_strikes >= 3 and v_status = 'PUBLISHED' then
    perform public.change_status(p_id, 'SUSPENDED', 'SITE_UNREACHABLE', 'audit', 'ROBOT');
  end if;
  return v_strikes;
end $$;

create function public.record_read_success(p_id bigint) returns void
language sql set search_path = '' as $$
  update public.producers set dead_link_strikes = 0, last_strike_month = null,
    last_audit_attempt_at = now(), last_verified_at = now() where id = p_id;
$$;

-- 5.12 Doublons à moins de 200 mètres
create function public.nearby_producers(p_lat double precision, p_lng double precision, p_meters double precision default 200)
returns table (id bigint, farm_name text, meters double precision)
language sql stable set search_path = '' as $$
  select p.id, p.farm_name,
         extensions.st_distance(p.location, extensions.st_setsrid(extensions.st_makepoint(p_lng, p_lat), 4326)::extensions.geography)
  from public.producers p
  where extensions.st_dwithin(p.location, extensions.st_setsrid(extensions.st_makepoint(p_lng, p_lat), 4326)::extensions.geography, p_meters)
  order by 3;
$$;

-- 5.13 Vues d'export, dans un schéma non exposé par l'API
create schema export;

create view export.public_producers as
select p.id, p.slug, p.farm_name, p.country_code, p.nuts2_code, r.name as region_name, p.commune, p.postal_code, p.address,
  extensions.st_y(p.location::extensions.geometry) as lat, extensions.st_x(p.location::extensions.geometry) as lng,
  p.website_url, p.public_email, p.public_phone, p.source_language, p.species, p.species_other, p.breeds,
  p.products, p.products_other, p.diet_details, p.grazing_practices, p.farming_modes, p.finishing_protocol,
  p.direct_sale, p.online_order, p.delivery, p.delivery_info, p.sales_points, p.opening_hours, p.stock_out_until,
  p.farm_stay, p.farm_stay_types, p.farm_stay_url, p.translations, p.validation_mode,
  p.last_verified_at, p.last_written_confirmation_at, p.published_at,
  (select coalesce(jsonb_agg(jsonb_build_object('kind', e.kind, 'species', e.species_code, 'supports', e.supports,
      'url', e.source_url, 'quote', e.quote, 'language', e.quote_language, 'label', l.name,
      'confirmed_at', e.last_confirmed_at) order by e.last_confirmed_at desc), '[]')
   from public.evidence e left join public.labels l on l.id = e.label_id
   where e.producer_id = p.id and e.verified_verbatim and e.revoked_at is null
     and e.last_confirmed_at > now() - interval '7 years') as evidence
from public.producers p left join public.regions r on r.nuts2_code = p.nuts2_code
where p.status = 'PUBLISHED';

create view export.badges as
select slug, status = 'PUBLISHED' as active from public.producers where status in ('PUBLISHED','SUSPENDED');

create view export.country_stats as
select c.country_code,
  (select count(*) from public.producers p where p.country_code = c.country_code and p.status = 'PUBLISHED') as published,
  (select count(*) from public.producers p where p.country_code = c.country_code and exists
     (select 1 from public.ai_readings a where a.producer_id = p.id)) as analysed,
  count(*) as regions_total,
  count(*) filter (where exists (select 1 from public.exploration_queue q where q.nuts2_code = c.nuts2_code)
    and not exists (select 1 from public.exploration_queue q where q.nuts2_code = c.nuts2_code and q.last_explored_at is null)) as regions_explored
from public.regions c group by c.country_code;

-- 5.14 Suppression d'un profil : les empreintes sont calculées par le programme appelant
create function public.erase_producer(p_id bigint, p_email_hash text, p_domain_hash text)
returns void language plpgsql set search_path = '' as $$
begin
  perform set_config('egp.actor', 'ADMIN', true);
  insert into public.suppression_list (value_hash, kind, reason)
  select v.h, v.k, 'ERASURE' from (values (p_email_hash, 'EMAIL'), (p_domain_hash, 'DOMAIN')) as v(h, k)
  where v.h is not null on conflict (value_hash) do nothing;
  delete from public.user_feedback where producer_id = p_id and kind <> 'PROFILE_DELETION';
  delete from public.producers where id = p_id;
  perform set_config('egp.actor', '', true);
end $$;

-- 5.15 Sécurité : deux rôles aux droits limités, RLS sur toutes les tables
create role egp_robot login;     -- mot de passe défini à part, jamais dans ce fichier
create role egp_worker login;

do $$
declare t text;
begin
  for t in select tablename from pg_tables where schemaname = 'public' loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public', t);
    execute format('create policy robot_access on public.%I to egp_robot using (true) with check (true)', t);
  end loop;
end $$;
revoke all on schema export from public;
revoke create on schema public from public;
revoke execute on all functions in schema public from public;

grant usage on schema public, extensions, export to egp_robot;
grant usage on schema public, extensions to egp_worker;

-- Robots : lecture et écriture des données, sans pouvoir changer la structure ni effacer une ferme
grant select, insert, update on all tables in schema public to egp_robot;
grant delete on public.evidence_texts, public.search_logs, public.magic_links to egp_robot;
revoke insert, update on public.quota_limits, public.app_settings, public.regions from egp_robot;
revoke update on public.audit_logs from egp_robot;
grant select on all tables in schema export to egp_robot;
grant execute on all functions in schema public to egp_robot;
revoke execute on function public.erase_producer(bigint, text, text) from egp_robot;

-- Worker : formulaires et administration, table par table
grant select, insert, update, delete on public.producers, public.evidence, public.user_feedback to egp_worker;
grant select, insert, update on public.labels, public.sources, public.magic_links to egp_worker;
grant select, insert on public.audit_logs, public.search_logs, public.suppression_list,
  public.evidence_files, public.exploration_queue to egp_worker;
grant select, update on public.app_settings, public.worker_state to egp_worker;
grant select on public.contact_history, public.ai_readings, public.evidence_texts, public.regions,
  public.quota_limits, public.api_quotas, public.search_runs, public.search_expressions to egp_worker;
grant execute on function public.change_status(bigint, public.producer_status, text, text, text),
  public.erase_producer(bigint, text, text),
  public.nearby_producers(double precision, double precision, double precision) to egp_worker;

do $$
declare t text;
begin
  foreach t in array array['producers','evidence','user_feedback','labels','sources','magic_links','audit_logs',
    'search_logs','suppression_list','evidence_files','exploration_queue','app_settings','worker_state',
    'contact_history','ai_readings','evidence_texts','regions','quota_limits','api_quotas','search_runs','search_expressions'] loop
    execute format('create policy worker_access on public.%I to egp_worker using (true) with check (true)', t);
  end loop;
end $$;

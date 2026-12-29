// Modèles partagés — alignés sur db/migrations/0001_init.sql et automation/qualification/models.py.
// Aucune donnée réelle ici (R14, R20).

export type ProducerStatus =
  | 'CANDIDATE'
  | 'PENDING_EMAIL'
  | 'PUBLISHED'
  | 'REJECTED'
  | 'SUSPENDED';

export type ValidationMode =
  | 'EXPLICIT_WEB_PROOF'
  | 'EMAIL_CONFIRMED'
  | 'STRICT_LABEL_CERTIFIED';

export type SpeciesCode = 'BOVIN' | 'OVIN' | 'CAPRIN' | 'AUTRE_HERBIVORE';
export type ProductCode = 'VIANDE' | 'LAIT' | 'FROMAGE' | 'AUTRE_PRODUIT';
export type GrainPolicy = 'STRICTLY_FORBIDDEN' | 'TOLERATED_OR_ALLOWED' | 'UNKNOWN';
export type EmailVerdict =
  | 'CONFIRMED_100_GRASS'
  | 'USES_GRAIN_REJECTED'
  | 'AMBIGUOUS_NEEDS_HUMAN';
export type QueueStatus = 'TODO' | 'IN_PROGRESS' | 'COMPLETED';
export type TriState = 'YES' | 'NO' | 'UNKNOWN';
export type QualificationCase = 'A' | 'B' | 'C' | 'REVIEW';

export type FarmingMode =
  | 'PATURAGE_TOUTE_ANNEE'
  | 'PATURAGE_SAISONNIER'
  | 'PATURAGE_TOURNANT'
  | 'PRAIRIE_PERMANENTE';
export type FarmStayType = 'CHAMBRE_HOTES' | 'GITE' | 'CAMPING';
export type LocationSource = 'NOMINATIM' | 'ADMIN' | 'SOURCE';

export type FeedbackKind =
  | 'CRITERIA_BREACH'
  | 'CLOSED'
  | 'CORRECTION'
  | 'DIET_CHANGE'
  | 'NEW_PRODUCER'
  | 'REGISTER_MY_FARM'
  | 'PROFILE_DELETION'
  | 'REEVALUATION'
  | 'IDEA';
export type FeedbackState = 'NEW' | 'IN_REVIEW' | 'ACCEPTED' | 'REFUSED' | 'SPAM' | 'DUPLICATE';
export type Actor = 'ROBOT' | 'ADMIN' | 'PRODUCER';

export interface SalesPoint {
  name?: string;
  address?: string;
  url?: string;
  [key: string]: unknown;
}

export interface TranslationBundle {
  [lang: string]: Record<string, string>;
}

/** Ligne complète de public.producers (usage interne / admin uniquement). */
export interface Producer {
  id: number;
  slug: string;
  farm_name: string;
  normalized_name: string;
  country_code: string;
  nuts2_code: string | null;
  commune: string | null;
  postal_code: string | null;
  address: string | null;
  location: { type: 'Point'; coordinates: [number, number] } | null;
  location_source: LocationSource | null;
  website_url: string | null;
  website_domain: string | null;
  website_content_hash: string | null;
  public_email: string | null;
  public_phone: string | null;
  email_source_url: string | null;
  source_language: string | null;
  species: SpeciesCode[];
  species_other: string | null;
  breeds: string[];
  products: ProductCode[];
  products_other: string | null;
  diet_details: string | null;
  grazing_practices: string | null;
  farming_modes: FarmingMode[];
  finishing_protocol: string | null;
  direct_sale: TriState;
  online_order: TriState;
  delivery: TriState;
  delivery_info: string | null;
  sales_points: SalesPoint[];
  opening_hours: string | null;
  stock_out_until: string | null;
  farm_stay: TriState;
  farm_stay_types: FarmStayType[];
  farm_stay_url: string | null;
  translations: TranslationBundle;
  validation_mode: ValidationMode | null;
  status: ProducerStatus;
  status_reason: string | null;
  review_required: boolean;
  review_reason: string | null;
  priority_score: number;
  dead_link_strikes: number;
  last_strike_month: string | null;
  last_verified_at: string | null;
  last_audit_attempt_at: string | null;
  last_written_confirmation_at: string | null;
  discovery_source: string | null;
  published_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface EvidenceItem {
  kind: ValidationMode;
  species: SpeciesCode | null;
  supports: Array<'F1' | 'F2' | 'F3'>;
  url: string | null;
  quote: string;
  language: string;
  label: string | null;
  confirmed_at: string;
}

/** Entrée de /data/producers.json (05 §4) : ni e-mail, ni téléphone, ni adresse, ni citation. */
export interface PublicProducer {
  slug: string;
  farm_name: string;
  country_code: string;
  nuts2_code: string | null;
  region_name: string | null;
  commune: string | null;
  lat: number | null;
  lng: number | null;
  species: SpeciesCode[];
  products: ProductCode[];
  farming_modes: FarmingMode[];
  direct_sale: TriState;
  online_order: TriState;
  delivery: TriState;
  farm_stay: TriState;
  farm_stay_types: FarmStayType[];
  validation_mode: ValidationMode | null;
  label_names: string[];
  last_verified_at: string | null;
  last_written_confirmation_at: string | null;
  published_at: string | null;
  stock_out_until: string | null;
}

/** Fiche complète exportée depuis export.public_producers pour fabriquer la page HTML. */
export interface PublicProducerDetail {
  id: number;
  slug: string;
  farm_name: string;
  country_code: string;
  nuts2_code: string | null;
  region_name: string | null;
  commune: string | null;
  postal_code: string | null;
  address: string | null;
  lat: number | null;
  lng: number | null;
  website_url: string | null;
  public_email: string | null;
  public_phone: string | null;
  source_language: string | null;
  species: SpeciesCode[];
  species_other: string | null;
  breeds: string[];
  products: ProductCode[];
  products_other: string | null;
  diet_details: string | null;
  grazing_practices: string | null;
  farming_modes: FarmingMode[];
  finishing_protocol: string | null;
  direct_sale: TriState;
  online_order: TriState;
  delivery: TriState;
  delivery_info: string | null;
  sales_points: SalesPoint[];
  opening_hours: string | null;
  stock_out_until: string | null;
  farm_stay: TriState;
  farm_stay_types: FarmStayType[];
  farm_stay_url: string | null;
  translations: TranslationBundle;
  validation_mode: ValidationMode;
  last_verified_at: string | null;
  last_written_confirmation_at: string | null;
  published_at: string | null;
  evidence: EvidenceItem[];
}

export interface CountryStats {
  published: number;
  analysed: number;
  regions_total: number;
  regions_explored: number;
}

export interface Stats {
  generated_at: string | null;
  published_total: number;
  by_country: Record<string, number | CountryStats>;
  by_region: Record<string, number>;
  by_validation_mode: Partial<Record<ValidationMode, number>> & Record<string, number>;
  regions_total: number;
  regions_explored: number;
  analysed_total: number;
}

export interface Region {
  nuts2_code: string;
  country_code: string;
  name: string;
  languages: string[];
}

/** Sortie JSON stricte attendue de l'IA (02 §10). */
export interface AiSpeciesAssessment {
  species_code: SpeciesCode;
  breeds: string[];
  diet_grass_hay_only: TriState;
  no_grain_no_concentrate: TriState;
  covers_whole_life_and_finishing: TriState;
  finishing_description: string | null;
}

export interface AiDisqualifyingItem {
  item: 'CEREALES' | 'MAIS' | 'SOJA' | 'CONCENTRES' | 'PULPES' | 'AUTRE';
  species_code: SpeciesCode | null;
  quote: string;
  url: string;
}

export interface AiQuote {
  supports: Array<'F1' | 'F2' | 'F3'>;
  species_code: SpeciesCode | null;
  quote: string;
  url: string;
}

export interface AiOutput {
  is_eu_livestock_farm: boolean;
  farm_name: string | null;
  source_language: string;
  species: AiSpeciesAssessment[];
  disqualifying_items: AiDisqualifyingItem[];
  quotes: AiQuote[];
  open_points: Array<'COMPLEMENT_A_PRECISER' | 'FERME_MIXTE'>;
  contradiction: boolean;
  proposed_case: QualificationCase;
}

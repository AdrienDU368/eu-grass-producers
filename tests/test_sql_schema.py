"""03 §10 : tests statiques du schéma SQL + logique miroir (sans PostgreSQL)."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from automation.auditing.website_audit import AuditState, apply_read_failure, is_proof_expired
from automation.core.quota_manager import QuotaManager
from automation.email.email_sender import contact_allowed

ROOT = Path(__file__).resolve().parent.parent
SQL = (ROOT / "db" / "migrations" / "0001_init.sql").read_text(encoding="utf-8").lower()

EXPECTED_TABLES = {
    "app_settings", "regions", "labels", "producers", "evidence", "evidence_texts",
    "evidence_files", "ai_readings", "suppression_list", "contact_history",
    "magic_links", "sources", "exploration_queue", "search_expressions",
    "search_runs", "user_feedback", "search_logs", "worker_state",
    "quota_limits", "api_quotas", "audit_logs",
}


def test_toutes_les_tables_presentes():
    found = set(re.findall(r"create table public\.(\w+)", SQL))
    assert EXPECTED_TABLES <= found, EXPECTED_TABLES - found
    assert len(found) == 21


def test_rls_sur_toutes_les_tables():
    assert "enable row level security" in SQL
    assert "robot_access" in SQL
    assert "worker_access" in SQL
    listed = set(re.findall(r"'(producers|evidence|user_feedback|labels|sources|magic_links|"
                            r"audit_logs|search_logs|suppression_list|evidence_files|"
                            r"exploration_queue|app_settings|worker_state|contact_history|"
                            r"ai_readings|evidence_texts|regions|quota_limits|api_quotas|"
                            r"search_runs|search_expressions)'", SQL))
    assert EXPECTED_TABLES <= listed


def test_roles():
    assert "create role egp_robot" in SQL
    assert "create role egp_worker" in SQL
    assert "revoke execute on function public.erase_producer" in SQL
    assert "revoke insert, update on public.quota_limits, public.app_settings, public.regions from egp_robot" in SQL


def test_triggers_et_fonctions():
    for fn in ("guard_producer", "enforce_contact_rules", "consume_quota"):
        assert f"function public.{fn}" in SQL, fn
    assert "create trigger producers_guard" in SQL
    assert "create trigger contact_rules" in SQL
    assert "create function public.record_read_failure" in SQL
    assert "create function public.record_read_success" in SQL
    assert "create function public.change_status" in SQL
    assert "create function public.erase_producer" in SQL
    assert "create function public.nearby_producers" in SQL


def test_vues_export():
    for view in ("export.public_producers", "export.badges", "export.country_stats"):
        assert f"create view {view}" in SQL
    assert "where p.status = 'published'" in SQL


def test_postgis_dans_extensions():
    assert "create schema if not exists extensions" in SQL
    assert "create extension if not exists postgis with schema extensions" in SQL
    assert "extensions.geography" in SQL
    assert "extensions.st_dwithin" in SQL


def test_transitions_autorisees():
    for transition in ("candidate>published", "candidate>pending_email",
                         "candidate>rejected", "pending_email>published",
                         "pending_email>rejected", "published>suspended",
                         "suspended>published", "suspended>pending_email",
                         "suspended>rejected", "rejected>candidate"):
        assert transition in SQL, transition
    assert "egp_forbidden_transition" in SQL
    assert "egp_admin_only" in SQL


def test_publication_exige_preuves():
    for code in ("egp_p1_species", "egp_p2_finishing", "egp_p3_validation_mode",
                 "egp_p6_review", "egp_p7_auto_publish_off", "egp_p7_double_reading"):
        assert code in SQL, code
    assert "interval '7 years'" in SQL
    assert "f1','f2','f3" in SQL
    assert "'strictly_forbidden'" in SQL


def test_regles_contact_et_audit():
    assert "interval '5 years'" in SQL
    assert "egp_contact_5_years" in SQL
    assert "egp_contact_opt_out" in SQL
    assert "kind <> 'verification'" in SQL  # magic link hors règle 5 ans
    assert "egp_audit_append_only" in SQL
    assert "last_strike_month is distinct from v_month" in SQL
    assert "site_unreachable" in SQL


def test_quotas_80_pourcent():
    assert "internal_cap <= free_limit * 0.8" in SQL
    assert "('gemini','requests','day',500,400)" in SQL
    assert "('firecrawl','pages','day',null,25)" in SQL


def test_reglages_par_defaut_fermes():
    assert "('auto_publish_enabled', 'false')" in SQL
    assert "('email_sending_enabled', 'false')" in SQL


def test_journal_sans_valeurs_personnelles():
    assert "seuls les noms des champs modifiés sont notés" in SQL
    assert "changed_fields" in SQL


# --- logique miroir -------------------------------------------------------
def test_miroir_consume_quota_plafond():
    qm = QuotaManager()
    for _ in range(40):  # plafond OpenRouter = 40/jour
        assert qm.reserve("OPENROUTER", "REQUESTS", 1)
    assert qm.reserve("OPENROUTER", "REQUESTS", 1) is False
    assert qm.reserve("OPENROUTER", "REQUESTS", 1) is False  # compteur inchangé au refus


def test_miroir_5_ans_et_magic_link():
    now = datetime(2030, 6, 1, tzinfo=timezone.utc)
    recent = [datetime(2029, 1, 1, tzinfo=timezone.utc)]
    assert contact_allowed(recent, now) is False
    assert contact_allowed(recent, now, kind="MAGIC_LINK") is True


def test_miroir_3_mois_distincts():
    state = AuditState(producer_id=3)
    apply_read_failure(state, datetime(2027, 1, 10, tzinfo=timezone.utc))
    apply_read_failure(state, datetime(2027, 1, 20, tzinfo=timezone.utc))
    assert state.strikes == 1 and state.status == "PUBLISHED"
    apply_read_failure(state, datetime(2027, 2, 1, tzinfo=timezone.utc))
    apply_read_failure(state, datetime(2027, 3, 1, tzinfo=timezone.utc))
    assert state.strikes == 3 and state.status == "SUSPENDED"


def test_miroir_preuve_7_ans():
    confirmed = datetime(2020, 1, 1, tzinfo=timezone.utc)
    assert is_proof_expired(confirmed, datetime(2026, 12, 31, tzinfo=timezone.utc)) is False
    assert is_proof_expired(confirmed, datetime(2027, 1, 2, tzinfo=timezone.utc)) is True

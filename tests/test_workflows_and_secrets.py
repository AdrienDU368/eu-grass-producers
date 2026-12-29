"""Workflows GitHub Actions (04 §1.1, §15) et balayage secrets/données (R14, 04 §17-8)."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"

EXPECTED = {
    "01_drip_discovery.yml": ("17 1,7,13,19 * * *", True),
    "02_periodic_audit.yml": ("43 4 * * *", False),
    "03_email_pipeline.yml": ("23 6,15 * * *", False),
    "04_community_and_product_analyst.yml": ("37 17 * * 0", False),
    "05_backup.yml": ("11 2 * * 1", False),
    "06_publish.yml": (None, False),
    "07_monthly_labels.yml": ("31 3 2 * *", False),
}
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def _text(name: str) -> str:
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def test_les_7_workflows_existent():
    assert sorted(p.name for p in WORKFLOWS.glob("*.yml")) == sorted(EXPECTED)


def test_chronologies_imposees():
    for name, (cron, _w) in EXPECTED.items():
        if cron:
            assert f"cron: '{cron}'" in _text(name), name


def test_publish_dispatch():
    text = _text("06_publish.yml")
    assert "workflow_dispatch" in text
    assert "repository_dispatch" in text


def test_email_dispatch():
    assert "workflow_dispatch" in _text("03_email_pipeline.yml")


def test_garde_fous_communs():
    for name in EXPECTED:
        text = _text(name)
        assert "timeout-minutes: 40" in text, name
        assert "concurrency:" in text, name
        assert "python-version" in text and "3.12" in text, name
        assert 'ALLOW_PAID_FALLBACKS: "false"' in text, name
        assert "upload-artifact" not in text, name
        # actions épinglées sur un SHA complet
        for action in re.findall(r"uses:\s*(\S+)", text):
            ref = action.rsplit("@", 1)[-1]
            assert SHA_RE.match(ref), f"{name}: {action}"


def test_permissions_minimales():
    for name, (_cron, write_ok) in EXPECTED.items():
        text = _text(name)
        if write_ok:
            assert "contents: write" in text, name
        else:
            assert "contents: write" not in text, name
            assert "contents: read" in text, name


def test_secrets_uniquement_depuis_secrets():
    allowed = r"(DATABASE_URL_ROBOT|DATABASE_URL_OWNER_DIRECT|GEMINI_API_KEY|GROQ_API_KEY|OPENROUTER_API_KEY|BRIGHT_DATA_API_KEY|EXA_API_KEY|TAVILY_API_KEY|FIRECRAWL_API_KEY|SMTP_HOST|SMTP_USER|SMTP_PASSWORD|IMAP_HOST|IMAP_USER|IMAP_PASSWORD|CLOUDFLARE_API_TOKEN|CLOUDFLARE_ACCOUNT_ID|HASH_PEPPER|BACKUP_PASSPHRASE|BACKUP_REPO_TOKEN|HEARTBEAT_URL|ADMIN_EMAIL)"
    for path in WORKFLOWS.glob("*.yml"):
        text = path.read_text(encoding="utf-8")
        for found in re.findall(r"\$\{\{\s*secrets\.([A-Z_]+)\s*\}\}", text):
            assert re.fullmatch(allowed, found), f"{path.name}: secret inattendu {found}"
        # aucun secret en clair : pas de valeur après « KEY: » hors interpolation
        for line in text.splitlines():
            if re.search(r"(API_KEY|PASSWORD|TOKEN|PASSPHRASE)\s*:", line):
                assert "${{" in line, f"{path.name}: {line.strip()}"


def test_modules_appeles_par_workflows():
    modules = {
        "01_drip_discovery.yml": "automation.discovery.regional_search",
        "02_periodic_audit.yml": "automation.auditing.website_audit",
        "03_email_pipeline.yml": "automation.email.email_sender",
        "04_community_and_product_analyst.yml": "automation.community.weekly_analyst",
        "05_backup.yml": "automation.backup.backup",
        "06_publish.yml": "automation.publishing.export_site_data",
        "07_monthly_labels.yml": "automation.auditing.label_audit",
    }
    for name, module in modules.items():
        assert f"python -m {module}" in _text(name), name


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SECRET_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"sk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}"),
    re.compile(r"(?i)(password|api[_-]?key|secret)\s*[:=]\s*['\"][^'\"]{8,}['\"]"),
]
ALLOWED_EMAIL_DOMAINS = ("example.invalid", "b.invalid", "exemple.invalid", "invalid")


def test_aucun_secret_ni_email_reel_dans_le_depot_code():
    scan_roots = [ROOT / "automation", ROOT / "tests", WORKFLOWS]
    checked = 0
    for root in scan_roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix not in {".py", ".yml", ".txt", ".md"}:
                continue
            if path.name == "test_workflows_and_secrets.py":
                continue  # ce fichier contient les motifs de recherche eux-mêmes
            text = path.read_text(encoding="utf-8", errors="ignore")
            checked += 1
            for email in EMAIL_RE.findall(text):
                domain = email.rsplit("@", 1)[-1]
                assert domain in ALLOWED_EMAIL_DOMAINS or domain.endswith(".invalid"), \
                    f"{path.relative_to(ROOT)}: courriel suspect {email}"
            for pattern in SECRET_PATTERNS:
                for hit in pattern.findall(text):
                    if isinstance(hit, tuple):
                        hit = " ".join(hit)
                    # les clés « fictives » de test contiennent le mot fictif
                    segment = text[max(0, text.find(hit) - 40):text.find(hit) + len(hit) + 40]
                    assert "fictif" in segment.lower() or "fictive" in segment.lower(), \
                        f"{path.relative_to(ROOT)}: secret suspect"
    assert checked > 20

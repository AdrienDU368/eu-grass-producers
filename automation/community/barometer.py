"""Observatoire/baromètre trimestriel (04, communauté).

Seuil de publication : 30 fermes analysées. En dessous, « échantillon insuffisant » :
aucun classement. Exports CSV/SVG avec mention de la source.
"""
from __future__ import annotations

import csv
import html
import io

MIN_ANALYSED = 30
SOURCE_MENTION = ("Source : EU Grass Producers — fermes analysées et vérifiées ; "
                  "ces chiffres ne décrivent pas toutes les fermes d'Europe.")


def build_barometer(stats: dict) -> dict:
    """stats: {country_code: {published, analysed, regions_total, regions_explored}}"""
    analysed = sum(int(v.get("analysed") or 0) for v in stats.values())
    published = sum(int(v.get("published") or 0) for v in stats.values())
    sufficient = analysed >= MIN_ANALYSED
    return {
        "analysed_total": analysed,
        "published_total": published,
        "sufficient_sample": sufficient,
        "publication_rate": (published / analysed) if analysed else 0.0,
        "by_country": sorted(stats.items()),
        "mention": SOURCE_MENTION if sufficient else (
            "Échantillon insuffisant : moins de 30 fermes analysées. " + SOURCE_MENTION),
    }


def barometer_to_csv(barometer: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["pays", "fermes publiees", "fermes analysees",
                     "regions", "regions explorees"])
    for code, v in barometer["by_country"]:
        writer.writerow([code, v.get("published", 0), v.get("analysed", 0),
                         v.get("regions_total", 0), v.get("regions_explored", 0)])
    writer.writerow([])
    writer.writerow([barometer["mention"]])
    return out.getvalue()


def barometer_to_svg(barometer: dict, *, width: int = 720, row_height: int = 26) -> str:
    rows = barometer["by_country"]
    height = 64 + max(1, len(rows)) * row_height + 40
    max_val = max([int(v.get("analysed") or 0) for _c, v in rows] + [1])
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="12" y="24" font-family="sans-serif" font-size="16">'
        "EU Grass Producers — fermes analysées par pays</text>",
    ]
    y = 44
    for code, values in rows:
        val = int(values.get("analysed") or 0)
        bar_w = int((width - 220) * val / max_val)
        parts.append(
            f'<text x="12" y="{y + 14}" font-family="sans-serif" font-size="12">'
            f'{html.escape(str(code))}</text>'
            f'<rect x="56" y="{y}" width="{bar_w}" height="16" fill="#2e6b34"/>'
            f'<text x="{64 + bar_w}" y="{y + 14}" font-family="sans-serif" '
            f'font-size="12">{val}</text>'
        )
        y += row_height
    parts.append(
        f'<text x="12" y="{height - 12}" font-family="sans-serif" font-size="11">'
        f'{html.escape(barometer["mention"], quote=False)}</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)

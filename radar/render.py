"""Genera el boletín (Markdown para Kit/MailerLite/LinkedIn), el archivo web (HTML) y el JSON feed."""
from __future__ import annotations

import html
import json
from datetime import date
from pathlib import Path
from .sources import Item

BRAND = "Normativa Lab"
NORM_LABELS = {"dec-833": "Decisión 833 (NSO cosméticos)", "rta-2310": "RTA etiquetado cosméticos", "iso-22716": "BPM cosméticos", "dec-706": "Decisión 706 (higiene doméstica)", "dec-677": "Decreto 677 (medicamentos)", "dec-3249": "Suplementos dietarios", "dec-4725": "Dispositivos médicos"}


def week_label(d: date) -> str:
    return f"semana del {d.strftime('%d/%m/%Y')}"


def markdown(items: list[Item], noise: list[Item], errors: dict[str, str], d: date, intro_text: str = "") -> str:
    out = [f"# Radar regulatorio · {week_label(d)}", "", f"*{BRAND} · novedades del INVIMA, MinSalud y la Comunidad Andina que afectan a cosméticos, medicamentos, dispositivos, suplementos, alimentos e higiene doméstica.*", ""]
    if intro_text:
        out += [intro_text, ""]
    if not items:
        out += ["Esta semana no se detectaron novedades regulatorias relevantes en las fuentes monitoreadas.", ""]
    for it in items:
        out.append(f"## {it.title}")
        meta = f"{it.source}" + (f" · {it.date}" if it.date else "")
        if it.tags:
            meta += " · " + ", ".join(it.tags)
        out.append(f"*{meta}*")
        out.append("")
        body = it.summary or ""
        if body:
            out.append(body)
            out.append("")
        if it.norms:
            out.append("**Normas de la biblioteca que podrían requerir revisión:** " + ", ".join(NORM_LABELS.get(n, n) for n in it.norms))
            out.append("")
        out.append(f"[Ver fuente oficial]({it.url})")
        out.append("")
    if noise:
        out += ["---", "", "**Otras publicaciones de las fuentes (no regulatorias o de menor relevancia):**", ""]
        out += [f"- [{it.title}]({it.url}) · {it.source}" for it in noise[:15]]
        out.append("")
    if errors:
        out += ["---", "", "**Fuentes que no respondieron esta semana:** " + ", ".join(f"{k} ({v[:60]}…)" for k, v in errors.items()), ""]
    out += ["---", "", f"Boletín generado automáticamente por el Radar Regulatorio de {BRAND} y revisado por una persona antes de enviarse. No constituye asesoría legal."]
    return "\n".join(out)


def html_archive(editions: list[dict]) -> str:
    """Página estática con todas las ediciones (la más reciente primero)."""
    parts = [
        "<!doctype html><html lang='es'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
        f"<title>Radar regulatorio · {BRAND}</title>",
        "<style>body{margin:0;font-family:Inter,system-ui,sans-serif;color:#1A2233;background:#F5F7FB}header{background:#0F1B33;color:#fff;padding:32px 24px}main{max-width:820px;margin:0 auto;padding:24px}article{background:#fff;border:1px solid #E3E8F0;border-radius:14px;padding:24px;margin:0 0 20px}h1{margin:0;font-size:28px}h2{font-size:20px;color:#0F1B33;margin:0 0 4px}h3{font-size:16px;margin:18px 0 4px}.meta{color:#4A5568;font-size:13px}.tag{display:inline-block;background:#E8EFFF;color:#1443C2;border-radius:999px;padding:2px 10px;font-size:12px;margin-right:6px}a{color:#1E5EFF}.norms{font-size:13px;color:#4A5568}</style></head><body>",
        f"<header><h1>Radar regulatorio</h1><p>{BRAND} · novedades sanitarias de Colombia y la Comunidad Andina, cada semana.</p></header><main>",
    ]
    for ed in editions:
        parts.append(f"<article><h2>Semana del {html.escape(ed['date'])}</h2><p class='meta'>{len(ed['items'])} novedades relevantes</p>")
        if ed.get("intro"):
            parts.append(f"<p>{html.escape(ed['intro'])}</p>")
        for it in ed["items"]:
            tags = "".join(f"<span class='tag'>{html.escape(t)}</span>" for t in it.get("tags", []))
            norms = ", ".join(NORM_LABELS.get(n, n) for n in it.get("norms", []))
            parts.append(f"<h3><a href='{html.escape(it['url'])}' target='_blank' rel='noreferrer'>{html.escape(it['title'])}</a></h3><p class='meta'>{html.escape(it['source'])}{' · ' + it['date'] if it.get('date') else ''}</p><p>{tags}</p>")
            if it.get("summary"):
                parts.append(f"<p>{html.escape(it['summary'])}</p>")
            if norms:
                parts.append(f"<p class='norms'>Normas que podrían requerir revisión: {html.escape(norms)}</p>")
        parts.append("</article>")
    parts.append(f"<p class='meta'>Generado automáticamente y revisado por una persona. No constituye asesoría legal. © {BRAND}</p></main></body></html>")
    return "".join(parts)


def write_outputs(out_dir: Path, d: date, items: list[Item], noise: list[Item], errors: dict[str, str], intro_text: str) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"boletin-{d.isoformat()}.md"
    md_path.write_text(markdown(items, noise, errors, d, intro_text), encoding="utf-8")
    edition = {"date": d.isoformat(), "intro": intro_text, "items": [it.to_dict() for it in items], "noise": [it.to_dict() for it in noise], "errors": errors}
    feed_path = out_dir / "feed.json"
    editions = json.loads(feed_path.read_text(encoding="utf-8")) if feed_path.exists() else []
    editions = [e for e in editions if e["date"] != d.isoformat()]
    editions.insert(0, edition)
    editions = editions[:52]
    feed_path.write_text(json.dumps(editions, ensure_ascii=False, indent=1), encoding="utf-8")
    html_path = out_dir / "index.html"
    html_path.write_text(html_archive(editions), encoding="utf-8")
    return {"markdown": md_path, "feed": feed_path, "html": html_path}

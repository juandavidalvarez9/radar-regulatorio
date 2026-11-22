"""Fuentes del radar regulatorio.

Cada fuente devuelve una lista de Item con un id estable (para no repetir avisos),
título, URL, fecha (ISO o vacío) y un resumen corto cuando la fuente lo ofrece.
Las fuentes son deliberadamente tolerantes: si una página cambia de estructura,
el radar sigue funcionando con las demás y registra el error en el informe.
"""
from __future__ import annotations

import html
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Callable, Iterable

USER_AGENT = "RadarRegulatorio/1.0 (+https://normalab.com.co; boletín semanal de normativa sanitaria)"
TIMEOUT = 40


@dataclass
class Item:
    id: str
    source: str
    title: str
    url: str
    date: str = ""  # YYYY-MM-DD cuando se conoce
    summary: str = ""
    tags: list[str] = field(default_factory=list)
    norms: list[str] = field(default_factory=list)
    score: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


def fetch(url: str, retries: int = 2) -> str:
    """Descarga una URL como texto (UTF-8 tolerante)."""
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                raw = r.read()
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError:
                return raw.decode("latin-1", errors="replace")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:  # pragma: no cover - red
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"No se pudo descargar {url}: {last}")


# ---------------------------------------------------------------------------
# Utilidades de parseo
# ---------------------------------------------------------------------------
class _LinkParser(HTMLParser):
    """Extrae (href, texto) de todos los <a> de una página."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            text = re.sub(r"\s+", " ", "".join(self._text)).strip()
            self.links.append((self._href, text))
            self._href = None


def extract_links(page: str, base: str) -> list[tuple[str, str]]:
    p = _LinkParser()
    p.feed(page)
    out = []
    for href, text in p.links:
        if not href or href.startswith(("#", "javascript:", "mailto:")):
            continue
        if href.startswith("//"):
            href = "https:" + href
        elif href.startswith("/"):
            href = base.rstrip("/") + href
        elif not href.startswith("http"):
            href = base.rstrip("/") + "/" + href
        out.append((html.unescape(href), html.unescape(text)))
    return out


MONTHS = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}


def parse_date(text: str) -> str:
    """Reconoce fechas comunes en español e ISO/RFC; devuelve YYYY-MM-DD o ''."""
    if not text:
        return ""
    t = text.strip()
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        return m.group(0)
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", t)
    if m:
        return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    m = re.search(r"(\d{1,2})\s+de\s+([a-záé]+)\s+(?:de\s+)?(\d{4})", t, re.I)
    if m and m.group(2).lower() in MONTHS:
        return f"{m.group(3)}-{MONTHS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S %Z", "%d %b %Y"):
        try:
            return datetime.strptime(t[:31], fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return ""


def strip_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


# ---------------------------------------------------------------------------
# Fuentes
# ---------------------------------------------------------------------------
def invima_sala_de_prensa(page: str | None = None) -> list[Item]:
    """RSS de la sala de prensa del INVIMA (Odoo): comunicados, alertas, circulares anunciadas."""
    url = "https://www.invima.gov.co/blog/sala-de-prensa-13/feed"
    text = page if page is not None else fetch(url)
    root = ET.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    items: list[Item] = []
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for it in root.iter("item"):  # RSS 2.0
        link = (it.findtext("link") or "").strip()
        title = strip_html(it.findtext("title") or "")
        desc = strip_html(it.findtext("description") or "")[:400]
        date = parse_date(it.findtext("pubDate") or "")
        if link and title:
            items.append(Item(id=f"invima-prensa:{link.rstrip('/').split('-')[-1]}", source="INVIMA · Sala de prensa", title=title, url=link, date=date, summary=desc))
    if not items:  # Atom
        for e in root.findall("atom:entry", ns):
            link_el = e.find("atom:link", ns)
            link = (link_el.get("href") if link_el is not None else "") or ""
            title = strip_html(e.findtext("atom:title", default="", namespaces=ns))
            date = parse_date(e.findtext("atom:published", default="", namespaces=ns) or e.findtext("atom:updated", default="", namespaces=ns))
            desc = strip_html(e.findtext("atom:summary", default="", namespaces=ns) or e.findtext("atom:content", default="", namespaces=ns))[:400]
            if link and title:
                items.append(Item(id=f"invima-prensa:{link.rstrip('/').split('-')[-1]}", source="INVIMA · Sala de prensa", title=title, url=link, date=date, summary=desc))
    return items


def invima_comunicados(page: str | None = None) -> list[Item]:
    """Página de comunicados (listado HTML): toma enlaces a comunicados y circulares."""
    base = "https://www.invima.gov.co"
    text = page if page is not None else fetch(base + "/comunicados")
    items: list[Item] = []
    for href, label in extract_links(text, base):
        if re.search(r"/(comunicados?|blog/sala-de-prensa|biblioteca)/", href) and len(label) > 25:
            key = re.sub(r"[^a-z0-9]+", "-", href.lower())[-80:]
            items.append(Item(id=f"invima-com:{key}", source="INVIMA · Comunicados", title=label[:200], url=href, date=parse_date(label)))
    return _dedupe(items)


def invima_normograma_novedades(page: str | None = None) -> list[Item]:
    """Novedades normativas y jurisprudenciales del normograma del INVIMA."""
    base = "https://normograma.invima.gov.co"
    text = page if page is not None else fetch(base + "/compilacion/docs/novedades.html")
    items: list[Item] = []
    for href, label in extract_links(text, base):
        if re.search(r"/compilacion/docs/.+\.htm", href) and re.search(r"(resoluci|decreto|circular|decisi|ley|acuerdo)", label, re.I):
            key = href.rsplit("/", 1)[-1].replace(".htm", "")
            items.append(Item(id=f"normograma:{key}", source="INVIMA · Normograma (novedades)", title=label[:200], url=href, date=parse_date(label)))
    return _dedupe(items)


def can_gacetas(page: str | None = None) -> list[Item]:
    """Gaceta Oficial del Acuerdo de Cartagena: nuevas gacetas (PDF) publicadas."""
    base = "https://www.comunidadandina.org"
    text = page if page is not None else fetch(base + "/normativa-andina/gacetas/")
    items: list[Item] = []
    for href, label in extract_links(text, base):
        m = re.search(r"Gaceta[_ %]*(\d{4,5})", href, re.I)
        if m and href.lower().endswith(".pdf"):
            num = m.group(1)
            items.append(Item(id=f"can-gaceta:{num}", source="CAN · Gaceta Oficial", title=label or f"Gaceta Oficial N.º {num}", url=href, date=parse_date(label)))
    # Algunas versiones del sitio sirven la lista como JSON incrustado: buscar números de gaceta sueltos.
    if not items:
        for m in re.finditer(r"Gaceta_(\d{4,5})_[0-9a-f]+\.pdf", text):
            num = m.group(1)
            items.append(Item(id=f"can-gaceta:{num}", source="CAN · Gaceta Oficial", title=f"Gaceta Oficial N.º {num}", url=f"{base}/normativa-files/uploads/{m.group(0)}"))
    return _dedupe(items)


def minsalud_normativa(page: str | None = None) -> list[Item]:
    """Normativa reciente del Ministerio de Salud (listado HTML, tolerante)."""
    base = "https://www.minsalud.gov.co"
    text = page if page is not None else fetch(base + "/Normativa/Paginas/normativa.aspx")
    items: list[Item] = []
    for href, label in extract_links(text, base):
        if re.search(r"\.(pdf)$", href, re.I) and re.search(r"(resoluci|decreto|circular)", label, re.I):
            key = re.sub(r"[^a-z0-9]+", "-", href.lower())[-80:]
            items.append(Item(id=f"minsalud:{key}", source="MinSalud · Normativa", title=label[:200], url=href, date=parse_date(label)))
    return _dedupe(items)


def _dedupe(items: Iterable[Item]) -> list[Item]:
    seen, out = set(), []
    for it in items:
        if it.id not in seen:
            seen.add(it.id)
            out.append(it)
    return out


SOURCES: dict[str, Callable[[], list[Item]]] = {
    "invima_sala_de_prensa": invima_sala_de_prensa,
    "invima_comunicados": invima_comunicados,
    "invima_normograma_novedades": invima_normograma_novedades,
    "can_gacetas": can_gacetas,
    "minsalud_normativa": minsalud_normativa,
}


def run_all(only: Iterable[str] | None = None) -> tuple[list[Item], dict[str, str]]:
    """Ejecuta todas las fuentes; devuelve items y errores por fuente (nunca lanza)."""
    items: list[Item] = []
    errors: dict[str, str] = {}
    for name, fn in SOURCES.items():
        if only and name not in only:
            continue
        try:
            items.extend(fn())
        except Exception as e:  # noqa: BLE001 - informar y seguir
            errors[name] = str(e)[:300]
    return items, errors


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

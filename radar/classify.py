"""Clasificación por reglas: etiqueta cada novedad por sector, norma afectada y relevancia.

Las reglas son deliberadamente simples y auditables. El resumen en lenguaje natural
lo escribe el modelo (ver summarize.py) solo para los ítems relevantes.
"""
from __future__ import annotations

import re
from .sources import Item

# Palabras clave → etiqueta de sector. Se evalúan sobre título + resumen en minúsculas.
SECTOR_RULES: dict[str, list[str]] = {
    "cosméticos": ["cosmétic", "cosmetic", "nso", "notificación sanitaria obligatoria", "decisión 833", "etiquetado de productos cosméticos", "2310", "2540", "invimágil"],
    "medicamentos": ["medicament", "registro sanitario", "farmacovigilancia", "ctd", "biológic", "síntesis química", "biosimilar", "comisión revisora", "decreto 677", "falsificaci"],
    "dispositivos médicos": ["dispositivo", "tecnovigilancia", "reactivovigilancia", "equipo biomédico", "decreto 4725", "iec 60601"],
    "suplementos": ["suplemento dietario", "suplementos", "decreto 3249"],
    "alimentos": ["alimento", "bebida", "apme", "rotulado nutricional", "resolución 810", "2674"],
    "higiene doméstica": ["higiene doméstica", "absorbente", "decisión 706", "plaguicida de uso doméstico"],
    "tarifas y trámites": ["tarifa", "manual tarifario", "uvb", "oficina virtual", "invimágil", "trámite", "plataforma", "circular externa"],
    "comunidad andina": ["gaceta", "comunidad andina", "decisión", "resolución sgcan", "secretaría general"],
}

# Palabras clave → norma de la biblioteca del gestor que podría requerir actualización.
NORM_RULES: dict[str, list[str]] = {
    "dec-833": ["decisión 833", "833", "nso", "notificación sanitaria obligatoria", "cosmétic"],
    "rta-2310": ["2310", "2540", "etiquetado de productos cosméticos", "reglamento técnico andino"],
    "iso-22716": ["buenas prácticas de manufactura cosmética", "bpm cosmétic", "22716"],
    "dec-706": ["706", "higiene doméstica", "absorbente"],
    "dec-677": ["677", "medicament", "farmacovigilancia", "registro sanitario de medicamentos"],
    "dec-3249": ["3249", "suplemento"],
    "dec-4725": ["4725", "dispositivo", "tecnovigilancia"],
}

# Señales de relevancia regulatoria (frente a noticias institucionales o de eventos).
STRONG = ["resolución", "decreto", "circular", "decisión", "reglamento", "entra en vigencia", "modifica", "deroga", "consulta pública", "proyecto de", "tarifa", "plazo", "obligatori", "requisito"]
WEAK = ["alerta", "falsificaci", "retiro", "suspensión", "sanción", "medida sanitaria"]
NOISE = ["encuentro", "evento", "convocatoria", "feria", "webinar", "capacitación", "director", "directora", "nombramiento", "exportación de", "ovoproductos", "plantas de beneficio", "lácteos", "cárnic"]


def classify(item: Item) -> Item:
    text = f"{item.title} {item.summary}".lower()
    item.tags = [tag for tag, keys in SECTOR_RULES.items() if any(k in text for k in keys)]
    item.norms = [n for n, keys in NORM_RULES.items() if any(k in text for k in keys)]
    score = 0
    score += 3 * sum(1 for k in STRONG if k in text)
    score += 1 * sum(1 for k in WEAK if k in text)
    score -= 3 * sum(1 for k in NOISE if k in text)
    if item.source.startswith("CAN") or "Normograma" in item.source:
        score += 3  # fuentes puramente normativas
    if re.search(r"\b(circular externa|resoluci[oó]n|decreto)\s+\d", text):
        score += 3
    if item.norms:
        score += 2
    item.score = max(-5, min(15, score))
    return item


def is_relevant(item: Item, threshold: int = 3) -> bool:
    return item.score >= threshold

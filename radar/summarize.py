"""Resúmenes con el modelo de Anthropic (opcional).

Si no hay ANTHROPIC_API_KEY, el boletín se genera con los títulos y resúmenes de la fuente;
si la hay, cada ítem relevante recibe un párrafo "qué cambia y qué debo hacer" y el boletín
una introducción. Usa la API de mensajes directamente (sin SDK) para no añadir dependencias.
"""
from __future__ import annotations

import json
import os
import urllib.request
from .sources import Item, fetch, strip_html

API_URL = "https://api.anthropic.com/v1/messages"
MODEL = os.environ.get("RADAR_MODEL", "claude-sonnet-5-5")


def _call(prompt: str, max_tokens: int = 700) -> str:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return ""
    body = json.dumps({"model": MODEL, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(API_URL, data=body, headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = json.loads(r.read())
    return "".join(p.get("text", "") for p in data.get("content", []) if p.get("type") == "text").strip()


def page_excerpt(url: str, limit: int = 6000) -> str:
    """Descarga la página de la novedad y devuelve su texto visible recortado (para dar contexto al modelo)."""
    if url.lower().endswith(".pdf"):
        return ""
    try:
        return strip_html(fetch(url))[:limit]
    except Exception:  # noqa: BLE001
        return ""


def summarize_item(item: Item) -> str:
    """Un párrafo de 2-4 frases: qué cambia, a quién afecta, qué hacer y desde cuándo."""
    excerpt = page_excerpt(item.url)
    prompt = (
        "Eres un analista de asuntos regulatorios sanitarios en Colombia y la Comunidad Andina. "
        "Resume la siguiente novedad para profesionales de regulatorio y calidad en un solo párrafo de 2 a 4 frases, en español, "
        "sin adjetivos, indicando: qué cambia, a qué productos o empresas afecta, qué deben hacer y desde cuándo. "
        "Si el texto no permite saber algo, dilo en media frase. No inventes números ni fechas.\n\n"
        f"Fuente: {item.source}\nTítulo: {item.title}\nFecha: {item.date or 'desconocida'}\nURL: {item.url}\n"
        f"Resumen de la fuente: {item.summary}\n\nTexto de la página (puede estar truncado):\n{excerpt}"
    )
    return _call(prompt, 500)


def intro(items: list[Item], week_label: str) -> str:
    if not items:
        return ""
    lines = "\n".join(f"- [{it.source}] {it.title} ({it.date or 's/f'}) · etiquetas: {', '.join(it.tags) or 'general'}" for it in items)
    prompt = (
        "Escribe la introducción de un boletín semanal de normativa sanitaria (Colombia y Comunidad Andina) para gerentes de regulatorio y calidad. "
        "Máximo 90 palabras, en español, tono directo, sin saludos ni emojis: di cuántas novedades hay, cuál es la más importante y por qué, y qué sector debe prestar más atención. "
        f"Semana: {week_label}.\n\nNovedades:\n{lines}"
    )
    return _call(prompt, 300)

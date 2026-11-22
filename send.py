"""Envía el boletín generado por el radar.

Modos (variable RADAR_DELIVERY, o --to):
  resend      → correo a RADAR_TO (lista separada por comas) vía Resend. Útil para enviártelo a ti
                para revisarlo antes de publicarlo.
  kit         → crea un *borrador* de broadcast en Kit (ConvertKit) vía API v4; lo revisas y lo envías desde Kit.
  mailerlite  → crea un *borrador* de campaña en MailerLite; lo revisas y lo envías desde MailerLite.
  stdout      → imprime el HTML (defecto).

Uso: python send.py out/boletin-2026-10-26.md --to resend
Variables: RESEND_API_KEY, RADAR_FROM, RADAR_TO · KIT_API_KEY · MAILERLITE_API_KEY, MAILERLITE_GROUP_ID
Sin dependencias externas: el Markdown se convierte con un conversor mínimo (títulos, negritas, enlaces, listas).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

STYLE = "font-family:Inter,system-ui,sans-serif;color:#1A2233;max-width:680px;margin:0 auto;padding:24px;line-height:1.5"


def md_to_html(md: str) -> str:
    out, in_list = [], False
    for raw in md.splitlines():
        line = raw.rstrip()
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>"); in_list = True
            out.append(f"<li>{inline(line[2:])}</li>")
            continue
        if in_list:
            out.append("</ul>"); in_list = False
        if not line:
            continue
        if line.startswith("# "):
            out.append(f"<h1 style='color:#0F1B33;font-size:26px'>{inline(line[2:])}</h1>")
        elif line.startswith("## "):
            out.append(f"<h2 style='color:#0F1B33;font-size:19px;margin:28px 0 4px'>{inline(line[3:])}</h2>")
        elif line == "---":
            out.append("<hr style='border:0;border-top:1px solid #E3E8F0;margin:24px 0'>")
        else:
            out.append(f"<p>{inline(line)}</p>")
    if in_list:
        out.append("</ul>")
    return f"<div style='{STYLE}'>" + "\n".join(out) + "</div>"


def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"<a href='\2' style='color:#1E5EFF'>\1</a>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"\*([^*]+)\*", r"<i style='color:#4A5568'>\1</i>", s)
    return s


def _post(url: str, payload: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"content-type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def send_resend(subject: str, body_html: str) -> None:
    key, frm, to = os.environ["RESEND_API_KEY"], os.environ.get("RADAR_FROM", "Normativa Lab <radar@normalab.com.co>"), os.environ["RADAR_TO"]
    r = _post("https://api.resend.com/emails", {"from": frm, "to": [t.strip() for t in to.split(",")], "subject": subject, "html": body_html}, {"authorization": f"Bearer {key}"})
    print("Resend:", r.get("id", r))


def send_kit(subject: str, body_html: str) -> None:
    key = os.environ["KIT_API_KEY"]
    r = _post("https://api.kit.com/v4/broadcasts", {"subject": subject, "content": body_html, "public": True, "send_at": None}, {"X-Kit-Api-Key": key})
    print("Kit: borrador creado →", r.get("broadcast", {}).get("id", r))


def send_mailerlite(subject: str, body_html: str) -> None:
    key, group = os.environ["MAILERLITE_API_KEY"], os.environ["MAILERLITE_GROUP_ID"]
    frm = os.environ.get("RADAR_FROM", "radar@normalab.com.co")
    name = re.sub(r"<.*?>", "", frm).strip() or "Normativa Lab"
    email = re.search(r"<([^>]+)>", frm).group(1) if "<" in frm else frm
    r = _post("https://connect.mailerlite.com/api/campaigns", {"name": subject, "type": "regular", "groups": [group], "emails": [{"subject": subject, "from_name": name, "from": email, "content": body_html}]}, {"authorization": f"Bearer {key}"})
    print("MailerLite: borrador creado →", r.get("data", {}).get("id", r))


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("markdown", type=Path)
    p.add_argument("--to", default=os.environ.get("RADAR_DELIVERY", "stdout"), choices=["stdout", "resend", "kit", "mailerlite"])
    a = p.parse_args()
    md = a.markdown.read_text(encoding="utf-8")
    subject = md.splitlines()[0].lstrip("# ").strip()
    body = md_to_html(md)
    if a.to == "stdout":
        print(body)
    elif a.to == "resend":
        send_resend(subject, body)
    elif a.to == "kit":
        send_kit(subject, body)
    else:
        send_mailerlite(subject, body)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""CLI del radar.

    python -m radar run            # ejecuta fuentes, clasifica, genera boletín (solo novedades nuevas)
    python -m radar run --all      # incluye también lo ya visto (útil la primera vez o para pruebas)
    python -m radar run --no-ai    # sin resúmenes del modelo aunque exista ANTHROPIC_API_KEY
    python -m radar run --only invima_sala_de_prensa,can_gacetas
    python -m radar sources        # lista las fuentes y prueba que respondan
    python -m radar reset          # olvida el historial de ids vistos
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .classify import classify, is_relevant
from .render import week_label, write_outputs
from .sources import SOURCES, now_iso, run_all
from .summarize import intro, summarize_item

ROOT = Path(os.environ.get("RADAR_HOME", Path.cwd()))
STATE = ROOT / "state.json"
OUT = ROOT / "out"


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"seen": {}, "runs": []}


def save_state(state: dict) -> None:
    # Conserva como máximo 5000 ids (los más recientes) para que el archivo no crezca sin límite.
    seen = dict(sorted(state["seen"].items(), key=lambda kv: kv[1])[-5000:])
    state["seen"] = seen
    state["runs"] = state["runs"][-100:]
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_run(args: argparse.Namespace) -> int:
    state = load_state()
    only = set(args.only.split(",")) if args.only else None
    print(f"[radar {__version__}] consultando {len(only or SOURCES)} fuentes…", file=sys.stderr)
    items, errors = run_all(only)
    for name, err in errors.items():
        print(f"  ! {name}: {err}", file=sys.stderr)
    print(f"  {len(items)} publicaciones encontradas", file=sys.stderr)

    stamp = now_iso()
    fresh = [it for it in items if args.all or it.id not in state["seen"]]
    for it in items:
        state["seen"].setdefault(it.id, stamp)
    print(f"  {len(fresh)} nuevas desde la última ejecución", file=sys.stderr)

    classified = [classify(it) for it in fresh]
    relevant = sorted((it for it in classified if is_relevant(it, args.threshold)), key=lambda it: (-it.score, it.date), reverse=False)
    noise = [it for it in classified if not is_relevant(it, args.threshold)]
    if args.max and len(relevant) > args.max:
        noise = relevant[args.max:] + noise
        relevant = relevant[: args.max]
    print(f"  {len(relevant)} relevantes · {len(noise)} descartadas", file=sys.stderr)

    use_ai = bool(os.environ.get("ANTHROPIC_API_KEY")) and not args.no_ai
    intro_text = ""
    if use_ai:
        print("  redactando resúmenes con el modelo…", file=sys.stderr)
        for it in relevant:
            try:
                s = summarize_item(it)
                if s:
                    it.summary = s
            except Exception as e:  # noqa: BLE001
                print(f"  ! resumen falló para {it.id}: {e}", file=sys.stderr)
        try:
            intro_text = intro(relevant, week_label(date.today()))
        except Exception as e:  # noqa: BLE001
            print(f"  ! introducción falló: {e}", file=sys.stderr)

    today_md = OUT / f"boletin-{date.today().isoformat()}.md"
    if not fresh and today_md.exists() and not args.all:
        print("  nada nuevo; se conserva el boletín de hoy ya generado", file=sys.stderr)
        if not args.dry_run:
            save_state(state)
        print(today_md)
        return 0
    paths = write_outputs(OUT, date.today(), relevant, noise, errors, intro_text)
    state["runs"].append({"at": stamp, "found": len(items), "new": len(fresh), "relevant": len(relevant), "errors": errors})
    if not args.dry_run:
        save_state(state)
    for k, p in paths.items():
        print(f"  {k}: {p}", file=sys.stderr)
    # Salida estándar: ruta del boletín (útil para encadenar con el envío).
    print(paths["markdown"])
    return 0


def cmd_sources(_: argparse.Namespace) -> int:
    ok = True
    for name, fn in SOURCES.items():
        try:
            n = len(fn())
            print(f"✓ {name}: {n} publicaciones")
        except Exception as e:  # noqa: BLE001
            ok = False
            print(f"✗ {name}: {str(e)[:160]}")
    return 0 if ok else 1


def cmd_reset(_: argparse.Namespace) -> int:
    if STATE.exists():
        STATE.unlink()
        print("Historial borrado.")
    else:
        print("No había historial.")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="radar", description="Radar regulatorio · Normativa Lab")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="ejecuta el radar y genera el boletín")
    r.add_argument("--all", action="store_true", help="incluye publicaciones ya vistas")
    r.add_argument("--no-ai", action="store_true", help="no usar el modelo para resúmenes")
    r.add_argument("--only", help="fuentes separadas por coma")
    r.add_argument("--threshold", type=int, default=3, help="puntaje mínimo de relevancia (defecto 3)")
    r.add_argument("--max", type=int, default=12, help="máximo de novedades relevantes por boletín")
    r.add_argument("--dry-run", action="store_true", help="no guardar el historial de ids")
    r.set_defaults(fn=cmd_run)
    s = sub.add_parser("sources", help="prueba cada fuente")
    s.set_defaults(fn=cmd_sources)
    x = sub.add_parser("reset", help="borra el historial")
    x.set_defaults(fn=cmd_reset)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())

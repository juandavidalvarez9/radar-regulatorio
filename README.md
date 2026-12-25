# Radar Regulatorio · Normativa Lab

Boletín semanal automático de novedades sanitarias (INVIMA, MinSalud, Comunidad Andina) para
gerentes de regulatorio y calidad de cosméticos, medicamentos, dispositivos, suplementos,
alimentos e higiene doméstica. Cada novedad indica su sector y qué norma (`dec-833`, `rta-2310`, …)
podría requerir revisión.

Sin dependencias: Python 3.10+ y la biblioteca estándar. Opcionalmente usa la API de Anthropic para redactar
los resúmenes «qué cambia y qué debo hacer».

## Cómo funciona

```
fuentes (sources.py) → clasificación por reglas (classify.py) → resumen con IA opcional (summarize.py)
→ boletín Markdown + archivo web HTML + feed.json (render.py) → envío (send.py)
```

| Fuente | Qué toma | Id estable |
|---|---|---|
| INVIMA · Sala de prensa (feed Atom) | comunicados, alertas, circulares anunciadas | `invima-prensa:<id>` |
| INVIMA · Comunicados (HTML) | listado de comunicados/circulares | `invima-com:<url>` |
| INVIMA · Normograma · novedades | resoluciones, decretos, circulares nuevas en la compilación | `normograma:<doc>` |
| CAN · Gaceta Oficial | gacetas PDF nuevas (decisiones y resoluciones andinas) | `can-gaceta:<n>` |
| MinSalud · Normativa | resoluciones/decretos PDF del listado | `minsalud:<url>` |

Cada ejecución guarda en `state.json` los ids ya vistos, así el boletín solo trae lo **nuevo**. Si una fuente
cambia de estructura o no responde, el radar sigue con las demás y lo anota al pie del boletín.

La relevancia es por puntaje (palabras clave normativas suman, eventos/nombramientos restan; umbral 3, ajustable
con `--threshold`). Las reglas están en `classify.py` y son fáciles de afinar: añade palabras a `STRONG`, `NOISE`,
`SECTOR_RULES` o `NORM_RULES`.

## Uso local

```bash
cd radar-regulatorio
python -m unittest discover -s tests      # pruebas offline (fixtures)
python -m radar sources                   # ¿responden las fuentes?
python -m radar run --all --no-ai         # primera corrida: todo, sin IA
python -m radar run                       # corrida normal (solo novedades)
python send.py out/boletin-2026-10-26.md  # imprime el HTML del correo
```

Salidas en `out/`:
- `boletin-AAAA-MM-DD.md` → la edición de la semana; se puede enviar con `send.py`.
- `index.html` → archivo público con todas las ediciones (publicable en GitHub Pages, Netlify o como artefacto).
- `feed.json` → últimas 52 ediciones, para que otra aplicación pueda leerlas.

`examples/` tiene un boletín generado con datos de prueba (titulares ficticios de los fixtures); no se publica.

Con `ANTHROPIC_API_KEY` definida (y sin `--no-ai`), cada novedad relevante recibe un párrafo de 2–4 frases
(qué cambia, a quién afecta, qué hacer, desde cuándo) y el boletín una introducción de ≤90 palabras. Modelo por
defecto `claude-sonnet-5-5` (`RADAR_MODEL` para cambiarlo). Costo aproximado: centavos por boletín.

## Programación semanal (GitHub Actions)

1. Haz un fork de este repositorio, o crea uno tuyo con esta carpeta.
2. **Settings → Secrets and variables → Actions**:
   - Secrets: `ANTHROPIC_API_KEY` (opcional), y uno de `RESEND_API_KEY` / `KIT_API_KEY` / `MAILERLITE_API_KEY`.
   - Variables: `RADAR_DELIVERY` (`resend` | `kit` | `mailerlite`), `RADAR_FROM`, `RADAR_TO` (para Resend), `MAILERLITE_GROUP_ID`.
3. **Settings → Pages → Source: GitHub Actions** si quieres publicar el archivo web. Dominio propio: en *Custom domain* escribe `radar.normalab.com.co` y en Cloudflare crea un CNAME `radar` → `juandavidalvarez9.github.io` (sin proxy, nube gris).
4. El flujo `.github/workflows/radar.yml` corre **cada lunes 06:00 (Bogotá)**, guarda `state.json` y `out/` en el repo,
   envía el boletín y despliega `out/index.html` en Pages. Puedes lanzarlo a mano en la pestaña *Actions → Run workflow*.

Flujo recomendado de revisión humana: `RADAR_DELIVERY=resend` con `RADAR_TO=tu correo` → recibes el boletín el lunes
temprano, lo lees en 5 minutos, ajustas lo que haga falta y lo envías a los suscriptores desde Kit/MailerLite
(o usa `kit`/`mailerlite`, que crean un **borrador** en tu cuenta sin enviarlo).

Alternativa sin GitHub: un cron en cualquier servidor (`0 6 * * 1 cd /ruta && python -m radar run && python send.py "$(ls -t out/*.md | head -1)" --to resend`).

## Límites conocidos

- El Normograma del INVIMA no ha respondido en ninguna de las ediciones publicadas hasta el 21 de diciembre de 2026.
  Mientras siga así, las normas nuevas de esa fuente no aparecen en el boletín.
- Los sitios oficiales cambian de estructura sin aviso; los parsers son tolerantes pero conviene mirar
  `python -m radar sources` si un lunes el boletín llega vacío.
- Las gacetas de la CAN son PDF: el radar avisa que hay gaceta nueva, pero no lee su contenido (la IA solo resume
  páginas HTML). Revisar manualmente las que correspondan a salud/cosméticos.
- Nada de lo generado constituye asesoría legal; el boletín lo dice al pie.

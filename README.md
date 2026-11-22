# Radar Regulatorio · Normativa Lab

Boletín semanal automático de novedades sanitarias (INVIMA, MinSalud, Comunidad Andina) para
gerentes de regulatorio y calidad de cosméticos, medicamentos, dispositivos, suplementos,
alimentos e higiene doméstica. Sirve como:

- **Producto propio** (suscripción mensual o gratuito como imán de leads para el Kit NSO y el Gestor).
- **Alimentador del Gestor de Brechas**: cada novedad indica qué norma de la biblioteca (`dec-833`, `rta-2310`, …) podría requerir revisión.
- **Contenido semanal para LinkedIn** (el Markdown se pega tal cual).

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
- `boletin-AAAA-MM-DD.md` → pégalo en Kit/MailerLite/LinkedIn o envíalo con `send.py`.
- `index.html` → archivo público con todas las ediciones (publicable en GitHub Pages, Netlify o como artefacto).
- `feed.json` → últimas 52 ediciones; el Gestor de Brechas puede leerlo para mostrar «novedades que afectan tus normas».

`examples/` tiene un boletín generado con datos de prueba (titulares ficticios de los fixtures); no se publica.

Con `ANTHROPIC_API_KEY` definida (y sin `--no-ai`), cada novedad relevante recibe un párrafo de 2–4 frases
(qué cambia, a quién afecta, qué hacer, desde cuándo) y el boletín una introducción de ≤90 palabras. Modelo por
defecto `claude-sonnet-5-5` (`RADAR_MODEL` para cambiarlo). Costo aproximado: centavos por boletín.

## Programación semanal (GitHub Actions)

1. Crea un repositorio privado y sube esta carpeta.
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

## Modelo de negocio sugerido

- **Gratis**: boletín semanal por correo (captura de leads para el Kit NSO y el Gestor).
- **Pro (USD 19/mes o incluido en Gestor Starter/Pro)**: resúmenes con «qué hacer», alertas por sector el mismo día,
  acceso al archivo completo y al feed JSON dentro del Gestor.
- **Consultoría**: cada novedad relevante es un gancho para ofrecer la actualización de la evaluación de brechas.

## Límites conocidos

- Los sitios oficiales cambian de estructura sin aviso; los parsers son tolerantes pero conviene mirar
  `python -m radar sources` si un lunes el boletín llega vacío.
- Las gacetas de la CAN son PDF: el radar avisa que hay gaceta nueva, pero no lee su contenido (la IA solo resume
  páginas HTML). Revisar manualmente las que correspondan a salud/cosméticos.
- Nada de lo generado constituye asesoría legal; el boletín lo dice al pie.

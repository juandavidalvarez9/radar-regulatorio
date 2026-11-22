"""Pruebas offline con fixtures (no requieren red). Ejecutar: python -m unittest -v"""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from radar import classify as cl
from radar import render, sources

ATOM = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
 <title>Sala de prensa</title>
 <entry>
  <title>El Invima alerta sobre la falsificación de Buscapina® Compositum NF</title>
  <link href="https://www.invima.gov.co/blog/sala-de-prensa-13/el-invima-alerta-sobre-la-falsificacion-627"/>
  <published>2026-10-15T22:04:45Z</published><updated>2026-10-16T10:00:00Z</updated>
  <summary>&lt;p&gt;Alerta sanitaria sobre medicamento falsificado.&lt;/p&gt;</summary>
 </entry>
 <entry>
  <title>Invima expide la Circular Externa 1000-016-2026 sobre notificación sanitaria obligatoria de productos cosméticos en InvimÁgil</title>
  <link href="https://www.invima.gov.co/blog/sala-de-prensa-13/circular-externa-nso-631"/>
  <updated>2026-10-21T12:00:00Z</updated>
  <summary>Nuevos lineamientos para la NSO de cosméticos bajo la Decisión 833.</summary>
 </entry>
 <entry>
  <title>En Halloween el Invima recomienda no disfrazar los riesgos por consumo de dulces</title>
  <link href="https://www.invima.gov.co/blog/sala-de-prensa-13/halloween-633"/>
  <updated>2026-10-23T18:50:13Z</updated>
  <summary>Recomendaciones de consumo responsable.</summary>
 </entry>
</feed>"""

RSS = """<rss version="2.0"><channel><item><title>Resolución 2540 de 2025 modifica el RTA de etiquetado</title>
<link>https://www.invima.gov.co/blog/sala-de-prensa-13/resolucion-2540-500</link><pubDate>Tue, 20 Oct 2026 15:29:58 +0000</pubDate>
<description>Etiquetado de productos cosméticos.</description></item></channel></rss>"""

GACETAS = """<html><body>
<a href="/normativa-files/uploads/Gaceta_5634_ab12cd.pdf">Gaceta Oficial 5634 - 22 de octubre de 2026</a>
<a href="https://www.comunidadandina.org/normativa-files/uploads/Gaceta_5633_ff00aa.pdf">Gaceta 5633</a>
<a href="/otra-cosa.html">Noticias</a>
</body></html>"""

NORMOGRAMA = """<html><body>
<a href="/compilacion/docs/resolucion_minsaludps_2540_2025.htm">RESOLUCIÓN 2540 DE 2025 - Modifica la Resolución 2310 de 2022 (etiquetado cosméticos)</a>
<a href="/compilacion/docs/circular_invima_1000_014_2026.htm">CIRCULAR EXTERNA 1000-014-2026 - Lineamientos InvimÁgil</a>
<a href="/compilacion/docs/indice.htm">Índice</a>
</body></html>"""


class ParserTests(unittest.TestCase):
    def test_atom(self):
        items = sources.invima_sala_de_prensa(ATOM)
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0].id, "invima-prensa:627")
        self.assertEqual(items[0].date, "2026-10-15")
        self.assertIn("falsificado", items[0].summary)
        self.assertNotIn("<p>", items[0].summary)

    def test_rss(self):
        items = sources.invima_sala_de_prensa(RSS)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].date, "2026-10-20")

    def test_gacetas(self):
        items = sources.can_gacetas(GACETAS)
        self.assertEqual([i.id for i in items], ["can-gaceta:5634", "can-gaceta:5633"])
        self.assertTrue(items[0].url.startswith("https://www.comunidadandina.org/"))
        self.assertEqual(items[0].date, "2026-10-22")

    def test_gacetas_embedded(self):
        items = sources.can_gacetas('{"files":["Gaceta_5635_0a0b0c.pdf"]}')
        self.assertEqual(items[0].id, "can-gaceta:5635")

    def test_normograma(self):
        items = sources.invima_normograma_novedades(NORMOGRAMA)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].id, "normograma:resolucion_minsaludps_2540_2025")

    def test_parse_date(self):
        self.assertEqual(sources.parse_date("22 de octubre de 2026"), "2026-10-22")
        self.assertEqual(sources.parse_date("05/03/2026"), "2026-03-05")
        self.assertEqual(sources.parse_date("nada"), "")


class ClassifyTests(unittest.TestCase):
    def test_relevance(self):
        items = [cl.classify(i) for i in sources.invima_sala_de_prensa(ATOM)]
        circular, halloween, alerta = items[1], items[2], items[0]
        self.assertTrue(cl.is_relevant(circular))
        self.assertIn("cosméticos", circular.tags)
        self.assertIn("dec-833", circular.norms)
        self.assertFalse(cl.is_relevant(halloween))
        self.assertIn("medicamentos", alerta.tags)

    def test_norm_mapping(self):
        it = cl.classify(sources.Item(id="x", source="INVIMA · Normograma (novedades)", title="Resolución 2540 de 2025 modifica el etiquetado de productos cosméticos", url="u"))
        self.assertIn("rta-2310", it.norms)
        self.assertGreaterEqual(it.score, 6)


class RenderTests(unittest.TestCase):
    def test_outputs(self):
        items = [cl.classify(i) for i in sources.invima_sala_de_prensa(ATOM)]
        rel = [i for i in items if cl.is_relevant(i)]
        noise = [i for i in items if not cl.is_relevant(i)]
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            paths = render.write_outputs(out, date(2026, 10, 26), rel, noise, {"minsalud_normativa": "timeout"}, "Intro de prueba.")
            md = paths["markdown"].read_text(encoding="utf-8")
            self.assertIn("# Radar regulatorio · semana del 26/10/2026", md)
            self.assertIn("Circular Externa 1000-016-2026", md)
            self.assertIn("Otras publicaciones", md)
            self.assertIn("minsalud_normativa", md)
            feed = json.loads(paths["feed"].read_text(encoding="utf-8"))
            self.assertEqual(feed[0]["date"], "2026-10-26")
            html = paths["html"].read_text(encoding="utf-8")
            self.assertIn("Semana del 2026-10-26", html)
            # Segunda edición se antepone y la misma fecha se reemplaza.
            render.write_outputs(out, date(2026, 11, 2), rel, [], {}, "")
            render.write_outputs(out, date(2026, 11, 2), rel, [], {}, "")
            feed = json.loads(paths["feed"].read_text(encoding="utf-8"))
            self.assertEqual([e["date"] for e in feed], ["2026-11-02", "2026-10-26"])


if __name__ == "__main__":
    unittest.main()

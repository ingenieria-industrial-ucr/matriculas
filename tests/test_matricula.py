"""Pruebas de Matrícula. Ejecutar desde la raíz:  python -m unittest discover -s tests"""
from __future__ import annotations

import sys
import tempfile
import unittest
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from openpyxl import load_workbook  # noqa: E402

from matricula.controllers import EstudianteController, PlanController, PlanExistenteError  # noqa: E402
from matricula.models import Database, Evaluador, PlanRepository, RegistroHistorial, Situacion  # noqa: E402
from matricula.services.expediente_parser import parsear_expediente_html, procesar_texto  # noqa: E402
from matricula.services.plan_parser import parsear_plan_archivo, parsear_plan_html, romano_a_entero  # noqa: E402
from matricula.utils import es_carne_valido, nuevo_id, uuid6  # noqa: E402

PLAN_VIEJO = RAIZ / "plan viejo.html"
PLAN_NUEVO = RAIZ / "plan nuevo.html"
# Encabezado como lo muestra eMatrícula cuando la página es de un estudiante (letra en el 3.er carácter).
HTML_PLAN_CON_CARNE = PLAN_NUEVO.read_text(encoding="utf-8").replace(
    "<h2>Plan de Estudio", "<h2>Carn&eacute;: C6C422 YELENIS ALVAREZ</h2><h2>Plan de Estudio", 1)


def reg(sigla, estado="APROBADO", anno=2023, periodo=1, creditos=3, nota="8.0"):
    return RegistroHistorial(sigla=sigla, nombre=sigla, creditos=creditos, grupo=1,
                             periodo=periodo, anno=anno, estado=estado, nota=nota)


class TestUtilidades(unittest.TestCase):
    def test_uuid6_version_y_orden(self):
        ids = [uuid6() for _ in range(500)]
        self.assertTrue(all(u.version == 6 and u.variant == uuid.RFC_4122 for u in ids))
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(len(nuevo_id()), 36)

    def test_carne(self):
        for valido in ["C6C422", "C05999", "B12345", "A9Z001", "c6c422", "912345"]:
            self.assertTrue(es_carne_valido(valido), valido)
        for invalido in ["C6C42", "CC6422", "C6C4222", "", "C6-422"]:
            self.assertFalse(es_carne_valido(invalido), invalido)

    def test_romanos(self):
        self.assertEqual([romano_a_entero(r) for r in ["I", "IV", "IX", "XI", "XIV"]], [1, 4, 9, 11, 14])


class TestPlanes(unittest.TestCase):
    def test_parsea_plan_viejo_y_nuevo(self):
        viejo = parsear_plan_archivo(PLAN_VIEJO)
        nuevo = parsear_plan_archivo(PLAN_NUEVO)
        # Los archivos distribuidos no traen datos de un estudiante.
        self.assertEqual((viejo.carne, nuevo.carne), ("", ""))
        self.assertEqual(viejo.plan.total_creditos, 176)
        self.assertEqual(nuevo.plan.total_creditos, 165)
        self.assertEqual(viejo.plan.ciclos, list(range(1, 12)))
        ii1150 = next(c for c in nuevo.plan.cursos if c.sigla == "II1150")
        self.assertEqual(ii1150.requisitos, ["II1142", "II1143", "II1144", "II1145", "LM1620"])
        qu0114 = next(c for c in nuevo.plan.cursos if c.sigla == "QU0114")
        self.assertEqual(qu0114.correquisitos, ["QU0115"])
        # OPT408 aparece en IX y X ciclo del plan viejo
        self.assertEqual([c.ciclo for c in viejo.plan.cursos if c.sigla == "OPT408"], [9, 10])
        self.assertIn("PRECÁLCULO", {c.nombre for c in viejo.plan.cursos})

    def test_carne_en_encabezado_del_plan(self):
        leido = parsear_plan_html(HTML_PLAN_CON_CARNE)
        self.assertEqual((leido.carne, leido.nombre_estudiante), ("C6C422", "YELENIS ALVAREZ"))


class BaseBD(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.planes = PlanController(self.db)
        self.estudiantes = EstudianteController(self.db)
        self.viejo = self.planes.guardar_importado(parsear_plan_archivo(PLAN_VIEJO).plan, "2015", "Plan viejo")
        self.nuevo = self.planes.guardar_importado(parsear_plan_archivo(PLAN_NUEVO).plan, "2024", "Plan nuevo")

    def tearDown(self):
        self.db.cerrar()


class TestPersistencia(BaseBD):
    def test_ids_uuid6_en_bd(self):
        filas = self.db.consultar("SELECT id FROM plan_curso UNION ALL SELECT id FROM plan_estudio")
        self.assertTrue(all(uuid.UUID(f["id"]).version == 6 for f in filas))

    def test_dos_planes_independientes(self):
        planes = {p.codigo: p for p in self.planes.listar()}
        self.assertEqual(set(planes), {"2015", "2024"})
        self.assertEqual(len(planes["2015"].cursos), 60)
        self.assertTrue(planes["2015"].predeterminado)
        self.assertFalse(planes["2024"].predeterminado)

    def test_reimportar_requiere_confirmacion_y_conserva_id(self):
        with self.assertRaises(PlanExistenteError):
            self.planes.guardar_importado(parsear_plan_archivo(PLAN_VIEJO).plan, "2015", "x")
        plan = self.planes.guardar_importado(parsear_plan_archivo(PLAN_VIEJO).plan, "2015", "x", reemplazar=True)
        self.assertEqual(plan.id, self.viejo.id)
        self.assertEqual(len(PlanRepository(self.db).obtener(plan.id).cursos), 60)

    def test_estudiante_del_archivo_queda_asignado(self):
        leido = parsear_plan_html(HTML_PLAN_CON_CARNE)
        self.planes.guardar_importado(leido.plan, "2024", "Plan nuevo", reemplazar=True,
                                      estudiante_del_archivo=(leido.carne, leido.nombre_estudiante))
        est = self.estudiantes.estudiantes.obtener_por_carne("C6C422")
        self.assertEqual(est.plan_id, self.nuevo.id)
        self.assertTrue(est.plan_manual)


class TestEvaluacion(BaseBD):
    def _guardar(self, carne, historial):
        return self.estudiantes._guardar_expediente(carne, "PRUEBA", historial)

    def test_detecta_plan_por_historial(self):
        nuevo = self._guardar("C6C999", [reg("II1118"), reg("MA0001", creditos=0)])
        viejo = self._guardar("C05000", [reg("II0201"), reg("CI0202", "REPROBADO")])
        self.assertEqual(self.estudiantes.detalle(nuevo.id).plan.codigo, "2024")
        self.assertEqual(self.estudiantes.detalle(viejo.id).plan.codigo, "2015")

    def test_situaciones_requisitos_y_disponibles(self):
        est = self._guardar("C6C100", [
            reg("MA0001", creditos=0), reg("II1118", creditos=2),
            reg("MA1004", "REPROBADO", anno=2023, periodo=1), reg("MA1004", "MATRICULADO", anno=2023, periodo=2),
            reg("EF0300", creditos=0), reg("XX0001"),
        ])
        malla = self.estudiantes.detalle(est.id).malla
        cursos = {ec.curso.sigla: ec for ec in malla.cursos}
        self.assertIs(cursos["MA1004"].situacion, Situacion.MATRICULADO)
        self.assertEqual(len(cursos["MA1004"].intentos), 2)
        self.assertIs(cursos["EF-"].situacion, Situacion.APROBADO)  # equivalencia ^EF
        self.assertTrue(cursos["MA1001"].disponible)  # requisito MA0001 aprobado
        self.assertTrue(cursos["II1120"].disponible)
        self.assertFalse(cursos["II1122"].disponible)  # requiere II1119 y MA1004
        self.assertTrue(cursos["QU0114"].disponible)  # correquisito llevable a la vez
        self.assertEqual([o.sigla for o in malla.otros_cursos], ["XX0001"])
        self.assertEqual(malla.creditos_aprobados, 2)

    def test_bloque_optativo_repetido(self):
        malla = Evaluador(self.planes.listar_equivalencias()).evaluar(
            PlanRepository(self.db).obtener(self.viejo.id),
            [reg(f"II08{i}0", anno=2020 + i) for i in range(4)],
        )
        espacios = [ec for ec in malla.cursos if ec.curso.sigla == "OPT408"]
        self.assertEqual([len(e.intentos) for e in espacios], [1, 3])  # 3 cr en IX, 9 cr en X


class TestTextoYHtml(unittest.TestCase):
    def test_expediente_desde_portapapeles_con_carne_nuevo(self):
        texto = ("Expediente académico\r\nCarné: C6C422 YELENIS ALVAREZ PARRA\r\n"
                 "MA0001 PRECÁLCULO 0 1 I 2024 APROBADO 8.5\r\n"
                 "II1118 INTRODUCCIÓN A LA INGENIERÍA INDUSTRIAL 2 1 I 2024 MATRICULADO -\r\n")
        datos = procesar_texto(texto)
        self.assertEqual((datos.tipo, datos.carne, datos.nombre), ("expediente", "C6C422", "YELENIS ALVAREZ PARRA"))
        self.assertEqual([(h.sigla, h.periodo, h.anno, h.estado) for h in datos.historial],
                         [("MA0001", 1, 2024, "APROBADO"), ("II1118", 1, 2024, "MATRICULADO")])

    def test_prematricula(self):
        texto = ("Cursos solicitados en prematrícula\nCarné: C6C422\nNombre: YELENIS ALVAREZ\n"
                 "Comentario del estudiante\nPor favor\n"
                 "* II1119 FUNDAMENTOS PARA TECNOLOGÍAS DIGITALES 4 x\nAUTORIZADO\n")
        datos = procesar_texto(texto)
        self.assertEqual(datos.tipo, "prematricula")
        self.assertEqual(datos.comentario_estudiante, "Por favor")
        self.assertEqual(datos.solicitudes[0].sigla, "II1119")
        self.assertTrue(datos.solicitudes[0].declaracion_jurada)

    def test_expediente_html(self):
        html = ("<table><tr><th>Sigla</th></tr>"
                "<tr><td>MA1001</td><td>CÁLCULO I</td><td>3</td><td>1</td><td>II 2023</td>"
                "<td>APROBADO</td><td>7.5</td></tr></table>")
        (h,) = parsear_expediente_html(html)
        self.assertEqual((h.sigla, h.periodo, h.anno, h.nota), ("MA1001", 2, 2023, "7.5"))


class TestExcel(BaseBD):
    def test_ida_y_vuelta_de_datos_y_reportes(self):
        est = self.estudiantes._guardar_expediente("C6C422", "YELENIS", [reg("II1118", creditos=2),
                                                                         reg("LM1030", "MATRICULADO")])
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            datos = self.estudiantes.exportar_datos(tmp / "datos.xlsx")
            malla = self.estudiantes.exportar_malla(est.id, tmp / "malla.xlsx")
            consolidado = self.estudiantes.exportar_consolidado(tmp / "consolidado.xlsx")
            plan = self.planes.exportar_excel(self.nuevo.id, tmp / "plan.xlsx")

            libro = load_workbook(malla)
            self.assertEqual(libro.sheetnames, ["Malla", "Historial", "Disponibles", "Otros cursos"])
            self.assertEqual(libro["Malla"]["C1"].value, "C6C422")
            self.assertEqual(load_workbook(consolidado).sheetnames, ["Resumen", "C6C422"])

            # Importar en una base nueva
            db2 = Database(":memory:")
            try:
                planes2, est2 = PlanController(db2), EstudianteController(db2)
                p = planes2.leer_plan_excel(plan)
                self.assertEqual((p.codigo, len(p.cursos), p.total_creditos), ("2024", 60, 165))
                planes2.guardar_importado(p, p.codigo, p.nombre)
                resumen = est2.importar_excel(datos)
                self.assertEqual((resumen.estudiantes, resumen.registros), (1, 2))
                (e, m), = est2.listar()
                self.assertEqual((e.carne, m.plan.codigo, m.creditos_aprobados), ("C6C422", "2024", 2))
            finally:
                db2.cerrar()


class TestInterfaz(BaseBD):
    def test_ventana_principal_se_construye(self):
        try:
            from matricula.views import MainWindow
            ventana = MainWindow(self.estudiantes, self.planes, ":memory:")
        except Exception as error:  # sin pantalla disponible
            if "display" in str(error).lower():
                self.skipTest("Sin entorno gráfico")
            raise
        try:
            ventana.withdraw()
            est = self.estudiantes._guardar_expediente("C6C422", "YELENIS", [reg("II1118", creditos=2)])
            ventana.refrescar()
            ventana.vista_estudiantes.mostrar(est.id)
            ventana.update()
            self.assertIn("C6C422", ventana.vista_estudiantes.v_titulo.get())
            self.assertTrue(ventana.vista_estudiantes.malla.canvas.find_all())
            self.assertEqual(len(ventana.vista_planes.t_planes.get_children()), 2)
        finally:
            ventana.destroy()


class PruebaMigracionBD(unittest.TestCase):
    """La base de datos de PreEII se copia a la ubicación nueva sólo si ésta no existe."""

    def setUp(self):
        from matricula.config import migrar_bd_anterior
        self.migrar = migrar_bd_anterior
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.origen = base / ".preeii" / "preeii.db"
        self.destino = base / ".matricula" / "matricula.db"
        self.origen.parent.mkdir()
        self.origen.write_bytes(b"datos viejos")

    def tearDown(self):
        self.tmp.cleanup()

    def test_copia_si_no_existe(self):
        self.assertTrue(self.migrar(self.destino, self.origen))
        self.assertEqual(self.destino.read_bytes(), b"datos viejos")
        self.assertTrue(self.origen.exists())  # la original queda como respaldo

    def test_no_sobrescribe(self):
        self.destino.parent.mkdir()
        self.destino.write_bytes(b"datos nuevos")
        self.assertFalse(self.migrar(self.destino, self.origen))
        self.assertEqual(self.destino.read_bytes(), b"datos nuevos")


if __name__ == "__main__":
    unittest.main()

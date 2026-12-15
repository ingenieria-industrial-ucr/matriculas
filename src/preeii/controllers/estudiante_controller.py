"""Controlador de estudiantes, expedientes, reportes e importación de datos."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ..models import (
    Database,
    EquivalenciaRepository,
    Estudiante,
    EstudianteRepository,
    Evaluador,
    HistorialRepository,
    Malla,
    PlanEstudio,
    PlanRepository,
    RegistroHistorial,
    Solicitud,
    SolicitudRepository,
)
from ..services import excel
from ..services.ematricula import ClienteEMatricula
from ..services.expediente_parser import TextoProcesado, procesar_texto
from ..utils import es_carne_valido, normalizar_carne


@dataclass
class DetalleEstudiante:
    estudiante: Estudiante
    plan: PlanEstudio | None
    malla: Malla | None
    historial: list[RegistroHistorial]
    solicitudes: list[Solicitud]


@dataclass
class ResumenImportacion:
    estudiantes: int = 0
    registros: int = 0
    advertencias: list[str] | None = None

    def texto(self) -> str:
        texto = f"Estudiantes procesados: {self.estudiantes}\nRegistros de historial: {self.registros}"
        if self.advertencias:
            texto += "\n\nAdvertencias:\n" + "\n".join(self.advertencias[:20])
            if len(self.advertencias) > 20:
                texto += f"\n... y {len(self.advertencias) - 20} más"
        return texto


class EstudianteController:
    def __init__(self, db: Database) -> None:
        self.estudiantes = EstudianteRepository(db)
        self.historiales = HistorialRepository(db)
        self.solicitudes = SolicitudRepository(db)
        self.planes = PlanRepository(db)
        self.equivalencias = EquivalenciaRepository(db)

    def _evaluador(self) -> Evaluador:
        return Evaluador(self.equivalencias.listar())

    # --- consultas -----------------------------------------------------------
    def listar(self, filtro: str = "") -> list[tuple[Estudiante, Malla | None]]:
        """Estudiantes con su malla evaluada (para mostrar avance en la lista)."""
        evaluador = self._evaluador()
        planes = {p.id: p for p in self.planes.listar(con_cursos=True)}
        salida = []
        for est in self.estudiantes.listar(filtro):
            plan = planes.get(est.plan_id or "")
            malla = evaluador.evaluar(plan, self.historiales.listar(est.id)) if plan else None
            salida.append((est, malla))
        return salida

    def detalle(self, estudiante_id: str) -> DetalleEstudiante | None:
        est = self.estudiantes.obtener(estudiante_id)
        if est is None:
            return None
        historial = self.historiales.listar(est.id)
        plan = self.planes.obtener(est.plan_id) if est.plan_id else None
        malla = self._evaluador().evaluar(plan, historial) if plan else None
        return DetalleEstudiante(est, plan, malla, historial, self.solicitudes.listar(est.id))

    # --- planes ----------------------------------------------------------------
    def asignar_plan(self, estudiante_id: str, plan_id: str | None) -> None:
        self.estudiantes.asignar_plan(estudiante_id, plan_id, manual=plan_id is not None)

    def asignar_plan_automatico(self, estudiante_id: str, forzar: bool = True) -> PlanEstudio | None:
        """Sugiere el plan según los cursos del historial. Respeta asignaciones manuales salvo ``forzar``."""
        est = self.estudiantes.obtener(estudiante_id)
        if est is None or (est.plan_manual and not forzar):
            return self.planes.obtener(est.plan_id) if est and est.plan_id else None
        planes = self.planes.listar(con_cursos=True)
        plan = self._evaluador().sugerir_plan(planes, self.historiales.listar(est.id))
        self.estudiantes.asignar_plan(est.id, plan.id if plan else None, manual=False)
        return plan

    def reasignar_todos_automatico(self) -> int:
        """Recalcula el plan de los estudiantes sin asignación manual."""
        cambios = 0
        for est in self.estudiantes.listar():
            if not est.plan_manual:
                anterior = est.plan_id
                plan = self.asignar_plan_automatico(est.id, forzar=False)
                cambios += int((plan.id if plan else None) != anterior)
        return cambios

    # --- registro de datos -----------------------------------------------------
    def _guardar_expediente(self, carne: str, nombre: str, historial: list[RegistroHistorial],
                            correo: str = "", plan_codigo: str = "") -> Estudiante:
        carne = normalizar_carne(carne)
        est = self.estudiantes.obtener_por_carne(carne) or Estudiante(carne=carne)
        est.nombre = nombre or est.nombre
        est.correo = correo or est.correo
        if plan_codigo:
            plan = self.planes.obtener_por_codigo(plan_codigo)
            if plan:
                est.plan_id, est.plan_manual = plan.id, True
        self.estudiantes.guardar(est)
        self.historiales.reemplazar(est.id, historial)
        if not est.plan_manual:
            self.asignar_plan_automatico(est.id, forzar=False)
        return est

    def procesar_portapapeles(self, texto: str) -> tuple[Estudiante, TextoProcesado]:
        datos = procesar_texto(texto)
        if datos.tipo == "expediente":
            est = self._guardar_expediente(datos.carne, datos.nombre, datos.historial)
        else:
            est = self.estudiantes.obtener_por_carne(datos.carne) or Estudiante(carne=datos.carne)
            est.nombre = datos.nombre or est.nombre
            est.comentario_estudiante = datos.comentario_estudiante
            est.comentario_profesor = datos.comentario_profesor
            self.estudiantes.guardar(est)
            self.solicitudes.reemplazar(est.id, datos.solicitudes)
        return est, datos

    def descargar_ematricula(self, usuario: str, clave: str,
                             progreso: Callable[[int, int, str], None] | None = None) -> ResumenImportacion:
        """Descarga todos los expedientes asignados al docente y los guarda."""
        cliente = ClienteEMatricula(usuario, clave)
        resumen = ResumenImportacion(advertencias=[])
        avisar = (lambda i, n, est: progreso(i, n, f"{est.carne} {est.nombre}")) if progreso else None
        for est_listado, historial in cliente.descargar_todos(avisar):
            if not es_carne_valido(est_listado.carne):
                resumen.advertencias.append(f"Carné con formato no reconocido: {est_listado.carne}")
            self._guardar_expediente(est_listado.carne, est_listado.nombre, historial, est_listado.correo)
            resumen.estudiantes += 1
            resumen.registros += len(historial)
        return resumen

    def importar_excel(self, ruta: str | Path) -> ResumenImportacion:
        datos = excel.importar_datos_estudiantes(ruta)
        resumen = ResumenImportacion(advertencias=list(datos.advertencias))
        for carne, est in datos.estudiantes.items():
            codigo = datos.planes.get(carne, "")
            if codigo and self.planes.obtener_por_codigo(codigo) is None:
                resumen.advertencias.append(f"{carne}: el plan '{codigo}' no existe; se asignará automáticamente.")
                codigo = ""
            historial = datos.historial.get(carne)
            if historial is None:  # sólo viene en la hoja Estudiantes: conserva el historial actual
                existente = self.estudiantes.obtener_por_carne(carne)
                historial = self.historiales.listar(existente.id) if existente else []
            self._guardar_expediente(carne, est.nombre, historial, est.correo, codigo)
            resumen.estudiantes += 1
            resumen.registros += len(datos.historial.get(carne, []))
        return resumen

    def eliminar(self, estudiante_id: str) -> None:
        self.estudiantes.eliminar(estudiante_id)

    # --- exportación -------------------------------------------------------------
    def exportar_malla(self, estudiante_id: str, ruta: str | Path) -> Path:
        d = self.detalle(estudiante_id)
        if d is None:
            raise ValueError("El estudiante no existe.")
        if d.malla is None:
            raise ValueError(f"El estudiante {d.estudiante.carne} no tiene plan de estudios asignado.")
        return excel.exportar_malla(ruta, d.estudiante, d.malla, d.historial, d.solicitudes)

    def exportar_consolidado(self, ruta: str | Path, estudiante_ids: list[str] | None = None,
                             incluir_mallas: bool = True) -> Path:
        filas = [excel.FilaResumen(e, m) for e, m in self.listar()
                 if estudiante_ids is None or e.id in estudiante_ids]
        return excel.exportar_consolidado(ruta, filas, incluir_mallas)

    def exportar_mallas_individuales(self, carpeta: str | Path, estudiante_ids: list[str] | None = None) -> list[Path]:
        """Un archivo por estudiante: <carné>-<NOMBRE>.xlsx"""
        carpeta = Path(carpeta)
        rutas = []
        for est, malla in self.listar():
            if malla is None or (estudiante_ids is not None and est.id not in estudiante_ids):
                continue
            nombre = "".join(ch for ch in f"{est.carne}-{est.nombre.upper()}" if ch not in '<>:"/\\|?*').strip()
            rutas.append(self.exportar_malla(est.id, carpeta / f"{nombre}.xlsx"))
        return rutas

    def exportar_datos(self, ruta: str | Path, estudiante_ids: list[str] | None = None) -> Path:
        planes = {p.id: p.codigo for p in self.planes.listar()}
        datos = [
            (e, planes.get(e.plan_id or "", ""), self.historiales.listar(e.id))
            for e in self.estudiantes.listar()
            if estudiante_ids is None or e.id in estudiante_ids
        ]
        return excel.exportar_datos_estudiantes(ruta, datos)

    @staticmethod
    def exportar_plantilla(ruta: str | Path) -> Path:
        return excel.exportar_plantilla_datos(ruta)

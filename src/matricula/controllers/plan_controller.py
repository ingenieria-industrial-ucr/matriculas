"""Controlador de planes de estudio y equivalencias."""
from __future__ import annotations

import re
from pathlib import Path

from ..models import (
    Database,
    Equivalencia,
    EquivalenciaRepository,
    Estudiante,
    EstudianteRepository,
    PlanEstudio,
    PlanRepository,
)
from ..services import excel
from ..services.plan_parser import PlanLeido, parsear_plan_archivo


class PlanExistenteError(Exception):
    """Ya existe un plan con ese código; la vista debe confirmar el reemplazo."""

    def __init__(self, codigo: str) -> None:
        super().__init__(f"Ya existe un plan con el código '{codigo}'.")
        self.codigo = codigo


class PlanController:
    def __init__(self, db: Database) -> None:
        self.planes = PlanRepository(db)
        self.equivalencias = EquivalenciaRepository(db)
        self.estudiantes = EstudianteRepository(db)

    # --- consultas -----------------------------------------------------------
    def listar(self) -> list[PlanEstudio]:
        return self.planes.listar(con_cursos=True)

    def obtener(self, plan_id: str) -> PlanEstudio | None:
        return self.planes.obtener(plan_id)

    def contar_estudiantes(self, plan_id: str) -> int:
        return self.planes.contar_estudiantes(plan_id)

    # --- importación -----------------------------------------------------------
    def leer_plan_html(self, ruta: str | Path) -> PlanLeido:
        """Lee el archivo sin guardarlo, para que la vista pida el código y el nombre."""
        return parsear_plan_archivo(ruta)

    def guardar_importado(self, plan: PlanEstudio, codigo: str, nombre: str, reemplazar: bool = False,
                          estudiante_del_archivo: tuple[str, str] | None = None) -> PlanEstudio:
        """Guarda un plan leído de HTML o Excel.

        Si ``reemplazar`` es verdadero y el código ya existe, se sustituyen los
        cursos del plan existente conservando su id (los estudiantes siguen asignados).
        ``estudiante_del_archivo`` = (carné, nombre) que trae la página de eMatrícula;
        ese estudiante queda asignado al plan.
        """
        codigo = codigo.strip()
        if not codigo:
            raise ValueError("El código del plan es obligatorio.")
        plan.codigo = codigo
        plan.nombre = nombre.strip() or plan.nombre or codigo

        existente = self.planes.obtener_por_codigo(codigo)
        if existente:
            if not reemplazar:
                raise PlanExistenteError(codigo)
            plan.id = existente.id
            plan.predeterminado = existente.predeterminado
            plan.creado_en = existente.creado_en
        elif not self.planes.listar():
            plan.predeterminado = True  # el primer plan importado es el predeterminado

        self.planes.guardar(plan)

        if estudiante_del_archivo and estudiante_del_archivo[0]:
            carne, nombre_est = estudiante_del_archivo
            est = self.estudiantes.obtener_por_carne(carne) or Estudiante(carne=carne, nombre=nombre_est)
            est.nombre = est.nombre or nombre_est
            est.plan_id = plan.id
            est.plan_manual = True
            self.estudiantes.guardar(est)
        return plan

    def leer_plan_excel(self, ruta: str | Path) -> PlanEstudio:
        return excel.importar_plan(ruta)

    def exportar_excel(self, plan_id: str, ruta: str | Path) -> Path:
        plan = self.planes.obtener(plan_id)
        if plan is None:
            raise ValueError("El plan no existe.")
        return excel.exportar_plan(ruta, plan)

    # --- edición ---------------------------------------------------------------
    def actualizar(self, plan_id: str, codigo: str, nombre: str) -> None:
        codigo = codigo.strip()
        otro = self.planes.obtener_por_codigo(codigo)
        if otro and otro.id != plan_id:
            raise PlanExistenteError(codigo)
        self.planes.actualizar_datos(plan_id, codigo, nombre.strip() or codigo)

    def marcar_predeterminado(self, plan_id: str) -> None:
        self.planes.marcar_predeterminado(plan_id)

    def eliminar(self, plan_id: str) -> None:
        self.planes.eliminar(plan_id)

    # --- equivalencias ---------------------------------------------------------
    def listar_equivalencias(self) -> list[Equivalencia]:
        return self.equivalencias.listar()

    def guardar_equivalencia(self, patron: str, sigla_plan: str, descripcion: str = "",
                             prioridad: int = 100, eq_id: str | None = None) -> Equivalencia:
        patron, sigla_plan = patron.strip(), sigla_plan.strip().upper()
        if not patron or not sigla_plan:
            raise ValueError("El patrón y la sigla del plan son obligatorios.")
        try:
            re.compile(patron)
        except re.error as error:
            raise ValueError(f"El patrón no es una expresión regular válida: {error}") from error
        eq = Equivalencia(patron=patron, sigla_plan=sigla_plan, descripcion=descripcion.strip(), prioridad=prioridad)
        if eq_id:
            eq.id = eq_id
        return self.equivalencias.guardar(eq)

    def eliminar_equivalencia(self, eq_id: str) -> None:
        self.equivalencias.eliminar(eq_id)

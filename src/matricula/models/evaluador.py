"""Lógica de negocio: evalúa el expediente de un estudiante contra su plan de estudios.

Este módulo es puro (no toca la base de datos ni la interfaz), así que se puede
probar de forma aislada.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

from ..config import ESTADO_MATRICULADO, ESTADO_REPROBADO, ESTADOS_APROBADOS, PREFIJO_RETIRO
from .entities import CursoPlan, Equivalencia, PlanEstudio, RegistroHistorial


class Situacion(str, Enum):
    APROBADO = "APROBADO"
    MATRICULADO = "MATRICULADO"
    REPROBADO = "REPROBADO"
    RETIRADO = "RETIRADO"
    OTRO = "OTRO"
    PENDIENTE = "PENDIENTE"

    @property
    def rango(self) -> int:
        """Prioridad al combinar varios intentos: mayor = mejor."""
        return {
            Situacion.APROBADO: 5, Situacion.MATRICULADO: 4, Situacion.REPROBADO: 3,
            Situacion.RETIRADO: 2, Situacion.OTRO: 1, Situacion.PENDIENTE: 0,
        }[self]


def clasificar_estado(estado: str) -> Situacion:
    estado = (estado or "").strip().upper()
    if estado in ESTADOS_APROBADOS:
        return Situacion.APROBADO
    if estado == ESTADO_MATRICULADO:
        return Situacion.MATRICULADO
    if estado == ESTADO_REPROBADO:
        return Situacion.REPROBADO
    if estado.startswith(PREFIJO_RETIRO):
        return Situacion.RETIRADO
    return Situacion.OTRO if estado else Situacion.PENDIENTE


@dataclass
class EstadoCurso:
    """Situación de un curso del plan para un estudiante."""

    curso: CursoPlan
    intentos: list[RegistroHistorial] = field(default_factory=list)  # más reciente primero
    requisitos: dict[str, Situacion] = field(default_factory=dict)
    correquisitos: dict[str, Situacion] = field(default_factory=dict)
    disponible: bool = False

    @property
    def situacion(self) -> Situacion:
        if not self.intentos:
            return Situacion.PENDIENTE
        return max((clasificar_estado(i.estado) for i in self.intentos), key=lambda s: s.rango)

    @property
    def ultimo(self) -> RegistroHistorial | None:
        return self.intentos[0] if self.intentos else None

    @property
    def nota(self) -> str:
        aprobados = [i for i in self.intentos if clasificar_estado(i.estado) is Situacion.APROBADO]
        return (aprobados or self.intentos or [RegistroHistorial("", "")])[0].nota

    @property
    def estado_texto(self) -> str:
        return self.ultimo.estado if self.ultimo else ""

    @property
    def cumple_requisitos(self) -> bool:
        return all(s is Situacion.APROBADO for s in self.requisitos.values())


@dataclass
class Malla:
    """Resultado de evaluar un expediente contra un plan."""

    plan: PlanEstudio
    cursos: list[EstadoCurso]
    otros_cursos: list[RegistroHistorial]

    def por_ciclo(self) -> dict[int, list[EstadoCurso]]:
        salida: dict[int, list[EstadoCurso]] = {}
        for ec in self.cursos:
            salida.setdefault(ec.curso.ciclo, []).append(ec)
        return dict(sorted(salida.items()))

    @property
    def creditos_plan(self) -> float:
        return self.plan.total_creditos or sum(ec.curso.creditos for ec in self.cursos)

    @property
    def creditos_aprobados(self) -> float:
        return sum(ec.curso.creditos for ec in self.cursos if ec.situacion is Situacion.APROBADO)

    @property
    def creditos_matriculados(self) -> float:
        return sum(ec.curso.creditos for ec in self.cursos if ec.situacion is Situacion.MATRICULADO)

    @property
    def avance(self) -> float:
        return self.creditos_aprobados / self.creditos_plan if self.creditos_plan else 0.0

    @property
    def disponibles(self) -> list[EstadoCurso]:
        return [ec for ec in self.cursos if ec.disponible]

    @property
    def ciclos_completos(self) -> list[int]:
        return [c for c, lista in self.por_ciclo().items()
                if all(ec.situacion is Situacion.APROBADO for ec in lista)]

    @property
    def ciclo_actual(self) -> int | None:
        """Primer ciclo del plan que todavía tiene cursos sin aprobar."""
        for ciclo, lista in self.por_ciclo().items():
            if any(ec.situacion is not Situacion.APROBADO for ec in lista):
                return ciclo
        return None


class Evaluador:
    """Relaciona el historial de un estudiante con los cursos de un plan."""

    def __init__(self, equivalencias: list[Equivalencia] | None = None) -> None:
        self.equivalencias = sorted(equivalencias or [], key=lambda e: e.prioridad)
        self._regex = {e.id: re.compile(e.patron) for e in self.equivalencias}

    def sigla_en_plan(self, sigla: str, siglas_plan: set[str]) -> str | None:
        """Sigla del plan a la que corresponde una sigla real, o None si no corresponde a ninguna."""
        if sigla in siglas_plan:
            return sigla
        for eq in self.equivalencias:
            if eq.sigla_plan in siglas_plan and self._regex[eq.id].search(sigla):
                return eq.sigla_plan
        return None

    def evaluar(self, plan: PlanEstudio, historial: list[RegistroHistorial]) -> Malla:
        siglas_plan = plan.siglas
        cursos_ordenados = sorted(plan.cursos, key=lambda c: (c.ciclo, c.orden, c.sigla))
        estados = [EstadoCurso(curso=c) for c in cursos_ordenados]
        espacios: dict[str, list[EstadoCurso]] = {}
        for ec in estados:
            espacios.setdefault(ec.curso.sigla, []).append(ec)

        # Agrupa el historial por sigla del plan (y por sigla real dentro de ella).
        otros: list[RegistroHistorial] = []
        agrupado: dict[str, dict[str, list[RegistroHistorial]]] = {}
        for reg in sorted(historial, key=lambda r: (r.anno, r.periodo)):
            destino = self.sigla_en_plan(reg.sigla, siglas_plan)
            if destino is None:
                otros.append(reg)
            else:
                agrupado.setdefault(destino, {}).setdefault(reg.sigla, []).append(reg)

        for sigla_plan, por_sigla_real in agrupado.items():
            self._repartir(espacios[sigla_plan], por_sigla_real)

        for ec in estados:
            ec.intentos.sort(key=lambda r: (r.anno, r.periodo), reverse=True)

        self._evaluar_requisitos(estados, historial, siglas_plan)
        otros.sort(key=lambda r: (r.anno, r.periodo), reverse=True)
        return Malla(plan=plan, cursos=estados, otros_cursos=otros)

    @staticmethod
    def _repartir(espacios: list[EstadoCurso], por_sigla_real: dict[str, list[RegistroHistorial]]) -> None:
        """Asigna los cursos reales a los espacios del plan que comparten sigla.

        Lo normal es un solo espacio. Los bloques (p. ej. OPT408 en IX y X ciclo)
        aparecen varias veces: se llenan en orden, por créditos (o un curso por
        espacio cuando el bloque vale 0 créditos).
        """
        if len(espacios) == 1:
            for regs in por_sigla_real.values():
                espacios[0].intentos.extend(regs)
            return

        indice = 0
        acumulado = 0.0
        # Cursos reales en orden cronológico de su primer intento.
        for regs in sorted(por_sigla_real.values(), key=lambda rs: (rs[0].anno, rs[0].periodo)):
            espacio = espacios[min(indice, len(espacios) - 1)]
            espacio.intentos.extend(regs)
            if any(clasificar_estado(r.estado) in (Situacion.APROBADO, Situacion.MATRICULADO) for r in regs):
                capacidad = espacio.curso.creditos
                acumulado += max((r.creditos for r in regs), default=0) if capacidad else 1
                if acumulado >= (capacidad or 1):
                    indice += 1
                    acumulado = 0.0

    def _evaluar_requisitos(self, estados: list[EstadoCurso], historial: list[RegistroHistorial],
                            siglas_plan: set[str]) -> None:
        # Mejor situación alcanzada por cada sigla (real y su equivalente en el plan).
        mejor: dict[str, Situacion] = {}

        def registrar(sigla: str, situacion: Situacion) -> None:
            if situacion.rango > mejor.get(sigla, Situacion.PENDIENTE).rango:
                mejor[sigla] = situacion

        for reg in historial:
            situacion = clasificar_estado(reg.estado)
            registrar(reg.sigla, situacion)
            destino = self.sigla_en_plan(reg.sigla, siglas_plan)
            if destino:
                registrar(destino, situacion)

        for ec in estados:
            ec.requisitos = {s: mejor.get(s, Situacion.PENDIENTE) for s in ec.curso.requisitos}
            ec.correquisitos = {s: mejor.get(s, Situacion.PENDIENTE) for s in ec.curso.correquisitos}

        # Disponible = no aprobado ni matriculado, requisitos aprobados y cada
        # correquisito aprobado, matriculado o que se pueda llevar a la vez.
        cumple: dict[str, bool] = {}
        for ec in estados:
            cumple[ec.curso.sigla] = cumple.get(ec.curso.sigla, False) or ec.cumple_requisitos
        for ec in estados:
            if ec.situacion in (Situacion.APROBADO, Situacion.MATRICULADO):
                ec.disponible = False
                continue
            correq_ok = all(
                s in (Situacion.APROBADO, Situacion.MATRICULADO) or cumple.get(sigla, False)
                for sigla, s in ec.correquisitos.items()
            )
            ec.disponible = ec.cumple_requisitos and correq_ok

    def puntaje_plan(self, plan: PlanEstudio, historial: list[RegistroHistorial],
                     otros_planes: list[PlanEstudio]) -> int:
        """Cantidad de cursos del historial que sólo existen en este plan (no en los otros)."""
        ajenas = set().union(*(p.siglas for p in otros_planes)) if otros_planes else set()
        exclusivas = plan.siglas - ajenas
        return len({r.sigla for r in historial} & exclusivas)

    def sugerir_plan(self, planes: list[PlanEstudio], historial: list[RegistroHistorial]) -> PlanEstudio | None:
        """Elige el plan que mejor corresponde al historial; si empatan, el predeterminado."""
        if not planes:
            return None
        def clave(p: PlanEstudio) -> tuple[int, int]:
            otros = [o for o in planes if o.id != p.id]
            return self.puntaje_plan(p, historial, otros), int(p.predeterminado)
        return max(planes, key=clave)

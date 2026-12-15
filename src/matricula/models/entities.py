"""Entidades del dominio (objetos de datos simples)."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..utils import nuevo_id


@dataclass
class CursoPlan:
    sigla: str
    nombre: str
    creditos: float
    ciclo: int
    orden: int = 0
    requisitos: list[str] = field(default_factory=list)
    correquisitos: list[str] = field(default_factory=list)
    id: str = field(default_factory=nuevo_id)
    plan_id: str = ""


@dataclass
class PlanEstudio:
    codigo: str
    nombre: str
    carrera: str = ""
    enfasis: str = ""
    total_creditos: float = 0.0
    predeterminado: bool = False
    cursos: list[CursoPlan] = field(default_factory=list)
    id: str = field(default_factory=nuevo_id)
    creado_en: str = ""

    @property
    def siglas(self) -> set[str]:
        return {c.sigla for c in self.cursos}

    @property
    def ciclos(self) -> list[int]:
        return sorted({c.ciclo for c in self.cursos})

    def cursos_del_ciclo(self, ciclo: int) -> list[CursoPlan]:
        return sorted((c for c in self.cursos if c.ciclo == ciclo), key=lambda c: (c.orden, c.sigla))

    def __str__(self) -> str:
        return f"{self.codigo} - {self.nombre}"


@dataclass
class Equivalencia:
    patron: str
    sigla_plan: str
    descripcion: str = ""
    prioridad: int = 100
    id: str = field(default_factory=nuevo_id)


@dataclass
class RegistroHistorial:
    sigla: str
    nombre: str
    creditos: float = 0
    grupo: int = 0
    periodo: int = 0  # 1 = I ciclo, 2 = II ciclo, 3 = III ciclo (verano)
    anno: int = 0
    estado: str = ""
    nota: str = ""
    id: str = field(default_factory=nuevo_id)
    estudiante_id: str = ""

    @property
    def periodo_texto(self) -> str:
        romanos = {1: "I", 2: "II", 3: "III"}
        return f"{romanos.get(self.periodo, self.periodo)}-{self.anno}" if self.anno else ""


@dataclass
class Solicitud:
    sigla: str
    nombre: str
    creditos: float = 0
    autorizacion: str = ""
    declaracion_jurada: bool = False
    id: str = field(default_factory=nuevo_id)
    estudiante_id: str = ""


@dataclass
class Estudiante:
    carne: str
    nombre: str = ""
    correo: str = ""
    plan_id: str | None = None
    plan_manual: bool = False
    comentario_estudiante: str = ""
    comentario_profesor: str = ""
    id: str = field(default_factory=nuevo_id)
    actualizado_en: str = ""

    def __str__(self) -> str:
        return f"{self.carne} {self.nombre}"

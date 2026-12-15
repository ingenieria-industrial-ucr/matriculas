"""Capa Modelo: entidades, persistencia SQLite y reglas de negocio."""
from .database import Database
from .entities import CursoPlan, Equivalencia, Estudiante, PlanEstudio, RegistroHistorial, Solicitud
from .evaluador import EstadoCurso, Evaluador, Malla, Situacion, clasificar_estado
from .repositories import (
    EquivalenciaRepository,
    EstudianteRepository,
    HistorialRepository,
    PlanRepository,
    SolicitudRepository,
)

__all__ = [
    "Database", "CursoPlan", "Equivalencia", "Estudiante", "PlanEstudio", "RegistroHistorial",
    "Solicitud", "EstadoCurso", "Evaluador", "Malla", "Situacion", "clasificar_estado",
    "EquivalenciaRepository", "EstudianteRepository", "HistorialRepository", "PlanRepository",
    "SolicitudRepository",
]

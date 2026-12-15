"""Configuración general de la aplicación."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

APP_NOMBRE = "Matrícula"
APP_VERSION = "0.1.0"

# --- eMatrícula -------------------------------------------------------------
URL_LOGIN = "https://ematricula.ucr.ac.cr/ematricula/admin/loginAdmin.do"
URL_LISTADO = "https://ematricula.ucr.ac.cr/ematricula/admin/profesorExpedienteEstud.do"
URL_COMENTARIOS = "https://ematricula.ucr.ac.cr/ematricula/admin/showComentariosProfEstud.do?c={}"
URL_NOTAS = "https://ematricula.ucr.ac.cr/ematricula/admin/nivelAvance.do?c={}"

# --- Base de datos ------------------------------------------------------------
# Se puede cambiar con las variables de entorno MATRICULA_HOME y MATRICULA_DB.
DIRECTORIO_DATOS = Path(os.environ.get("MATRICULA_HOME", Path.home() / ".matricula"))
RUTA_BD = Path(os.environ.get("MATRICULA_DB", DIRECTORIO_DATOS / "matricula.db"))

# Ubicación usada cuando la aplicación se llamaba PreEII.
RUTA_BD_ANTERIOR = Path.home() / ".preeii" / "preeii.db"


def migrar_bd_anterior(destino: Path = RUTA_BD, origen: Path = RUTA_BD_ANTERIOR) -> bool:
    """Copia la base de datos de PreEII a la ubicación nueva, si aún no existe ahí.

    Se copia (no se mueve) para que la original quede como respaldo.
    Devuelve True si se copió.
    """
    destino, origen = Path(destino), Path(origen)
    if destino.exists() or not origen.exists():
        return False
    destino.parent.mkdir(parents=True, exist_ok=True)
    for sufijo in ("", "-wal", "-shm"):
        archivo = origen.with_name(origen.name + sufijo)
        if archivo.exists():
            shutil.copy2(archivo, destino.with_name(destino.name + sufijo))
    return True

# --- Planes de estudio de ejemplo ----------------------------------------------
# En el ejecutable instalado están en <carpeta del programa>\planes;
# en desarrollo, en la raíz del proyecto.
if getattr(sys, "frozen", False):
    DIRECTORIO_PLANES = Path(sys.executable).resolve().parent / "planes"
else:
    DIRECTORIO_PLANES = Path(__file__).resolve().parents[2]

# --- Estados del expediente (texto tal como lo muestra eMatrícula) ----------
ESTADOS_APROBADOS = {"APROBADO", "EQUIVALENTE", "CONVALIDADO"}
ESTADO_MATRICULADO = "MATRICULADO"
ESTADO_REPROBADO = "REPROBADO"
PREFIJO_RETIRO = "RETIR"  # "RETIRO DE MA", "RETIRADO", ...

# Equivalencias que se cargan al crear la base de datos.
# (patrón regex sobre la sigla real, sigla del plan, descripción)
# Una regla sólo se aplica si la sigla destino existe en el plan del estudiante
# y la sigla real no está ya en el plan.
EQUIVALENCIAS_PREDETERMINADAS: list[tuple[str, str, str]] = [
    (r"^EF", "EF-", "Actividad deportiva"),
    (r"^RP", "RP-1", "Repertorio"),
    (r"^EG03", "EG-", "Curso de arte"),
    (r"^EG012[46]", "EG-I", "Humanidades I"),
    (r"^EG012[57]", "EG-II", "Humanidades II"),
    (r"^SR00(0[1-8]|10)", "SR-I", "Seminario de Realidad Nacional I"),
    (r"^SR0(011|022|033|044|055|066|077|088|110)", "SR-II", "Seminario de Realidad Nacional II"),
    (r"^QU\d{4}", "OPT1333", "Bloque o cursos de química (plan nuevo)"),
    (r"^LM\d{4}", "OPT1331", "Cursos de inglés (plan nuevo)"),
    (r"^II\d{4}", "OPT408", "Bloque de optativos (plan viejo)"),
]

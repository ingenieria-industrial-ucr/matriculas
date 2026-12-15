"""PreEII - Software de soporte de revisión de prematrículas (Escuela de Ingeniería Industrial, UCR).

Arquitectura MVC:
  models/       entidades, SQLite (llaves UUIDv6) y reglas de evaluación del expediente
  views/        interfaz Tkinter
  controllers/  coordinación entre vistas, modelos y servicios
  services/     lectura de eMatrícula (HTML/texto) y Excel
"""
from .config import APP_VERSION as __version__


def main() -> None:
    from .app import main as _main

    _main()

"""Punto de entrada: arma el modelo, los controladores y la vista."""
from __future__ import annotations

import argparse

from .config import RUTA_BD, migrar_bd_anterior
from .controllers import EstudianteController, PlanController
from .models import Database


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="matricula", description="Revisión de prematrículas (UCR)")
    parser.add_argument("--bd", default=str(RUTA_BD), help=f"ruta de la base de datos SQLite (por defecto {RUTA_BD})")
    args = parser.parse_args(argv)

    if args.bd == str(RUTA_BD):
        migrar_bd_anterior()  # trae los datos de la versión anterior (PreEII), si existen

    from .views import MainWindow  # importación tardía: tkinter sólo se carga al abrir la interfaz

    db = Database(args.bd)
    try:
        ventana = MainWindow(EstudianteController(db), PlanController(db), args.bd)
        ventana.mainloop()
    finally:
        db.cerrar()


if __name__ == "__main__":
    main()

"""Lanzador de Matrícula para PyInstaller.

PyInstaller necesita un script de entrada sin importaciones relativas; este
archivo sólo importa y ejecuta la aplicación del paquete ``matricula``.

Generar el ejecutable (desde la raíz del proyecto):

    pyinstaller --onefile --windowed --name Matricula --paths src matricula_launcher.py
"""
import os
import sys

# Permite ejecutar este archivo directamente sin instalar el paquete.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from matricula.app import main  # noqa: E402

if __name__ == "__main__":
    main()

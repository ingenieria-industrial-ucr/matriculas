"""Genera el archivo de versión de Windows que PyInstaller incrusta en Matricula.exe.

SignPath exige que los binarios firmados tengan nombre de producto y versión.
La versión se toma de src/matricula/config.py (APP_VERSION).

Uso:  python installer/version_info.py build/version_info.txt
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PRODUCTO = "Matricula"
DESCRIPCION = "Matrícula - Pre-enrollment review support software"
AUTOR = "Mauricio Andrés Zamora Hernández"


def leer_version() -> str:
    texto = (RAIZ / "src" / "matricula" / "config.py").read_text(encoding="utf-8")
    return re.search(r'APP_VERSION\s*=\s*"([^"]+)"', texto).group(1)


def como_tupla(version: str) -> tuple[int, int, int, int]:
    """'0.1.0' -> (0, 1, 0, 0); ignora sufijos como 'rc1'."""
    numeros = [int(n) for n in re.findall(r"\d+", version.split("+")[0])][:4]
    return tuple(numeros + [0] * (4 - len(numeros)))  # type: ignore[return-value]


def generar(version: str) -> str:
    t = como_tupla(version)
    cadenas = {
        "CompanyName": AUTOR,
        "FileDescription": DESCRIPCION,
        "FileVersion": version,
        "InternalName": PRODUCTO,
        "LegalCopyright": f"MIT License - {AUTOR}",
        "OriginalFilename": f"{PRODUCTO}.exe",
        "ProductName": PRODUCTO,
        "ProductVersion": version,
    }
    filas = ",\n".join(f"          StringStruct({k!r}, {v!r})" for k, v in cadenas.items())
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={t}, prodvers={t},
    mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
{filas}
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


if __name__ == "__main__":
    destino = Path(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "build" / "version_info.txt")
    destino.parent.mkdir(parents=True, exist_ok=True)
    version = leer_version()
    destino.write_text(generar(version), encoding="utf-8")
    print(f"{destino} ({PRODUCTO} {version})")

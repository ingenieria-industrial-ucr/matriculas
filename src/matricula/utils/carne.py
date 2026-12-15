"""Validación del carné estudiantil de la UCR.

Formatos admitidos:

* ``C05999`` - letra + 5 dígitos (formato tradicional).
* ``C6C422`` - letra + dígito + **letra** + 3 dígitos (formato nuevo: el
  tercer carácter puede ser una letra).
* ``912345`` / ``12345`` - carnés antiguos sólo numéricos.
"""
from __future__ import annotations

import re

# Patrón sin anclas para reutilizar dentro de otras expresiones regulares.
PATRON_CARNE = r"(?:[A-Z]\d[A-Z0-9]\d{3}|\d{5,6})"

_RE_CARNE = re.compile(rf"^{PATRON_CARNE}$")


def normalizar_carne(carne: str | None) -> str:
    """Quita espacios y pasa a mayúsculas."""
    return (carne or "").strip().upper()


def es_carne_valido(carne: str | None) -> bool:
    return bool(_RE_CARNE.match(normalizar_carne(carne)))

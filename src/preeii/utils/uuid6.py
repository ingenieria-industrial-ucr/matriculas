"""Generación de identificadores UUID versión 6 (RFC 9562).

UUIDv6 es un UUID ordenado por tiempo: los identificadores generados más tarde
se ordenan después de los anteriores, lo que los hace buenos como llave primaria
en SQLite (los índices quedan casi en orden de inserción).

Python 3.14 trae ``uuid.uuid6``; para versiones anteriores se usa esta
implementación propia, sin dependencias externas.
"""
from __future__ import annotations

import secrets
import threading
import time
import uuid

__all__ = ["uuid6", "nuevo_id"]

# Cantidad de intervalos de 100 ns entre 1582-10-15 (época gregoriana) y 1970-01-01.
_OFFSET_GREGORIANO = 0x01B21DD213814000

_candado = threading.Lock()
_ultimo_timestamp = 0


def _uuid6_propio() -> uuid.UUID:
    global _ultimo_timestamp
    with _candado:
        timestamp = time.time_ns() // 100 + _OFFSET_GREGORIANO
        # Garantiza orden estricto aunque se generen varios en el mismo tick.
        if timestamp <= _ultimo_timestamp:
            timestamp = _ultimo_timestamp + 1
        _ultimo_timestamp = timestamp

    time_high_mid = (timestamp >> 12) & 0xFFFF_FFFF_FFFF  # 48 bits más significativos
    time_low = timestamp & 0x0FFF  # 12 bits menos significativos
    clock_seq = secrets.randbits(14)
    nodo = secrets.randbits(48)  # RFC 9562 recomienda nodo aleatorio

    valor = (
        (time_high_mid << 80)
        | (0x6 << 76)  # versión 6
        | (time_low << 64)
        | (0b10 << 62)  # variante RFC 4122/9562
        | (clock_seq << 48)
        | nodo
    )
    return uuid.UUID(int=valor)


def uuid6() -> uuid.UUID:
    """Devuelve un nuevo UUID versión 6."""
    nativo = getattr(uuid, "uuid6", None)
    if nativo is not None:
        return nativo()
    return _uuid6_propio()


def nuevo_id() -> str:
    """UUIDv6 como texto (forma canónica de 36 caracteres), usado como llave primaria."""
    return str(uuid6())

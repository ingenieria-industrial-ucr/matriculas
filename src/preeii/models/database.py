"""Conexión y esquema de la base de datos SQLite.

Todas las llaves primarias son UUIDv6 guardados como TEXT (36 caracteres).
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from ..config import EQUIVALENCIAS_PREDETERMINADAS
from ..utils import nuevo_id

VERSION_ESQUEMA = 1

ESQUEMA = """
CREATE TABLE IF NOT EXISTS plan_estudio (
    id              TEXT PRIMARY KEY,
    codigo          TEXT NOT NULL UNIQUE,
    nombre          TEXT NOT NULL,
    carrera         TEXT NOT NULL DEFAULT '',
    enfasis         TEXT NOT NULL DEFAULT '',
    total_creditos  REAL NOT NULL DEFAULT 0,
    predeterminado  INTEGER NOT NULL DEFAULT 0,
    creado_en       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS plan_curso (
    id        TEXT PRIMARY KEY,
    plan_id   TEXT NOT NULL REFERENCES plan_estudio(id) ON DELETE CASCADE,
    ciclo     INTEGER NOT NULL,
    orden     INTEGER NOT NULL DEFAULT 0,
    sigla     TEXT NOT NULL,
    nombre    TEXT NOT NULL,
    creditos  REAL NOT NULL DEFAULT 0,
    UNIQUE (plan_id, ciclo, sigla)
);
CREATE INDEX IF NOT EXISTS ix_plan_curso_plan ON plan_curso(plan_id, ciclo, orden);

CREATE TABLE IF NOT EXISTS plan_curso_requisito (
    id              TEXT PRIMARY KEY,
    plan_curso_id   TEXT NOT NULL REFERENCES plan_curso(id) ON DELETE CASCADE,
    sigla           TEXT NOT NULL,
    tipo            TEXT NOT NULL CHECK (tipo IN ('REQ', 'CORREQ')),
    UNIQUE (plan_curso_id, sigla, tipo)
);

CREATE TABLE IF NOT EXISTS equivalencia (
    id           TEXT PRIMARY KEY,
    patron       TEXT NOT NULL,
    sigla_plan   TEXT NOT NULL,
    descripcion  TEXT NOT NULL DEFAULT '',
    prioridad    INTEGER NOT NULL DEFAULT 100,
    UNIQUE (patron, sigla_plan)
);

CREATE TABLE IF NOT EXISTS estudiante (
    id                    TEXT PRIMARY KEY,
    carne                 TEXT NOT NULL UNIQUE,
    nombre                TEXT NOT NULL DEFAULT '',
    correo                TEXT NOT NULL DEFAULT '',
    plan_id               TEXT REFERENCES plan_estudio(id) ON DELETE SET NULL,
    plan_manual           INTEGER NOT NULL DEFAULT 0,
    comentario_estudiante TEXT NOT NULL DEFAULT '',
    comentario_profesor   TEXT NOT NULL DEFAULT '',
    actualizado_en        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS historial (
    id             TEXT PRIMARY KEY,
    estudiante_id  TEXT NOT NULL REFERENCES estudiante(id) ON DELETE CASCADE,
    sigla          TEXT NOT NULL,
    nombre         TEXT NOT NULL DEFAULT '',
    creditos       REAL NOT NULL DEFAULT 0,
    grupo          INTEGER NOT NULL DEFAULT 0,
    periodo        INTEGER NOT NULL DEFAULT 0,
    anno           INTEGER NOT NULL DEFAULT 0,
    estado         TEXT NOT NULL DEFAULT '',
    nota           TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_historial_estudiante ON historial(estudiante_id, anno, periodo);

CREATE TABLE IF NOT EXISTS solicitud (
    id                  TEXT PRIMARY KEY,
    estudiante_id       TEXT NOT NULL REFERENCES estudiante(id) ON DELETE CASCADE,
    sigla               TEXT NOT NULL,
    nombre              TEXT NOT NULL DEFAULT '',
    creditos            REAL NOT NULL DEFAULT 0,
    autorizacion        TEXT NOT NULL DEFAULT '',
    declaracion_jurada  INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_solicitud_estudiante ON solicitud(estudiante_id);
"""


def ahora_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Database:
    """Envoltorio pequeño sobre sqlite3 con transacciones y esquema."""

    def __init__(self, ruta: str | Path) -> None:
        self.ruta = str(ruta)
        if self.ruta != ":memory:":
            Path(self.ruta).parent.mkdir(parents=True, exist_ok=True)
        self.conexion = sqlite3.connect(self.ruta, check_same_thread=False)
        self.conexion.row_factory = sqlite3.Row
        self.conexion.execute("PRAGMA foreign_keys = ON")
        self._crear_esquema()

    def _crear_esquema(self) -> None:
        with self.transaccion() as cur:
            cur.executescript(ESQUEMA)
            version = cur.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                self._cargar_equivalencias(cur)
                cur.execute(f"PRAGMA user_version = {VERSION_ESQUEMA}")

    @staticmethod
    def _cargar_equivalencias(cur: sqlite3.Cursor) -> None:
        for prioridad, (patron, sigla, descripcion) in enumerate(EQUIVALENCIAS_PREDETERMINADAS, start=1):
            cur.execute(
                "INSERT OR IGNORE INTO equivalencia (id, patron, sigla_plan, descripcion, prioridad) "
                "VALUES (?, ?, ?, ?, ?)",
                (nuevo_id(), patron, sigla, descripcion, prioridad * 10),
            )

    @contextmanager
    def transaccion(self) -> Iterator[sqlite3.Cursor]:
        """Ejecuta un bloque en una transacción: confirma al final o revierte si hay error."""
        cur = self.conexion.cursor()
        try:
            yield cur
            self.conexion.commit()
        except Exception:
            self.conexion.rollback()
            raise
        finally:
            cur.close()

    def consultar(self, sql: str, parametros: tuple = ()) -> list[sqlite3.Row]:
        return self.conexion.execute(sql, parametros).fetchall()

    def cerrar(self) -> None:
        self.conexion.close()

"""Acceso a datos: cada repositorio traduce entre filas SQLite y entidades."""
from __future__ import annotations

import sqlite3

from ..utils import nuevo_id
from .database import Database, ahora_iso
from .entities import (
    CursoPlan,
    Equivalencia,
    Estudiante,
    PlanEstudio,
    RegistroHistorial,
    Solicitud,
)


class PlanRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # --- lectura ------------------------------------------------------------
    def listar(self, con_cursos: bool = False) -> list[PlanEstudio]:
        filas = self.db.consultar("SELECT * FROM plan_estudio ORDER BY predeterminado DESC, codigo")
        planes = [self._plan_desde_fila(f) for f in filas]
        if con_cursos:
            for plan in planes:
                plan.cursos = self._cursos_del_plan(plan.id)
        return planes

    def obtener(self, plan_id: str) -> PlanEstudio | None:
        filas = self.db.consultar("SELECT * FROM plan_estudio WHERE id = ?", (plan_id,))
        if not filas:
            return None
        plan = self._plan_desde_fila(filas[0])
        plan.cursos = self._cursos_del_plan(plan.id)
        return plan

    def obtener_por_codigo(self, codigo: str) -> PlanEstudio | None:
        filas = self.db.consultar("SELECT id FROM plan_estudio WHERE codigo = ?", (codigo,))
        return self.obtener(filas[0]["id"]) if filas else None

    def _cursos_del_plan(self, plan_id: str) -> list[CursoPlan]:
        filas = self.db.consultar(
            "SELECT * FROM plan_curso WHERE plan_id = ? ORDER BY ciclo, orden, sigla", (plan_id,)
        )
        cursos = {
            f["id"]: CursoPlan(
                id=f["id"], plan_id=f["plan_id"], ciclo=f["ciclo"], orden=f["orden"],
                sigla=f["sigla"], nombre=f["nombre"], creditos=f["creditos"],
            )
            for f in filas
        }
        reqs = self.db.consultar(
            "SELECT r.* FROM plan_curso_requisito r JOIN plan_curso c ON c.id = r.plan_curso_id "
            "WHERE c.plan_id = ? ORDER BY r.sigla",
            (plan_id,),
        )
        for r in reqs:
            curso = cursos[r["plan_curso_id"]]
            (curso.requisitos if r["tipo"] == "REQ" else curso.correquisitos).append(r["sigla"])
        return list(cursos.values())

    @staticmethod
    def _plan_desde_fila(f: sqlite3.Row) -> PlanEstudio:
        return PlanEstudio(
            id=f["id"], codigo=f["codigo"], nombre=f["nombre"], carrera=f["carrera"],
            enfasis=f["enfasis"], total_creditos=f["total_creditos"],
            predeterminado=bool(f["predeterminado"]), creado_en=f["creado_en"],
        )

    # --- escritura ----------------------------------------------------------
    def guardar(self, plan: PlanEstudio) -> PlanEstudio:
        """Inserta o reemplaza el plan completo (encabezado + cursos + requisitos).

        Si ya existe un plan con el mismo id se conservan sus estudiantes asignados.
        """
        if not plan.creado_en:
            plan.creado_en = ahora_iso()
        with self.db.transaccion() as cur:
            cur.execute(
                "INSERT INTO plan_estudio (id, codigo, nombre, carrera, enfasis, total_creditos, predeterminado, creado_en) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET codigo=excluded.codigo, nombre=excluded.nombre, "
                "carrera=excluded.carrera, enfasis=excluded.enfasis, total_creditos=excluded.total_creditos",
                (plan.id, plan.codigo, plan.nombre, plan.carrera, plan.enfasis,
                 plan.total_creditos, int(plan.predeterminado), plan.creado_en),
            )
            cur.execute("DELETE FROM plan_curso WHERE plan_id = ?", (plan.id,))
            for curso in plan.cursos:
                curso.plan_id = plan.id
                cur.execute(
                    "INSERT INTO plan_curso (id, plan_id, ciclo, orden, sigla, nombre, creditos) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (curso.id, plan.id, curso.ciclo, curso.orden, curso.sigla, curso.nombre, curso.creditos),
                )
                self._insertar_requisitos(cur, curso)
            if plan.predeterminado:
                cur.execute("UPDATE plan_estudio SET predeterminado = (id = ?)", (plan.id,))
        return plan

    @staticmethod
    def _insertar_requisitos(cur: sqlite3.Cursor, curso: CursoPlan) -> None:
        for tipo, siglas in (("REQ", curso.requisitos), ("CORREQ", curso.correquisitos)):
            for sigla in dict.fromkeys(siglas):  # sin duplicados, conserva el orden
                cur.execute(
                    "INSERT INTO plan_curso_requisito (id, plan_curso_id, sigla, tipo) VALUES (?, ?, ?, ?)",
                    (nuevo_id(), curso.id, sigla, tipo),
                )

    def actualizar_datos(self, plan_id: str, codigo: str, nombre: str) -> None:
        with self.db.transaccion() as cur:
            cur.execute("UPDATE plan_estudio SET codigo = ?, nombre = ? WHERE id = ?", (codigo, nombre, plan_id))

    def marcar_predeterminado(self, plan_id: str) -> None:
        with self.db.transaccion() as cur:
            cur.execute("UPDATE plan_estudio SET predeterminado = (id = ?)", (plan_id,))

    def eliminar(self, plan_id: str) -> None:
        with self.db.transaccion() as cur:
            cur.execute("DELETE FROM plan_estudio WHERE id = ?", (plan_id,))

    def contar_estudiantes(self, plan_id: str) -> int:
        return self.db.consultar("SELECT COUNT(*) FROM estudiante WHERE plan_id = ?", (plan_id,))[0][0]


class EquivalenciaRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def listar(self) -> list[Equivalencia]:
        return [
            Equivalencia(id=f["id"], patron=f["patron"], sigla_plan=f["sigla_plan"],
                         descripcion=f["descripcion"], prioridad=f["prioridad"])
            for f in self.db.consultar("SELECT * FROM equivalencia ORDER BY prioridad, patron")
        ]

    def guardar(self, eq: Equivalencia) -> Equivalencia:
        with self.db.transaccion() as cur:
            cur.execute(
                "INSERT INTO equivalencia (id, patron, sigla_plan, descripcion, prioridad) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET patron=excluded.patron, sigla_plan=excluded.sigla_plan, "
                "descripcion=excluded.descripcion, prioridad=excluded.prioridad",
                (eq.id, eq.patron, eq.sigla_plan, eq.descripcion, eq.prioridad),
            )
        return eq

    def eliminar(self, eq_id: str) -> None:
        with self.db.transaccion() as cur:
            cur.execute("DELETE FROM equivalencia WHERE id = ?", (eq_id,))


class EstudianteRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def listar(self, filtro: str = "") -> list[Estudiante]:
        patron = f"%{filtro.strip()}%"
        filas = self.db.consultar(
            "SELECT * FROM estudiante WHERE carne LIKE ? OR nombre LIKE ? ORDER BY carne",
            (patron, patron),
        )
        return [self._desde_fila(f) for f in filas]

    def obtener(self, estudiante_id: str) -> Estudiante | None:
        filas = self.db.consultar("SELECT * FROM estudiante WHERE id = ?", (estudiante_id,))
        return self._desde_fila(filas[0]) if filas else None

    def obtener_por_carne(self, carne: str) -> Estudiante | None:
        filas = self.db.consultar("SELECT * FROM estudiante WHERE carne = ?", (carne,))
        return self._desde_fila(filas[0]) if filas else None

    @staticmethod
    def _desde_fila(f: sqlite3.Row) -> Estudiante:
        return Estudiante(
            id=f["id"], carne=f["carne"], nombre=f["nombre"], correo=f["correo"],
            plan_id=f["plan_id"], plan_manual=bool(f["plan_manual"]),
            comentario_estudiante=f["comentario_estudiante"],
            comentario_profesor=f["comentario_profesor"], actualizado_en=f["actualizado_en"],
        )

    def guardar(self, e: Estudiante) -> Estudiante:
        """Inserta o actualiza por carné (el carné es único); conserva el id existente."""
        e.actualizado_en = ahora_iso()
        existente = self.obtener_por_carne(e.carne)
        if existente:
            e.id = existente.id
        with self.db.transaccion() as cur:
            cur.execute(
                "INSERT INTO estudiante (id, carne, nombre, correo, plan_id, plan_manual, "
                "comentario_estudiante, comentario_profesor, actualizado_en) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET nombre=excluded.nombre, correo=excluded.correo, "
                "plan_id=excluded.plan_id, plan_manual=excluded.plan_manual, "
                "comentario_estudiante=excluded.comentario_estudiante, "
                "comentario_profesor=excluded.comentario_profesor, actualizado_en=excluded.actualizado_en",
                (e.id, e.carne, e.nombre, e.correo, e.plan_id, int(e.plan_manual),
                 e.comentario_estudiante, e.comentario_profesor, e.actualizado_en),
            )
        return e

    def asignar_plan(self, estudiante_id: str, plan_id: str | None, manual: bool) -> None:
        with self.db.transaccion() as cur:
            cur.execute(
                "UPDATE estudiante SET plan_id = ?, plan_manual = ?, actualizado_en = ? WHERE id = ?",
                (plan_id, int(manual), ahora_iso(), estudiante_id),
            )

    def eliminar(self, estudiante_id: str) -> None:
        with self.db.transaccion() as cur:
            cur.execute("DELETE FROM estudiante WHERE id = ?", (estudiante_id,))


class HistorialRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def listar(self, estudiante_id: str) -> list[RegistroHistorial]:
        filas = self.db.consultar(
            "SELECT * FROM historial WHERE estudiante_id = ? ORDER BY anno DESC, periodo DESC, sigla",
            (estudiante_id,),
        )
        return [
            RegistroHistorial(
                id=f["id"], estudiante_id=f["estudiante_id"], sigla=f["sigla"], nombre=f["nombre"],
                creditos=f["creditos"], grupo=f["grupo"], periodo=f["periodo"], anno=f["anno"],
                estado=f["estado"], nota=f["nota"],
            )
            for f in filas
        ]

    def reemplazar(self, estudiante_id: str, registros: list[RegistroHistorial]) -> None:
        """Sustituye el expediente completo del estudiante por los registros dados."""
        with self.db.transaccion() as cur:
            cur.execute("DELETE FROM historial WHERE estudiante_id = ?", (estudiante_id,))
            cur.executemany(
                "INSERT INTO historial (id, estudiante_id, sigla, nombre, creditos, grupo, periodo, anno, estado, nota) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (r.id, estudiante_id, r.sigla, r.nombre, r.creditos, r.grupo,
                     r.periodo, r.anno, r.estado, r.nota)
                    for r in registros
                ],
            )


class SolicitudRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def listar(self, estudiante_id: str) -> list[Solicitud]:
        filas = self.db.consultar("SELECT * FROM solicitud WHERE estudiante_id = ? ORDER BY sigla", (estudiante_id,))
        return [
            Solicitud(id=f["id"], estudiante_id=f["estudiante_id"], sigla=f["sigla"], nombre=f["nombre"],
                      creditos=f["creditos"], autorizacion=f["autorizacion"],
                      declaracion_jurada=bool(f["declaracion_jurada"]))
            for f in filas
        ]

    def reemplazar(self, estudiante_id: str, solicitudes: list[Solicitud]) -> None:
        with self.db.transaccion() as cur:
            cur.execute("DELETE FROM solicitud WHERE estudiante_id = ?", (estudiante_id,))
            cur.executemany(
                "INSERT INTO solicitud (id, estudiante_id, sigla, nombre, creditos, autorizacion, declaracion_jurada) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(s.id, estudiante_id, s.sigla, s.nombre, s.creditos, s.autorizacion, int(s.declaracion_jurada))
                 for s in solicitudes],
            )

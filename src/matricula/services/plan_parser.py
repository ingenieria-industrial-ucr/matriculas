"""Lee la página "Planes de Estudio" de eMatrícula (guardada como .html o .txt)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

from ..models.entities import CursoPlan, PlanEstudio
from ..utils import PATRON_CARNE

_ROMANOS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def romano_a_entero(texto: str) -> int:
    total, previo = 0, 0
    for letra in reversed(texto.strip().upper()):
        valor = _ROMANOS[letra]
        total += -valor if valor < previo else valor
        previo = max(previo, valor)
    return total


@dataclass
class PlanLeido:
    plan: PlanEstudio
    carne: str = ""
    nombre_estudiante: str = ""
    advertencias: list[str] = field(default_factory=list)


class _ParserPlan(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.titulos: list[str] = []
        self.filas: list[tuple[str | None, list[str]]] = []
        self._en_h2 = False
        self._en_td = False
        self._buffer = ""
        self._celdas: list[str] = []
        self._ciclo: str | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "h2":
            self._en_h2, self._buffer = True, ""
        elif tag == "td":
            self._en_td, self._buffer = True, ""
        elif tag == "tr":
            self._celdas = []

    def handle_endtag(self, tag):
        if tag == "h2" and self._en_h2:
            self._en_h2 = False
            texto = " ".join(self._buffer.split())
            self.titulos.append(texto)
            if re.fullmatch(r"[IVXLC]+ Ciclo", texto):
                self._ciclo = texto.split()[0]
        elif tag == "td" and self._en_td:
            self._en_td = False
            self._celdas.append(" ".join(unescape(self._buffer).replace("\xa0", " ").split()))
        elif tag == "tr" and self._celdas:
            self.filas.append((self._ciclo, self._celdas))
            self._celdas = []

    def handle_data(self, data):
        if self._en_h2 or self._en_td:
            self._buffer += data


def leer_texto(ruta: str | Path) -> str:
    """Lee el archivo probando UTF-8 y luego Latin-1 (eMatrícula declara iso-8859-1)."""
    datos = Path(ruta).read_bytes()
    for codificacion in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return datos.decode(codificacion)
        except UnicodeDecodeError:
            continue
    return datos.decode("latin-1", errors="replace")


def parsear_plan_html(html: str, codigo: str = "", nombre: str = "") -> PlanLeido:
    parser = _ParserPlan()
    parser.feed(html)

    carne = nombre_estudiante = ""
    carrera = enfasis = ""
    for titulo in parser.titulos:
        m = re.match(rf"Carn[ée]:\s*({PATRON_CARNE})\s*(.*)", titulo)
        if m:
            carne, nombre_estudiante = m.group(1), m.group(2).strip()
        m = re.match(r"Plan de Estudio para\s+(.*)", titulo)
        if m:
            partes = m.group(1).split(" - ", 1)
            carrera = partes[0].strip()
            enfasis = partes[1].strip() if len(partes) > 1 else ""

    cursos: list[CursoPlan] = []
    total = 0.0
    advertencias: list[str] = []
    vistos: set[tuple[int, str]] = set()
    for ciclo_romano, celdas in parser.filas:
        if len(celdas) < 3:
            continue
        sigla, curso, creditos = celdas[0], celdas[1], celdas[2]
        if not sigla:
            if curso.lower().startswith("total"):
                total = _a_float(creditos)
            continue
        if ciclo_romano is None:
            advertencias.append(f"Curso {sigla} fuera de un ciclo; se ignoró.")
            continue
        ciclo = romano_a_entero(ciclo_romano)
        if (ciclo, sigla) in vistos:
            advertencias.append(f"Curso {sigla} repetido en el ciclo {ciclo_romano}; se ignoró.")
            continue
        vistos.add((ciclo, sigla))
        cursos.append(CursoPlan(
            sigla=sigla,
            nombre=curso,
            creditos=_a_float(creditos),
            ciclo=ciclo,
            orden=len([c for c in cursos if c.ciclo == ciclo]),
            requisitos=celdas[3].split() if len(celdas) > 3 else [],
            correquisitos=celdas[4].split() if len(celdas) > 4 else [],
        ))

    if not cursos:
        raise ValueError("El archivo no contiene cursos de un plan de estudios de eMatrícula.")

    plan = PlanEstudio(
        codigo=codigo or carrera or "PLAN",
        nombre=nombre or (f"{carrera} - {enfasis}" if enfasis else carrera) or "Plan de estudios",
        carrera=carrera,
        enfasis=enfasis,
        total_creditos=total or sum(c.creditos for c in cursos),
        cursos=cursos,
    )
    return PlanLeido(plan=plan, carne=carne, nombre_estudiante=nombre_estudiante, advertencias=advertencias)


def parsear_plan_archivo(ruta: str | Path, codigo: str = "", nombre: str = "") -> PlanLeido:
    return parsear_plan_html(leer_texto(ruta), codigo, nombre)


def _a_float(texto: str) -> float:
    try:
        return float(texto.replace(",", "."))
    except (ValueError, AttributeError):
        return 0.0

"""Lectura de expedientes y prematrículas de eMatrícula.

* HTML de la página de nivel de avance (descarga automática).
* HTML del listado de estudiantes asignados al profesor.
* Texto copiado desde el navegador al portapapeles.
"""
from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

from ..models.entities import RegistroHistorial, Solicitud
from ..utils import PATRON_CARNE

_PERIODOS = {"I": 1, "II": 2, "III": 3, "1": 1, "2": 2, "3": 3}


def periodo_a_entero(texto: str) -> int:
    return _PERIODOS.get(str(texto).strip().upper(), 0)


def _entero(texto) -> int:
    try:
        return int(float(str(texto).strip()))
    except (ValueError, TypeError):
        return 0


def _nota(texto) -> str:
    texto = "" if texto is None else str(texto).strip()
    try:
        return str(float(texto.replace(",", ".")))
    except ValueError:
        return texto


def crear_registro(sigla, nombre, creditos, grupo, periodo, anno, estado, nota) -> RegistroHistorial:
    return RegistroHistorial(
        sigla=str(sigla).strip().upper(),
        nombre=str(nombre or "").strip(),
        creditos=float(_entero(creditos)) if str(creditos).strip() else 0.0,
        grupo=_entero(grupo),
        periodo=periodo if isinstance(periodo, int) else periodo_a_entero(periodo),
        anno=_entero(anno),
        estado=str(estado or "").strip().upper(),
        nota=_nota(nota),
    )


# --- HTML: nivel de avance ----------------------------------------------------
class _ParserExpediente(HTMLParser):
    """Recorre las filas de la tabla del expediente (7 celdas por fila)."""

    def __init__(self) -> None:
        super().__init__()
        self.filas: list[list[str]] = []
        self._en_td = False
        self._celdas: list[str] = []
        self._buffer = ""

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._celdas = []
        elif tag == "td":
            self._en_td, self._buffer = True, ""

    def handle_endtag(self, tag):
        if tag == "td" and self._en_td:
            self._en_td = False
            self._celdas.append(" ".join(self._buffer.split()))
        elif tag == "tr":
            if len(self._celdas) >= 7:
                self.filas.append(self._celdas)
            self._celdas = []

    def handle_data(self, data):
        if self._en_td:
            self._buffer += data


def parsear_expediente_html(html: str) -> list[RegistroHistorial]:
    """Columnas: sigla, curso, créditos, grupo, "SEM AÑO", estado, nota."""
    parser = _ParserExpediente()
    parser.feed(html)
    registros = []
    for celdas in parser.filas:
        sigla = celdas[0]
        if not re.fullmatch(r"[A-Z]{2,3}-?[A-Z0-9]{1,5}", sigla or ""):
            continue
        partes = celdas[4].split()
        periodo, anno = (partes + ["", ""])[:2]
        registros.append(crear_registro(sigla, celdas[1], celdas[2], celdas[3], periodo, anno, celdas[5], celdas[6]))
    return registros


# --- HTML: listado de estudiantes -------------------------------------------
@dataclass
class EstudianteListado:
    clave: str
    carne: str
    nombre: str
    correo: str = ""


class _ParserListado(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.lista: list[list[str]] = []
        self._detectado = False
        self._contador = 0
        self._datos: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "input":
            dic = dict(attrs)
            if dic.get("name") == "radio" and dic.get("value"):
                clave = "!!".join(dic["value"].split(","))
                clave = base64.b64encode(clave.encode("utf-8")).decode("utf-8")
                self._detectado = True
                self._contador = 0
                self._datos = [clave]
                self.lista.append(self._datos)
        if tag == "td" and self._detectado:
            self._contador += 1
            if self._contador == 5:
                self._contador = 0
                self._detectado = False

    def handle_data(self, data):
        if self._detectado and data.strip():
            self._datos.append(data.strip())


def parsear_listado_html(html: str) -> list[EstudianteListado]:
    parser = _ParserListado()
    parser.feed(html)
    salida = []
    for datos in parser.lista:
        if len(datos) >= 3:
            correo = datos[-1] if "@" in datos[-1] else ""
            salida.append(EstudianteListado(clave=datos[0], carne=datos[1].upper(), nombre=datos[2], correo=correo))
    return salida


# --- Texto del portapapeles ---------------------------------------------------
@dataclass
class TextoProcesado:
    tipo: str  # "expediente" o "prematricula"
    carne: str
    nombre: str
    historial: list[RegistroHistorial] = field(default_factory=list)
    solicitudes: list[Solicitud] = field(default_factory=list)
    comentario_estudiante: str = ""
    comentario_profesor: str = ""


_FIN = r"\r?\n"


def identificar_tipo(texto: str) -> str | None:
    if re.search("Cursos solicitados en prematrícula", texto):
        return "prematricula"
    if re.search("Expediente académico", texto):
        return "expediente"
    return None


def procesar_texto(texto: str) -> TextoProcesado:
    tipo = identificar_tipo(texto)
    if tipo == "prematricula":
        return _procesar_prematricula(texto)
    if tipo == "expediente":
        return _procesar_expediente_texto(texto)
    raise ValueError("El texto no es un expediente académico ni una prematrícula de eMatrícula.")


def _procesar_expediente_texto(texto: str) -> TextoProcesado:
    m = re.search(rf"Carné:\s+({PATRON_CARNE})\s+([\w ]+?)\s*{_FIN}", texto)
    if not m:
        raise ValueError("No se encontró el carné del estudiante en el texto.")
    carne, nombre = m.group(1), m.group(2).strip()
    patron = re.compile(
        r"([A-Z]{2}\d{4})\s+([\.:\dA-Z\(\) ÁÉÍÓÚÑÜ]+?)\s+(\d{1,2})\s+(\d{1,3})\s+(I{1,3})\s+(\d{4})\s+([A-Z ]+?)\s+(\S.*?)\s*"
        + _FIN
    )
    historial = [crear_registro(*mm.groups()) for mm in patron.finditer(texto)]
    return TextoProcesado("expediente", carne, nombre, historial=historial)


def _procesar_prematricula(texto: str) -> TextoProcesado:
    m_carne = re.search(rf"Carné:\s+({PATRON_CARNE})\s*{_FIN}", texto)
    if not m_carne:
        raise ValueError("No se encontró el carné del estudiante en el texto.")
    m_nombre = re.search(rf"Nombre:\s+([\w ]+?)\s*{_FIN}", texto)
    m_ce = re.search(rf"Comentario del estudiante\s*{_FIN}(.*){_FIN}", texto, re.IGNORECASE)
    m_cp = re.search(rf"Comentario hacia el Estudiante\s*{_FIN}(.*){_FIN}", texto, re.IGNORECASE)

    comentario_estudiante = m_ce.group(1).strip() if m_ce else ""
    if comentario_estudiante.startswith("Cantidad de créditos solicitados"):
        comentario_estudiante = ""
    comentario_profesor = m_cp.group(1).strip() if m_cp else ""
    if comentario_profesor.startswith("* Cursos con Declaración Jurada"):
        comentario_profesor = ""

    patron = re.compile(
        r"(\*?) ?([A-Z]{2}\d{4}|[A-Z]{2}-[A-Z]|[A-Z]{2}-I{1,3})\s*([\.:\dA-Z\(\) ÁÉÍÓÚÑÜ]+?)\s+(\d{1,2}).*"
        + _FIN + r"(.*)" + _FIN
    )
    solicitudes = [
        Solicitud(sigla=mm.group(2), nombre=mm.group(3).strip(), creditos=float(mm.group(4)),
                  autorizacion=mm.group(5).strip(), declaracion_jurada=mm.group(1) == "*")
        for mm in patron.finditer(texto)
    ]
    solicitudes.sort(key=lambda s: s.sigla)
    return TextoProcesado(
        "prematricula", m_carne.group(1), m_nombre.group(1).strip() if m_nombre else "",
        solicitudes=solicitudes, comentario_estudiante=comentario_estudiante,
        comentario_profesor=comentario_profesor,
    )

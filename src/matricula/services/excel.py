"""Importación y exportación de reportes en Excel (.xlsx) con openpyxl.

Exporta:
  * Malla de un estudiante (malla coloreada + historial + cursos disponibles + otros cursos).
  * Reporte consolidado (hoja resumen + una malla por estudiante).
  * Plan de estudios (hojas "Info" y "Plan").
  * Datos de estudiantes (hojas "Estudiantes" e "Historial").

Importa:
  * Plan de estudios con el mismo formato que se exporta.
  * Estudiantes e historial con el mismo formato que se exporta.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from ..models.entities import CursoPlan, Estudiante, PlanEstudio, RegistroHistorial, Solicitud
from ..models.evaluador import EstadoCurso, Malla, Situacion
from ..utils import es_carne_valido, normalizar_carne
from .expediente_parser import crear_registro
from .plan_parser import romano_a_entero

# --- Estilos -----------------------------------------------------------------
COLORES = {
    Situacion.APROBADO: "8BC34A",
    Situacion.MATRICULADO: "FFEB3B",
    Situacion.REPROBADO: "EF5350",
    Situacion.RETIRADO: "FF8A65",
    Situacion.OTRO: "BDBDBD",
    Situacion.PENDIENTE: "FFFFFF",
}
COLOR_DISPONIBLE = "90CAF9"
_LADO = Side(style="thin", color="000000")
BORDE = Border(left=_LADO, right=_LADO, top=_LADO, bottom=_LADO)
CENTRO = Alignment(horizontal="center", vertical="center", wrap_text=True)
NEGRITA = Font(bold=True)
ENCABEZADO_FILL = PatternFill("solid", fgColor="1F4E78")
ENCABEZADO_FONT = Font(bold=True, color="FFFFFF")


def _relleno(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def _color_curso(ec: EstadoCurso) -> str:
    if ec.situacion is Situacion.PENDIENTE and ec.disponible:
        return COLOR_DISPONIBLE
    return COLORES[ec.situacion]


def _celda(ws: Worksheet, fila: int, col: int, valor=None, *, relleno: str | None = None,
           negrita: bool = False, hasta_fila: int | None = None, hasta_col: int | None = None) -> None:
    """Escribe un valor con borde y centrado; si se da un rango, combina celdas."""
    hasta_fila = hasta_fila or fila
    hasta_col = hasta_col or col
    for f in range(fila, hasta_fila + 1):
        for c in range(col, hasta_col + 1):
            celda = ws.cell(row=f, column=c)
            celda.border = BORDE
            celda.alignment = CENTRO
            if relleno:
                celda.fill = _relleno(relleno)
    if (hasta_fila, hasta_col) != (fila, col):
        ws.merge_cells(start_row=fila, start_column=col, end_row=hasta_fila, end_column=hasta_col)
    celda = ws.cell(row=fila, column=col, value=_numero_si_se_puede(valor))
    if negrita:
        celda.font = NEGRITA


def _numero_si_se_puede(valor):
    if isinstance(valor, str):
        try:
            numero = float(valor)
            return int(numero) if numero.is_integer() else numero
        except ValueError:
            return valor
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    return valor


def _tabla(ws: Worksheet, encabezados: list[str], filas: list[list], fila_inicio: int = 1) -> None:
    for c, titulo in enumerate(encabezados, start=1):
        celda = ws.cell(row=fila_inicio, column=c, value=titulo)
        celda.font = ENCABEZADO_FONT
        celda.fill = ENCABEZADO_FILL
        celda.border = BORDE
        celda.alignment = CENTRO
    for f, fila in enumerate(filas, start=fila_inicio + 1):
        for c, valor in enumerate(fila, start=1):
            celda = ws.cell(row=f, column=c, value=valor)
            celda.border = BORDE
    for c, titulo in enumerate(encabezados, start=1):
        ancho = max([len(str(titulo))] + [len(str(fila[c - 1])) for fila in filas if c - 1 < len(fila)])
        ws.column_dimensions[get_column_letter(c)].width = min(max(ancho + 2, 8), 70)
    ws.freeze_panes = ws.cell(row=fila_inicio + 1, column=1)
    if filas:
        ws.auto_filter.ref = f"A{fila_inicio}:{get_column_letter(len(encabezados))}{fila_inicio + len(filas)}"


# --- Exportación: malla ---------------------------------------------------------
_ANCHO_BLOQUE = 9  # columnas por curso (8 + 1 de separación)


def _escribir_curso(ws: Worksheet, ec: EstadoCurso, fila: int, col: int, profundidad: int) -> None:
    color = _color_curso(ec)
    _celda(ws, fila, col, ec.curso.sigla, negrita=True)
    _celda(ws, fila + 1, col, ec.curso.creditos)
    _celda(ws, fila + 2, col, ec.nota, hasta_fila=fila + 3)
    _celda(ws, fila, col + 1, ec.curso.nombre, relleno=color, negrita=True, hasta_fila=fila + 2, hasta_col=col + 5)
    _celda(ws, fila + 3, col + 1, ec.estado_texto or ec.situacion.value, hasta_col=col + 5)

    reqs = [(s, sit) for s, sit in ec.requisitos.items()] + [(s, sit) for s, sit in ec.correquisitos.items()]
    for i in range(8):
        f, c = fila + i % 4, col + 6 + i // 4
        if i < len(reqs):
            sigla, sit = reqs[i]
            marca = "*" if sigla in ec.correquisitos and sigla not in ec.requisitos else ""
            _celda(ws, f, c, sigla + marca, relleno=COLORES[sit] if sit is not Situacion.PENDIENTE else None)
        else:
            _celda(ws, f, c, None)

    for i in range(profundidad):
        f = fila + 4 + i
        if i < len(ec.intentos):
            h = ec.intentos[i]
            _celda(ws, f, col, h.sigla)
            _celda(ws, f, col + 1, h.nombre, hasta_col=col + 5)
            _celda(ws, f, col + 6, h.periodo_texto)
            _celda(ws, f, col + 7, h.nota)
        else:
            _celda(ws, f, col, None, hasta_col=col + 7)


def escribir_malla(ws: Worksheet, estudiante: Estudiante, malla: Malla) -> None:
    ws.sheet_view.showGridLines = False
    total_columnas = _ANCHO_BLOQUE * max((len(v) for v in malla.por_ciclo().values()), default=1)
    for c in range(1, total_columnas + 1):
        ws.column_dimensions[get_column_letter(c)].width = 4 if c % _ANCHO_BLOQUE == 0 else 9

    datos = [
        ("CARNÉ:", estudiante.carne),
        ("NOMBRE:", estudiante.nombre),
        ("PLAN:", f"{malla.plan.codigo} - {malla.plan.nombre}"),
        ("AVANCE:", f"{malla.creditos_aprobados:g} de {malla.creditos_plan:g} créditos ({malla.avance:.0%})"),
    ]
    for i, (etiqueta, valor) in enumerate(datos, start=1):
        _celda(ws, i, 1, etiqueta, negrita=True, hasta_col=2)
        _celda(ws, i, 3, valor, hasta_col=17)

    leyenda = [("Aprobado", COLORES[Situacion.APROBADO]), ("Matriculado", COLORES[Situacion.MATRICULADO]),
               ("Reprobado", COLORES[Situacion.REPROBADO]), ("Retirado", COLORES[Situacion.RETIRADO]),
               ("Disponible", COLOR_DISPONIBLE), ("Pendiente", COLORES[Situacion.PENDIENTE])]
    for i, (texto, color) in enumerate(leyenda):
        _celda(ws, 1 + i % 4, 19 + (i // 4) * 3, texto, relleno=color, hasta_col=20 + (i // 4) * 3)

    fila = 6
    for ciclo, cursos in malla.por_ciclo().items():
        _celda(ws, fila, 1, f"CICLO {ciclo}", relleno="D9E1F2", negrita=True, hasta_col=8)
        fila += 1
        profundidad = max((len(ec.intentos) for ec in cursos), default=0)
        for i, ec in enumerate(cursos):
            _escribir_curso(ws, ec, fila, 1 + i * _ANCHO_BLOQUE, profundidad)
        fila += 4 + profundidad + 1


def _filas_historial(historial: list[RegistroHistorial]) -> list[list]:
    return [[h.sigla, h.nombre, _numero_si_se_puede(h.creditos), h.grupo, h.periodo_texto.split("-")[0],
             h.anno, h.estado, _numero_si_se_puede(h.nota)] for h in historial]


_ENC_HISTORIAL = ["SIGLA", "CURSO", "CREDITOS", "GRUPO", "SEM", "AÑO", "ESTADO", "NOTA"]


def exportar_malla(ruta: str | Path, estudiante: Estudiante, malla: Malla,
                   historial: list[RegistroHistorial], solicitudes: list[Solicitud] | None = None) -> Path:
    libro = Workbook()
    ws = libro.active
    ws.title = "Malla"
    escribir_malla(ws, estudiante, malla)

    _tabla(libro.create_sheet("Historial"), _ENC_HISTORIAL, _filas_historial(historial))
    _tabla(libro.create_sheet("Disponibles"), ["CICLO", "SIGLA", "CURSO", "CREDITOS", "CORREQUISITOS"],
           [[ec.curso.ciclo, ec.curso.sigla, ec.curso.nombre, _numero_si_se_puede(ec.curso.creditos),
             " ".join(ec.curso.correquisitos)] for ec in malla.disponibles])
    _tabla(libro.create_sheet("Otros cursos"), _ENC_HISTORIAL, _filas_historial(malla.otros_cursos))
    if solicitudes:
        _tabla(libro.create_sheet("Prematrícula"), ["SIGLA", "CURSO", "CREDITOS", "AUTORIZACION", "DECLARACION"],
               [[s.sigla, s.nombre, _numero_si_se_puede(s.creditos), s.autorizacion,
                 "SI" if s.declaracion_jurada else "NO"] for s in solicitudes])
    return _guardar(libro, ruta)


@dataclass
class FilaResumen:
    estudiante: Estudiante
    malla: Malla | None


_ENC_RESUMEN = ["CARNE", "NOMBRE", "PLAN", "CRED. APROBADOS", "CRED. MATRICULADOS", "CRED. PLAN",
                "AVANCE %", "CICLO ACTUAL", "CURSOS DISPONIBLES", "OTROS CURSOS"]


def _fila_resumen(e: Estudiante, m: Malla | None) -> list:
    if m is None:
        return [e.carne, e.nombre, "(sin plan)", "", "", "", "", "", "", ""]
    return [e.carne, e.nombre, m.plan.codigo, _numero_si_se_puede(m.creditos_aprobados),
            _numero_si_se_puede(m.creditos_matriculados), _numero_si_se_puede(m.creditos_plan),
            round(m.avance * 100, 1), m.ciclo_actual or "", " ".join(ec.curso.sigla for ec in m.disponibles),
            len(m.otros_cursos)]


def exportar_consolidado(ruta: str | Path, filas: list[FilaResumen], incluir_mallas: bool = True) -> Path:
    libro = Workbook()
    ws = libro.active
    ws.title = "Resumen"
    _tabla(ws, _ENC_RESUMEN, [_fila_resumen(f.estudiante, f.malla) for f in filas])
    if incluir_mallas:
        for f in filas:
            if f.malla is not None:
                escribir_malla(libro.create_sheet(_nombre_hoja(f.estudiante.carne, libro)), f.estudiante, f.malla)
    return _guardar(libro, ruta)


def _nombre_hoja(base: str, libro: Workbook) -> str:
    nombre = "".join(ch for ch in base if ch not in '[]:*?/\\')[:31] or "Hoja"
    candidato, n = nombre, 2
    while candidato in libro.sheetnames:
        candidato = f"{nombre[:28]}_{n}"
        n += 1
    return candidato


# --- Exportación: plan y datos ---------------------------------------------------
_ENC_PLAN = ["CICLO", "SIGLA", "CURSO", "CREDITOS", "REQUISITOS", "CORREQUISITOS"]
_ENC_ESTUDIANTES = ["CARNE", "NOMBRE", "CORREO", "PLAN"]
_ENC_HISTORIAL_DATOS = ["CARNE"] + _ENC_HISTORIAL


def exportar_plan(ruta: str | Path, plan: PlanEstudio) -> Path:
    libro = Workbook()
    info = libro.active
    info.title = "Info"
    _tabla(info, ["CAMPO", "VALOR"], [
        ["CODIGO", plan.codigo], ["NOMBRE", plan.nombre], ["CARRERA", plan.carrera],
        ["ENFASIS", plan.enfasis], ["TOTAL_CREDITOS", _numero_si_se_puede(plan.total_creditos)],
    ])
    _tabla(libro.create_sheet("Plan"), _ENC_PLAN, [
        [c.ciclo, c.sigla, c.nombre, _numero_si_se_puede(c.creditos), " ".join(c.requisitos), " ".join(c.correquisitos)]
        for c in sorted(plan.cursos, key=lambda c: (c.ciclo, c.orden, c.sigla))
    ])
    return _guardar(libro, ruta)


def exportar_datos_estudiantes(ruta: str | Path, datos: list[tuple[Estudiante, str, list[RegistroHistorial]]]) -> Path:
    """datos = [(estudiante, código del plan, historial), ...]"""
    libro = Workbook()
    ws = libro.active
    ws.title = "Estudiantes"
    _tabla(ws, _ENC_ESTUDIANTES, [[e.carne, e.nombre, e.correo, codigo] for e, codigo, _ in datos])
    _tabla(libro.create_sheet("Historial"), _ENC_HISTORIAL_DATOS,
           [[e.carne] + fila for e, _, historial in datos for fila in _filas_historial(historial)])
    return _guardar(libro, ruta)


def exportar_plantilla_datos(ruta: str | Path) -> Path:
    return exportar_datos_estudiantes(ruta, [])


def _guardar(libro: Workbook, ruta: str | Path) -> Path:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    libro.save(ruta)
    return ruta


# --- Importación -------------------------------------------------------------------
def _clave(texto) -> str:
    """Normaliza un encabezado: sin tildes, mayúsculas, sin espacios ni puntos."""
    texto = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return "".join(ch for ch in texto.upper() if ch.isalnum())


_ALIAS = {
    "CARNET": "CARNE", "ANNO": "ANO", "ANIO": "ANO", "YEAR": "ANO", "SEMESTRE": "SEM", "PERIODO": "SEM",
    "NOMBRECURSO": "CURSO", "CREDITO": "CREDITOS", "REQUISITO": "REQUISITOS", "CORREQUISITO": "CORREQUISITOS",
}


def _leer_hoja(ws: Worksheet) -> list[dict[str, object]]:
    filas = ws.iter_rows(values_only=True)
    encabezado = None
    for fila in filas:
        if any(v not in (None, "") for v in fila):
            encabezado = [_ALIAS.get(_clave(v), _clave(v)) for v in fila]
            break
    if encabezado is None:
        return []
    salida = []
    for fila in filas:
        if all(v in (None, "") for v in fila):
            continue
        salida.append({k: v for k, v in zip(encabezado, fila) if k})
    return salida


def _hoja(libro, *nombres: str) -> Worksheet | None:
    claves = {_clave(n): n for n in libro.sheetnames}
    for nombre in nombres:
        if _clave(nombre) in claves:
            return libro[claves[_clave(nombre)]]
    return None


def _texto(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip()


def importar_plan(ruta: str | Path) -> PlanEstudio:
    libro = load_workbook(ruta, read_only=True, data_only=True)
    try:
        hoja_plan = _hoja(libro, "Plan") or libro.worksheets[-1]
        filas = _leer_hoja(hoja_plan)
        if not filas or not {"CICLO", "SIGLA"} <= set(filas[0]):
            raise ValueError("La hoja 'Plan' debe tener las columnas: " + ", ".join(_ENC_PLAN))

        cursos: list[CursoPlan] = []
        for f in filas:
            sigla = _texto(f.get("SIGLA")).upper()
            if not sigla:
                continue
            try:
                ciclo = int(float(_texto(f.get("CICLO"))))
            except ValueError:
                ciclo = romano_a_entero(_texto(f.get("CICLO")).split()[0])
            cursos.append(CursoPlan(
                sigla=sigla, nombre=_texto(f.get("CURSO")), creditos=float(_texto(f.get("CREDITOS")) or 0),
                ciclo=ciclo, orden=len([c for c in cursos if c.ciclo == ciclo]),
                requisitos=_texto(f.get("REQUISITOS")).upper().replace(",", " ").split(),
                correquisitos=_texto(f.get("CORREQUISITOS")).upper().replace(",", " ").split(),
            ))

        info: dict[str, str] = {}
        hoja_info = _hoja(libro, "Info")
        if hoja_info is not None:
            for f in _leer_hoja(hoja_info):
                info[_clave(f.get("CAMPO"))] = _texto(f.get("VALOR"))
    finally:
        libro.close()

    total = float(info.get("TOTALCREDITOS") or 0) or sum(c.creditos for c in cursos)
    return PlanEstudio(codigo=info.get("CODIGO", ""), nombre=info.get("NOMBRE", ""), carrera=info.get("CARRERA", ""),
                       enfasis=info.get("ENFASIS", ""), total_creditos=total, cursos=cursos)


@dataclass
class DatosImportados:
    estudiantes: dict[str, Estudiante] = field(default_factory=dict)  # por carné
    planes: dict[str, str] = field(default_factory=dict)  # carné -> código de plan
    historial: dict[str, list[RegistroHistorial]] = field(default_factory=dict)  # carné -> registros
    advertencias: list[str] = field(default_factory=list)


def importar_datos_estudiantes(ruta: str | Path) -> DatosImportados:
    datos = DatosImportados()
    libro = load_workbook(ruta, read_only=True, data_only=True)
    try:
        hoja_est = _hoja(libro, "Estudiantes")
        if hoja_est is not None:
            for f in _leer_hoja(hoja_est):
                carne = normalizar_carne(_texto(f.get("CARNE")))
                if not carne:
                    continue
                if not es_carne_valido(carne):
                    datos.advertencias.append(f"Carné con formato no reconocido: {carne}")
                datos.estudiantes[carne] = Estudiante(carne=carne, nombre=_texto(f.get("NOMBRE")),
                                                      correo=_texto(f.get("CORREO")))
                if _texto(f.get("PLAN")):
                    datos.planes[carne] = _texto(f.get("PLAN"))

        hoja_hist = _hoja(libro, "Historial") or (libro.worksheets[0] if hoja_est is None else None)
        if hoja_hist is not None:
            for n, f in enumerate(_leer_hoja(hoja_hist), start=2):
                carne = normalizar_carne(_texto(f.get("CARNE")))
                sigla = _texto(f.get("SIGLA"))
                if not carne or not sigla:
                    datos.advertencias.append(f"Historial, fila {n}: falta carné o sigla; se ignoró.")
                    continue
                if carne not in datos.estudiantes:
                    datos.estudiantes[carne] = Estudiante(carne=carne, nombre=_texto(f.get("NOMBRE")))
                datos.historial.setdefault(carne, []).append(crear_registro(
                    sigla, _texto(f.get("CURSO")), _texto(f.get("CREDITOS")), _texto(f.get("GRUPO")),
                    _texto(f.get("SEM")), _texto(f.get("ANO")), _texto(f.get("ESTADO")), _texto(f.get("NOTA")),
                ))
    finally:
        libro.close()

    if not datos.estudiantes:
        raise ValueError("El archivo no tiene hojas 'Estudiantes' ni 'Historial' con datos.")
    return datos

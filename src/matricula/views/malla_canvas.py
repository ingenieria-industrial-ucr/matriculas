"""Dibujo de la malla curricular coloreada en un Canvas."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from ..models.evaluador import EstadoCurso, Malla, Situacion
from .comunes import COLOR_DISPONIBLE, COLORES, numero

_ROMANOS = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV"]

ANCHO = 150
ALTO = 64
SEP_X = 12
SEP_Y = 8
MARGEN = 10
ALTO_TITULO = 26


class MallaCanvas(ttk.Frame):
    """Una columna por ciclo, una caja por curso. Clic en una caja → ``al_seleccionar``."""

    def __init__(self, padre: tk.Misc, al_seleccionar: Callable[[EstadoCurso], None] | None = None) -> None:
        super().__init__(padre)
        self.canvas = tk.Canvas(self, background="#F5F5F5", highlightthickness=0)
        vy = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        vx = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vy.set, xscrollcommand=vx.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vy.grid(row=0, column=1, sticky="ns")
        vx.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self._al_seleccionar = al_seleccionar
        self._cajas: dict[str, EstadoCurso] = {}
        self._seleccion: str | None = None
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))
        self.canvas.bind("<Shift-MouseWheel>", lambda e: self.canvas.xview_scroll(int(-e.delta / 120), "units"))

    def mostrar(self, malla: Malla | None, mensaje: str = "") -> None:
        self.canvas.delete("all")
        self._cajas.clear()
        self._seleccion = None
        if malla is None:
            self.canvas.create_text(MARGEN * 2, MARGEN * 2, anchor="nw", fill="#555",
                                    font=("Segoe UI", 11), text=mensaje or "Sin plan de estudios asignado.")
            self.canvas.configure(scrollregion=(0, 0, 400, 100))
            return

        alto_max = 0
        for col, (ciclo, cursos) in enumerate(malla.por_ciclo().items()):
            x = MARGEN + col * (ANCHO + SEP_X)
            completo = all(ec.situacion is Situacion.APROBADO for ec in cursos)
            self.canvas.create_rectangle(x, MARGEN, x + ANCHO, MARGEN + ALTO_TITULO,
                                         fill="#1F4E78" if not completo else "#33691E", outline="")
            creditos = sum(ec.curso.creditos for ec in cursos)
            titulo = f"Ciclo {_ROMANOS[ciclo] if ciclo < len(_ROMANOS) else ciclo}  ({numero(creditos)} cr)"
            self.canvas.create_text(x + ANCHO / 2, MARGEN + ALTO_TITULO / 2, text=titulo,
                                    fill="white", font=("Segoe UI", 9, "bold"))
            for fila, ec in enumerate(cursos):
                y = MARGEN + ALTO_TITULO + SEP_Y + fila * (ALTO + SEP_Y)
                self._dibujar_caja(ec, x, y)
                alto_max = max(alto_max, y + ALTO)

        ancho_total = MARGEN * 2 + len(malla.por_ciclo()) * (ANCHO + SEP_X)
        self.canvas.configure(scrollregion=(0, 0, ancho_total, alto_max + MARGEN))
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)

    def _dibujar_caja(self, ec: EstadoCurso, x: int, y: int) -> None:
        etiqueta = f"curso_{ec.curso.id}"
        color = COLOR_DISPONIBLE if ec.disponible else COLORES[ec.situacion]
        self.canvas.create_rectangle(x, y, x + ANCHO, y + ALTO, fill=color, outline="#424242",
                                     width=1, tags=(etiqueta, "caja"))
        self.canvas.create_text(x + 5, y + 4, anchor="nw", text=ec.curso.sigla,
                                font=("Segoe UI", 9, "bold"), tags=(etiqueta,))
        derecha = f"{numero(ec.curso.creditos)} cr"
        if ec.nota:
            derecha = f"{ec.nota}  ·  {derecha}"
        self.canvas.create_text(x + ANCHO - 5, y + 4, anchor="ne", text=derecha,
                                font=("Segoe UI", 8), tags=(etiqueta,))
        self.canvas.create_text(x + 5, y + 20, anchor="nw", width=ANCHO - 10, text=ec.curso.nombre,
                                font=("Segoe UI", 7), tags=(etiqueta,))
        if len(ec.intentos) > 1:
            self.canvas.create_text(x + ANCHO - 5, y + ALTO - 3, anchor="se", text=f"{len(ec.intentos)} intentos",
                                    font=("Segoe UI", 7, "italic"), fill="#B71C1C", tags=(etiqueta,))
        self._cajas[etiqueta] = ec
        self.canvas.tag_bind(etiqueta, "<Button-1>", lambda _e, et=etiqueta: self._click(et))
        self.canvas.tag_bind(etiqueta, "<Enter>", lambda _e: self.canvas.configure(cursor="hand2"))
        self.canvas.tag_bind(etiqueta, "<Leave>", lambda _e: self.canvas.configure(cursor=""))

    def _click(self, etiqueta: str) -> None:
        if self._seleccion:
            self.canvas.itemconfigure(f"{self._seleccion}&&caja", width=1, outline="#424242")
        self._seleccion = etiqueta
        self.canvas.itemconfigure(f"{etiqueta}&&caja", width=3, outline="#0D47A1")
        if self._al_seleccionar:
            self._al_seleccionar(self._cajas[etiqueta])


def leyenda(padre: tk.Misc) -> ttk.Frame:
    marco = ttk.Frame(padre)
    elementos = [("Aprobado", COLORES[Situacion.APROBADO]), ("Matriculado", COLORES[Situacion.MATRICULADO]),
                 ("Reprobado", COLORES[Situacion.REPROBADO]), ("Retirado", COLORES[Situacion.RETIRADO]),
                 ("Disponible", COLOR_DISPONIBLE), ("Pendiente", COLORES[Situacion.PENDIENTE])]
    for texto, color in elementos:
        tk.Label(marco, text=f" {texto} ", background=color, relief="solid", borderwidth=1,
                 font=("Segoe UI", 8)).pack(side="left", padx=2)
    return marco

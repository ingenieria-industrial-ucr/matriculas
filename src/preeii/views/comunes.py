"""Utilidades compartidas por las vistas Tkinter."""
from __future__ import annotations

import functools
import tkinter as tk
import traceback
from tkinter import messagebox, ttk
from typing import Callable

from ..models.evaluador import Situacion

COLORES = {
    Situacion.APROBADO: "#8BC34A",
    Situacion.MATRICULADO: "#FFEB3B",
    Situacion.REPROBADO: "#EF5350",
    Situacion.RETIRADO: "#FF8A65",
    Situacion.OTRO: "#BDBDBD",
    Situacion.PENDIENTE: "#FFFFFF",
}
COLOR_DISPONIBLE = "#90CAF9"


def mostrar_errores(metodo: Callable) -> Callable:
    """Decorador para métodos de vistas: muestra las excepciones en un cuadro de diálogo."""

    @functools.wraps(metodo)
    def envoltura(self, *args, **kwargs):
        try:
            return metodo(self, *args, **kwargs)
        except Exception as error:  # noqa: BLE001 - la interfaz no debe caerse
            traceback.print_exc()
            messagebox.showerror("Error", str(error) or error.__class__.__name__, parent=_ventana(self))
            return None

    return envoltura


def _ventana(widget) -> tk.Misc | None:
    try:
        return widget.winfo_toplevel()
    except Exception:  # noqa: BLE001
        return None


def crear_tabla(padre: tk.Misc, columnas: list[tuple[str, str, int]], altura: int = 10,
                mostrar_arbol: bool = False) -> tuple[ttk.Frame, ttk.Treeview]:
    """Treeview con barras de desplazamiento. columnas = [(id, título, ancho), ...]"""
    marco = ttk.Frame(padre)
    tabla = ttk.Treeview(marco, columns=[c[0] for c in columnas], height=altura,
                         show="tree headings" if mostrar_arbol else "headings")
    for ident, titulo, ancho in columnas:
        tabla.heading(ident, text=titulo, command=functools.partial(_ordenar, tabla, ident, False))
        tabla.column(ident, width=ancho, stretch=ancho >= 150, anchor="w" if ancho >= 150 else "center")
    if mostrar_arbol:
        tabla.column("#0", width=110, stretch=False)
    vy = ttk.Scrollbar(marco, orient="vertical", command=tabla.yview)
    vx = ttk.Scrollbar(marco, orient="horizontal", command=tabla.xview)
    tabla.configure(yscrollcommand=vy.set, xscrollcommand=vx.set)
    tabla.grid(row=0, column=0, sticky="nsew")
    vy.grid(row=0, column=1, sticky="ns")
    vx.grid(row=1, column=0, sticky="ew")
    marco.rowconfigure(0, weight=1)
    marco.columnconfigure(0, weight=1)
    for situacion, color in COLORES.items():
        tabla.tag_configure(situacion.value, background=color)
    tabla.tag_configure("DISPONIBLE", background=COLOR_DISPONIBLE)
    return marco, tabla


def _ordenar(tabla: ttk.Treeview, columna: str, descendente: bool) -> None:
    def clave(item):
        valor = tabla.set(item, columna)
        try:
            return 0, float(valor.rstrip("%"))
        except ValueError:
            return 1, valor.lower()

    for padre in {tabla.parent(i) for i in tabla.get_children("")} | {""}:
        hijos = sorted(tabla.get_children(padre), key=clave, reverse=descendente)
        for indice, item in enumerate(hijos):
            tabla.move(item, padre, indice)
    tabla.heading(columna, command=functools.partial(_ordenar, tabla, columna, not descendente))


def limpiar(tabla: ttk.Treeview) -> None:
    tabla.delete(*tabla.get_children())


def numero(valor: float | int | str) -> str:
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor)


class Dialogo(tk.Toplevel):
    """Diálogo modal base: subclases implementan ``cuerpo`` y ``aceptar``."""

    def __init__(self, padre: tk.Misc, titulo: str) -> None:
        super().__init__(padre)
        self.withdraw()
        self.title(titulo)
        self.transient(padre.winfo_toplevel())
        self.resizable(True, True)
        self.resultado = None
        marco = ttk.Frame(self, padding=12)
        marco.pack(fill="both", expand=True)
        self.cuerpo(marco)
        botones = ttk.Frame(self, padding=(12, 0, 12, 12))
        botones.pack(fill="x")
        ttk.Button(botones, text="Cancelar", command=self.destroy).pack(side="right")
        ttk.Button(botones, text="Aceptar", command=self._aceptar).pack(side="right", padx=6)
        self.bind("<Escape>", lambda _e: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.deiconify()
        self.update_idletasks()
        x = padre.winfo_rootx() + max((padre.winfo_width() - self.winfo_width()) // 2, 0)
        y = padre.winfo_rooty() + max((padre.winfo_height() - self.winfo_height()) // 3, 0)
        self.geometry(f"+{x}+{y}")
        self.grab_set()
        self.focus_set()

    def cuerpo(self, marco: ttk.Frame) -> None:  # pragma: no cover - para subclases
        raise NotImplementedError

    def aceptar(self) -> object:  # pragma: no cover - para subclases
        raise NotImplementedError

    def _aceptar(self) -> None:
        try:
            self.resultado = self.aceptar()
        except ValueError as error:
            messagebox.showwarning("Datos incompletos", str(error), parent=self)
            return
        self.destroy()

    def mostrar(self):
        self.wait_window()
        return self.resultado

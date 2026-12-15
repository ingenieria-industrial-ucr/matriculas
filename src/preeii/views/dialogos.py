"""Diálogos de la aplicación."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from ..controllers import PlanController
from .comunes import Dialogo, crear_tabla, limpiar, mostrar_errores


class DialogoDatosPlan(Dialogo):
    """Pide código y nombre del plan (los planes de eMatrícula no traen un código propio)."""

    def __init__(self, padre, codigo: str = "", nombre: str = "", resumen: str = "") -> None:
        self._codigo_inicial, self._nombre_inicial, self._resumen = codigo, nombre, resumen
        super().__init__(padre, "Datos del plan de estudios")

    def cuerpo(self, marco):
        if self._resumen:
            ttk.Label(marco, text=self._resumen, justify="left", wraplength=420).grid(
                row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ttk.Label(marco, text="Código (único):").grid(row=1, column=0, sticky="w")
        self.codigo = tk.StringVar(value=self._codigo_inicial)
        entrada = ttk.Entry(marco, textvariable=self.codigo, width=30)
        entrada.grid(row=1, column=1, sticky="ew", pady=3)
        ttk.Label(marco, text="Nombre descriptivo:").grid(row=2, column=0, sticky="w")
        self.nombre = tk.StringVar(value=self._nombre_inicial)
        ttk.Entry(marco, textvariable=self.nombre, width=50).grid(row=2, column=1, sticky="ew", pady=3)
        ttk.Label(marco, text="Ejemplos: código «2015» o «VD-R-9226-2015», nombre «Plan viejo (2015)».",
                  foreground="#666").grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        marco.columnconfigure(1, weight=1)
        entrada.focus_set()
        self.bind("<Return>", lambda _e: self._aceptar())

    def aceptar(self):
        if not self.codigo.get().strip():
            raise ValueError("Debe indicar un código para el plan.")
        return self.codigo.get().strip(), self.nombre.get().strip()


class DialogoCredenciales(Dialogo):
    """Usuario y contraseña de eMatrícula. No se guardan en ningún lado."""

    def __init__(self, padre) -> None:
        super().__init__(padre, "Descargar expedientes de eMatrícula")

    def cuerpo(self, marco):
        ttk.Label(marco, text="Credenciales institucionales de la UCR.\n"
                              "Se usan sólo para esta descarga y no se almacenan.",
                  justify="left").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        ttk.Label(marco, text="Usuario (sin @ucr.ac.cr):").grid(row=1, column=0, sticky="w")
        self.usuario = tk.StringVar()
        entrada = ttk.Entry(marco, textvariable=self.usuario, width=32)
        entrada.grid(row=1, column=1, pady=3)
        ttk.Label(marco, text="Contraseña:").grid(row=2, column=0, sticky="w")
        self.clave = tk.StringVar()
        ttk.Entry(marco, textvariable=self.clave, show="•", width=32).grid(row=2, column=1, pady=3)
        entrada.focus_set()
        self.bind("<Return>", lambda _e: self._aceptar())

    def aceptar(self):
        usuario = self.usuario.get().strip().removesuffix("@ucr.ac.cr")
        if not usuario or not self.clave.get():
            raise ValueError("Debe digitar usuario y contraseña.")
        return usuario, self.clave.get()


class DialogoTexto(Dialogo):
    """Área para pegar el texto de un expediente o prematrícula copiado del navegador."""

    def __init__(self, padre, texto_inicial: str = "") -> None:
        self._inicial = texto_inicial
        super().__init__(padre, "Pegar expediente o prematrícula")

    def cuerpo(self, marco):
        ttk.Label(marco, text="Pegue aquí el texto copiado de eMatrícula (Ctrl+V):").pack(anchor="w")
        self.texto = tk.Text(marco, width=90, height=24, wrap="none")
        self.texto.pack(fill="both", expand=True, pady=4)
        self.texto.insert("1.0", self._inicial)
        self.texto.focus_set()

    def aceptar(self):
        contenido = self.texto.get("1.0", "end").strip()
        if not contenido:
            raise ValueError("No hay texto para procesar.")
        return contenido


class DialogoProgreso(tk.Toplevel):
    """Ejecuta una tarea en segundo plano y muestra su avance; bloquea la ventana principal."""

    def __init__(self, padre, titulo: str, tarea: Callable[[Callable[[int, int, str], None]], object],
                 al_terminar: Callable[[object], None], al_fallar: Callable[[Exception], None]) -> None:
        super().__init__(padre)
        self.title(titulo)
        self.transient(padre.winfo_toplevel())
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", lambda: None)  # no se puede cerrar a mitad de la tarea
        marco = ttk.Frame(self, padding=16)
        marco.pack(fill="both", expand=True)
        self.mensaje = tk.StringVar(value="Conectando...")
        ttk.Label(marco, textvariable=self.mensaje, width=60).pack(anchor="w")
        self.barra = ttk.Progressbar(marco, mode="indeterminate", length=420)
        self.barra.pack(pady=(10, 0))
        self.barra.start(12)
        self._cola: queue.Queue = queue.Queue()
        self._al_terminar, self._al_fallar = al_terminar, al_fallar
        self.grab_set()

        def avisar(actual: int, total: int, texto: str) -> None:
            self._cola.put(("progreso", (actual, total, texto)))

        def ejecutar() -> None:
            try:
                self._cola.put(("ok", tarea(avisar)))
            except Exception as error:  # noqa: BLE001
                self._cola.put(("error", error))

        threading.Thread(target=ejecutar, daemon=True).start()
        self.after(100, self._revisar)

    def _revisar(self) -> None:
        try:
            while True:
                tipo, dato = self._cola.get_nowait()
                if tipo == "progreso":
                    actual, total, texto = dato
                    if str(self.barra.cget("mode")) != "determinate":
                        self.barra.stop()
                        self.barra.configure(mode="determinate", maximum=total)
                    self.barra.configure(value=actual)
                    self.mensaje.set(f"({actual}/{total}) {texto}")
                else:
                    self.grab_release()
                    self.destroy()
                    (self._al_terminar if tipo == "ok" else self._al_fallar)(dato)
                    return
        except queue.Empty:
            pass
        self.after(100, self._revisar)


class VentanaEquivalencias(tk.Toplevel):
    """Administra las reglas que relacionan siglas reales con siglas genéricas del plan."""

    def __init__(self, padre, controlador: PlanController, al_cambiar: Callable[[], None]) -> None:
        super().__init__(padre)
        self.title("Equivalencias de siglas")
        self.transient(padre.winfo_toplevel())
        self.geometry("820x480")
        self.controlador = controlador
        self.al_cambiar = al_cambiar

        marco = ttk.Frame(self, padding=10)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, wraplength=780, justify="left", text=(
            "Cada regla es una expresión regular sobre la sigla real del curso (p. ej. ^EF para cualquier "
            "actividad deportiva). Sólo se aplica cuando la sigla real no está en el plan del estudiante y "
            "la sigla destino sí existe en ese plan. Se evalúan por prioridad (menor primero)."
        )).pack(anchor="w", pady=(0, 8))

        contenedor, self.tabla = crear_tabla(marco, [
            ("prioridad", "Prioridad", 70), ("patron", "Patrón (regex)", 200),
            ("sigla", "Sigla del plan", 110), ("descripcion", "Descripción", 300),
        ], altura=12)
        contenedor.pack(fill="both", expand=True)
        self.tabla.bind("<<TreeviewSelect>>", self._cargar_seleccion)

        formulario = ttk.LabelFrame(marco, text="Regla", padding=8)
        formulario.pack(fill="x", pady=8)
        self.v_prioridad, self.v_patron = tk.StringVar(value="100"), tk.StringVar()
        self.v_sigla, self.v_desc = tk.StringVar(), tk.StringVar()
        for col, (texto, var, ancho) in enumerate([("Prioridad", self.v_prioridad, 8), ("Patrón", self.v_patron, 22),
                                                   ("Sigla del plan", self.v_sigla, 12),
                                                   ("Descripción", self.v_desc, 34)]):
            ttk.Label(formulario, text=texto).grid(row=0, column=col, sticky="w", padx=3)
            ttk.Entry(formulario, textvariable=var, width=ancho).grid(row=1, column=col, padx=3, sticky="ew")
        botones = ttk.Frame(marco)
        botones.pack(fill="x")
        ttk.Button(botones, text="Nueva", command=self._nueva).pack(side="left")
        ttk.Button(botones, text="Guardar", command=self._guardar).pack(side="left", padx=6)
        ttk.Button(botones, text="Eliminar", command=self._eliminar).pack(side="left")
        ttk.Button(botones, text="Cerrar", command=self.destroy).pack(side="right")
        self._id_actual: str | None = None
        self._refrescar()

    def _refrescar(self) -> None:
        limpiar(self.tabla)
        for eq in self.controlador.listar_equivalencias():
            self.tabla.insert("", "end", iid=eq.id, values=(eq.prioridad, eq.patron, eq.sigla_plan, eq.descripcion))

    def _cargar_seleccion(self, _evento=None) -> None:
        seleccion = self.tabla.selection()
        if not seleccion:
            return
        self._id_actual = seleccion[0]
        prioridad, patron, sigla, descripcion = self.tabla.item(seleccion[0], "values")
        self.v_prioridad.set(prioridad)
        self.v_patron.set(patron)
        self.v_sigla.set(sigla)
        self.v_desc.set(descripcion)

    def _nueva(self) -> None:
        self._id_actual = None
        self.tabla.selection_remove(*self.tabla.selection())
        for var, valor in ((self.v_prioridad, "100"), (self.v_patron, ""), (self.v_sigla, ""), (self.v_desc, "")):
            var.set(valor)

    @mostrar_errores
    def _guardar(self) -> None:
        try:
            prioridad = int(self.v_prioridad.get())
        except ValueError as error:
            raise ValueError("La prioridad debe ser un número entero.") from error
        eq = self.controlador.guardar_equivalencia(self.v_patron.get(), self.v_sigla.get(), self.v_desc.get(),
                                                   prioridad, self._id_actual)
        self._id_actual = eq.id
        self._refrescar()
        self.tabla.selection_set(eq.id)
        self.al_cambiar()

    @mostrar_errores
    def _eliminar(self) -> None:
        if self._id_actual and messagebox.askyesno("Eliminar", "¿Eliminar la regla seleccionada?", parent=self):
            self.controlador.eliminar_equivalencia(self._id_actual)
            self._nueva()
            self._refrescar()
            self.al_cambiar()

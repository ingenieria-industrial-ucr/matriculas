"""Ventana principal de PreEII."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..config import APP_NOMBRE, APP_VERSION, DIRECTORIO_PLANES
from ..controllers import EstudianteController, PlanController, PlanExistenteError, ResumenImportacion
from .comunes import mostrar_errores
from .dialogos import DialogoCredenciales, DialogoDatosPlan, DialogoProgreso, DialogoTexto, VentanaEquivalencias
from .estudiantes_view import EstudiantesView
from .planes_view import PlanesView

_EXCEL = [("Excel", "*.xlsx"), ("Todos los archivos", "*.*")]


class MainWindow(tk.Tk):
    def __init__(self, estudiantes: EstudianteController, planes: PlanController, ruta_bd: str = "") -> None:
        super().__init__()
        self.title(f"{APP_NOMBRE} {APP_VERSION} — Revisión de prematrículas")
        self.geometry("1360x820")
        self.minsize(1000, 600)
        self.est_ctrl = estudiantes
        self.plan_ctrl = planes

        estilo = ttk.Style(self)
        if "vista" in estilo.theme_names():
            estilo.theme_use("vista")
        estilo.configure("Treeview", rowheight=22)

        self._crear_menu()
        self.pestanas = ttk.Notebook(self)
        self.pestanas.pack(fill="both", expand=True, padx=6, pady=(6, 0))
        self.vista_estudiantes = EstudiantesView(self.pestanas, estudiantes, planes)
        self.vista_planes = PlanesView(self.pestanas, planes, self.refrescar,
                                       self.importar_plan_html, self.importar_plan_excel)
        self.pestanas.add(self.vista_estudiantes, text="  Estudiantes  ")
        self.pestanas.add(self.vista_planes, text="  Planes de estudio  ")

        self.v_estado = tk.StringVar(value=f"Base de datos: {ruta_bd}")
        ttk.Label(self, textvariable=self.v_estado, relief="sunken", anchor="w", padding=(6, 2)).pack(
            fill="x", side="bottom")
        self.refrescar()
        self.after(200, self._bienvenida)

    def _crear_menu(self) -> None:
        barra = tk.Menu(self)
        archivo = tk.Menu(barra, tearoff=False)
        archivo.add_command(label="Importar plan de eMatrícula (HTML/TXT)…", command=self.importar_plan_html)
        archivo.add_command(label="Importar plan de Excel…", command=self.importar_plan_excel)
        archivo.add_separator()
        archivo.add_command(label="Importar estudiantes e historial de Excel…", command=self.importar_datos_excel)
        archivo.add_command(label="Guardar plantilla de importación…", command=self.guardar_plantilla)
        archivo.add_separator()
        archivo.add_command(label="Exportar reporte consolidado (Excel)…", command=self.exportar_consolidado)
        archivo.add_command(label="Exportar mallas individuales (carpeta)…", command=self.exportar_individuales)
        archivo.add_command(label="Exportar estudiantes e historial (Excel)…", command=self.exportar_datos)
        archivo.add_separator()
        archivo.add_command(label="Salir", command=self.destroy)
        barra.add_cascade(label="Archivo", menu=archivo)

        datos = tk.Menu(barra, tearoff=False)
        datos.add_command(label="Descargar expedientes de eMatrícula…", command=self.descargar)
        datos.add_command(label="Procesar portapapeles", command=self.procesar_portapapeles,
                          accelerator="Ctrl+Shift+V")
        datos.add_command(label="Pegar texto manualmente…", command=self.pegar_texto)
        datos.add_separator()
        datos.add_command(label="Recalcular planes detectados automáticamente", command=self.reasignar_planes)
        barra.add_cascade(label="Datos", menu=datos)

        configuracion = tk.Menu(barra, tearoff=False)
        configuracion.add_command(label="Equivalencias de siglas…", command=self.equivalencias)
        barra.add_cascade(label="Configuración", menu=configuracion)

        ayuda = tk.Menu(barra, tearoff=False)
        ayuda.add_command(label="Acerca de", command=self.acerca_de)
        barra.add_cascade(label="Ayuda", menu=ayuda)
        self.config(menu=barra)
        self.bind_all("<Control-V>", lambda _e: self.procesar_portapapeles())

    def refrescar(self) -> None:
        self.vista_planes.refrescar()
        self.vista_estudiantes.refrescar()

    def _bienvenida(self) -> None:
        if not self.plan_ctrl.listar():
            self.pestanas.select(self.vista_planes)
            messagebox.showinfo(
                "Primeros pasos",
                "Aún no hay planes de estudio.\n\n"
                "1. Importe cada plan (viejo, nuevo, …) desde la página «Planes de Estudio» de eMatrícula "
                "guardada como HTML o TXT, o desde Excel. El instalador incluye el plan nuevo y el plan "
                "viejo en la carpeta «planes» del programa.\n"
                "2. Descargue los expedientes (Datos → Descargar) o impórtelos desde Excel.\n\n"
                "A cada estudiante se le asigna el plan que mejor corresponde a su historial; "
                "puede cambiarlo manualmente.",
                parent=self,
            )

    # --- planes ------------------------------------------------------------------
    @mostrar_errores
    def importar_plan_html(self) -> None:
        inicial = str(DIRECTORIO_PLANES) if DIRECTORIO_PLANES.is_dir() else None
        rutas = filedialog.askopenfilenames(parent=self, title="Plan de estudios de eMatrícula", initialdir=inicial,
                                            filetypes=[("Página guardada", "*.html *.htm *.txt"),
                                                       ("Todos los archivos", "*.*")])
        for ruta in rutas:
            leido = self.plan_ctrl.leer_plan_html(ruta)
            plan = leido.plan
            resumen = (f"Archivo: {Path(ruta).name}\n{plan.carrera}\n{plan.enfasis}\n"
                       f"{len(plan.cursos)} cursos en {len(plan.ciclos)} ciclos, {plan.total_creditos:g} créditos.")
            if leido.carne:
                resumen += f"\n\nEl estudiante {leido.carne} {leido.nombre_estudiante} quedará asignado a este plan."
            if leido.advertencias:
                resumen += "\n\nAdvertencias:\n" + "\n".join(leido.advertencias)
            sugerido = Path(ruta).stem.replace("plan", "").strip().upper()
            self._guardar_plan(plan, resumen, sugerido, (leido.carne, leido.nombre_estudiante))

    @mostrar_errores
    def importar_plan_excel(self) -> None:
        ruta = filedialog.askopenfilename(parent=self, title="Plan de estudios en Excel", filetypes=_EXCEL)
        if ruta:
            plan = self.plan_ctrl.leer_plan_excel(ruta)
            resumen = f"Archivo: {Path(ruta).name}\n{len(plan.cursos)} cursos, {plan.total_creditos:g} créditos."
            self._guardar_plan(plan, resumen, plan.codigo or Path(ruta).stem, None)

    def _guardar_plan(self, plan, resumen: str, codigo_sugerido: str, estudiante) -> None:
        datos = DialogoDatosPlan(self, plan.codigo if plan.codigo and plan.codigo != plan.carrera
                                 else codigo_sugerido, plan.nombre, resumen).mostrar()
        if not datos:
            return
        try:
            self.plan_ctrl.guardar_importado(plan, *datos, estudiante_del_archivo=estudiante)
        except PlanExistenteError as error:
            if not messagebox.askyesno("Plan existente", f"{error}\n\n¿Desea reemplazar sus cursos? Los "
                                                         "estudiantes asignados se conservan.", parent=self):
                return
            self.plan_ctrl.guardar_importado(plan, *datos, reemplazar=True, estudiante_del_archivo=estudiante)
        self.est_ctrl.reasignar_todos_automatico()
        self.refrescar()
        self.v_estado.set(f"Plan {datos[0]} importado ({len(plan.cursos)} cursos).")

    # --- datos de estudiantes ----------------------------------------------------
    def descargar(self) -> None:
        credenciales = DialogoCredenciales(self).mostrar()
        if not credenciales:
            return
        usuario, clave = credenciales

        def tarea(avisar):
            return self.est_ctrl.descargar_ematricula(usuario, clave, avisar)

        def terminado(resumen: ResumenImportacion):
            self.refrescar()
            self.pestanas.select(self.vista_estudiantes)
            messagebox.showinfo("Descarga finalizada", resumen.texto(), parent=self)

        def fallo(error: Exception):
            messagebox.showerror("Descarga", str(error), parent=self)

        DialogoProgreso(self, "Descargando expedientes", tarea, terminado, fallo)

    def procesar_portapapeles(self) -> None:
        try:
            texto = self.clipboard_get()
        except tk.TclError:
            texto = ""
        self._procesar_texto(texto, permitir_editar=True)

    def pegar_texto(self) -> None:
        texto = DialogoTexto(self).mostrar()
        if texto:
            self._procesar_texto(texto, permitir_editar=False)

    @mostrar_errores
    def _procesar_texto(self, texto: str, permitir_editar: bool) -> None:
        try:
            est, datos = self.est_ctrl.procesar_portapapeles(texto)
        except ValueError as error:
            if permitir_editar and messagebox.askyesno(
                    "Portapapeles", f"{error}\n\n¿Desea pegar el texto manualmente?", parent=self):
                self.pegar_texto()
            elif not permitir_editar:
                raise
            return
        self.refrescar()
        self.pestanas.select(self.vista_estudiantes)
        self.vista_estudiantes.v_filtro.set("")
        self.vista_estudiantes.seleccionar_carne(est.carne)
        detalle = (f"{len(datos.historial)} registros de historial" if datos.tipo == "expediente"
                   else f"{len(datos.solicitudes)} cursos solicitados")
        self.v_estado.set(f"{datos.tipo.capitalize()} de {est.carne} {est.nombre} procesado: {detalle}.")

    @mostrar_errores
    def importar_datos_excel(self) -> None:
        ruta = filedialog.askopenfilename(parent=self, title="Estudiantes e historial en Excel", filetypes=_EXCEL)
        if ruta:
            resumen = self.est_ctrl.importar_excel(ruta)
            self.refrescar()
            messagebox.showinfo("Importación finalizada", resumen.texto(), parent=self)

    @mostrar_errores
    def guardar_plantilla(self) -> None:
        ruta = filedialog.asksaveasfilename(parent=self, title="Plantilla de importación", defaultextension=".xlsx",
                                            initialfile="plantilla_estudiantes.xlsx", filetypes=_EXCEL)
        if ruta:
            self.est_ctrl.exportar_plantilla(ruta)
            self.v_estado.set(f"Plantilla guardada en {ruta}")

    @mostrar_errores
    def reasignar_planes(self) -> None:
        cambios = self.est_ctrl.reasignar_todos_automatico()
        self.refrescar()
        messagebox.showinfo("Planes", f"Se actualizaron {cambios} asignación(es) automática(s).\n"
                                      "Las asignaciones manuales no se modifican.", parent=self)

    # --- reportes ------------------------------------------------------------------
    @mostrar_errores
    def exportar_consolidado(self) -> None:
        ruta = filedialog.asksaveasfilename(parent=self, title="Reporte consolidado", defaultextension=".xlsx",
                                            initialfile="reporte_consolidado.xlsx", filetypes=_EXCEL)
        if ruta:
            incluir = messagebox.askyesno("Reporte consolidado",
                                          "¿Incluir una hoja con la malla de cada estudiante?", parent=self)
            self.est_ctrl.exportar_consolidado(ruta, incluir_mallas=incluir)
            messagebox.showinfo("Exportar", f"Reporte guardado en:\n{ruta}", parent=self)

    @mostrar_errores
    def exportar_individuales(self) -> None:
        carpeta = filedialog.askdirectory(parent=self, title="Carpeta para las mallas")
        if carpeta:
            rutas = self.est_ctrl.exportar_mallas_individuales(carpeta)
            messagebox.showinfo("Exportar", f"Se generaron {len(rutas)} archivo(s) en:\n{carpeta}", parent=self)

    @mostrar_errores
    def exportar_datos(self) -> None:
        ruta = filedialog.asksaveasfilename(parent=self, title="Estudiantes e historial", defaultextension=".xlsx",
                                            initialfile="estudiantes_historial.xlsx", filetypes=_EXCEL)
        if ruta:
            self.est_ctrl.exportar_datos(ruta)
            messagebox.showinfo("Exportar", f"Datos guardados en:\n{ruta}\n\nEste archivo se puede volver a "
                                            "importar con Archivo → Importar estudiantes e historial.", parent=self)

    # --- otros -----------------------------------------------------------------------
    def equivalencias(self) -> None:
        VentanaEquivalencias(self, self.plan_ctrl, self.refrescar)

    def acerca_de(self) -> None:
        messagebox.showinfo(
            "Acerca de",
            f"{APP_NOMBRE} {APP_VERSION}\nSoftware de soporte de revisión de prematrículas\n"
            "Escuela de Ingeniería Industrial, Universidad de Costa Rica\n\n"
            "Desarrollado por Mauricio Andrés Zamora Hernández",
            parent=self,
        )

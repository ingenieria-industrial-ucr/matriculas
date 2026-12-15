"""Pestaña de estudiantes: lista, malla, historial, cursos disponibles y prematrícula."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ..controllers import DetalleEstudiante, EstudianteController, PlanController
from ..models.evaluador import EstadoCurso, Situacion, clasificar_estado
from .comunes import crear_tabla, limpiar, mostrar_errores, numero
from .malla_canvas import MallaCanvas, leyenda

_SIN_PLAN = "(sin plan)"


class EstudiantesView(ttk.Frame):
    def __init__(self, padre, estudiantes: EstudianteController, planes: PlanController) -> None:
        super().__init__(padre)
        self.ctrl = estudiantes
        self.planes_ctrl = planes
        self.detalle: DetalleEstudiante | None = None
        self._planes_por_texto: dict[str, str | None] = {}

        division = ttk.PanedWindow(self, orient="horizontal")
        division.pack(fill="both", expand=True)
        division.add(self._panel_lista(division), weight=1)
        division.add(self._panel_detalle(division), weight=3)

    # --- construcción ----------------------------------------------------------
    def _panel_lista(self, padre) -> ttk.Frame:
        marco = ttk.Frame(padre, padding=6)
        busqueda = ttk.Frame(marco)
        busqueda.pack(fill="x")
        ttk.Label(busqueda, text="Buscar:").pack(side="left")
        self.v_filtro = tk.StringVar()
        self.v_filtro.trace_add("write", lambda *_: self.refrescar())
        ttk.Entry(busqueda, textvariable=self.v_filtro).pack(side="left", fill="x", expand=True, padx=4)

        contenedor, self.lista = crear_tabla(marco, [
            ("carne", "Carné", 75), ("nombre", "Nombre", 200), ("plan", "Plan", 70), ("avance", "Avance", 60),
        ], altura=25)
        contenedor.pack(fill="both", expand=True, pady=4)
        self.lista.configure(selectmode="extended")
        self.lista.bind("<<TreeviewSelect>>", self._al_seleccionar)

        self.v_total = tk.StringVar()
        ttk.Label(marco, textvariable=self.v_total, foreground="#555").pack(anchor="w")
        botones = ttk.Frame(marco)
        botones.pack(fill="x", pady=(4, 0))
        ttk.Button(botones, text="Exportar malla(s)…", command=self.exportar_seleccion).pack(side="left")
        ttk.Button(botones, text="Eliminar", command=self.eliminar_seleccion).pack(side="right")
        return marco

    def _panel_detalle(self, padre) -> ttk.Frame:
        marco = ttk.Frame(padre, padding=6)
        encabezado = ttk.Frame(marco)
        encabezado.pack(fill="x")
        self.v_titulo = tk.StringVar(value="Seleccione un estudiante")
        ttk.Label(encabezado, textvariable=self.v_titulo, font=("Segoe UI", 12, "bold")).pack(anchor="w")
        self.v_resumen = tk.StringVar()
        ttk.Label(encabezado, textvariable=self.v_resumen, foreground="#333").pack(anchor="w")

        barra_plan = ttk.Frame(marco)
        barra_plan.pack(fill="x", pady=6)
        ttk.Label(barra_plan, text="Plan de estudios:").pack(side="left")
        self.v_plan = tk.StringVar()
        self.combo_plan = ttk.Combobox(barra_plan, textvariable=self.v_plan, state="readonly", width=45)
        self.combo_plan.pack(side="left", padx=4)
        self.combo_plan.bind("<<ComboboxSelected>>", self._cambiar_plan)
        ttk.Button(barra_plan, text="Detectar automáticamente", command=self._plan_automatico).pack(side="left")
        self.v_origen_plan = tk.StringVar()
        ttk.Label(barra_plan, textvariable=self.v_origen_plan, foreground="#666").pack(side="left", padx=6)

        pestanas = ttk.Notebook(marco)
        pestanas.pack(fill="both", expand=True)

        # Malla
        p_malla = ttk.Frame(pestanas, padding=4)
        leyenda(p_malla).pack(anchor="w", pady=(0, 4))
        self.malla = MallaCanvas(p_malla, self._mostrar_curso)
        self.malla.pack(fill="both", expand=True)
        self.txt_curso = tk.Text(p_malla, height=6, wrap="word", state="disabled", background="#FAFAFA")
        self.txt_curso.pack(fill="x", pady=(4, 0))
        pestanas.add(p_malla, text="Malla")

        # Historial
        cont, self.t_historial = crear_tabla(pestanas, [
            ("sigla", "Sigla", 70), ("curso", "Curso", 300), ("cred", "Cr.", 40), ("grupo", "Grupo", 50),
            ("periodo", "Periodo", 70), ("estado", "Estado", 110), ("nota", "Nota", 50), ("plan", "En el plan", 90),
        ])
        pestanas.add(cont, text="Historial")

        # Disponibles
        cont, self.t_disponibles = crear_tabla(pestanas, [
            ("ciclo", "Ciclo", 50), ("sigla", "Sigla", 70), ("curso", "Curso", 320), ("cred", "Cr.", 40),
            ("correq", "Correquisitos", 120), ("estado", "Último estado", 110),
        ])
        pestanas.add(cont, text="Cursos disponibles")

        # Otros cursos
        cont, self.t_otros = crear_tabla(pestanas, [
            ("sigla", "Sigla", 70), ("curso", "Curso", 320), ("cred", "Cr.", 40), ("periodo", "Periodo", 70),
            ("estado", "Estado", 110), ("nota", "Nota", 50),
        ])
        pestanas.add(cont, text="Fuera del plan")

        # Prematrícula
        p_pre = ttk.Frame(pestanas, padding=4)
        cont, self.t_solicitudes = crear_tabla(p_pre, [
            ("sigla", "Sigla", 70), ("curso", "Curso", 300), ("cred", "Cr.", 40),
            ("aut", "Autorización", 120), ("dec", "Decl. jurada", 80), ("revision", "Revisión", 200),
        ], altura=8)
        cont.pack(fill="both", expand=True)
        self.v_comentarios = tk.StringVar()
        ttk.Label(p_pre, textvariable=self.v_comentarios, justify="left", wraplength=700).pack(anchor="w", pady=4)
        pestanas.add(p_pre, text="Prematrícula")
        return marco

    # --- datos -----------------------------------------------------------------
    def refrescar(self) -> None:
        seleccion = set(self.lista.selection())
        limpiar(self.lista)
        planes = {p.id: p.codigo for p in self.planes_ctrl.listar()}
        filas = self.ctrl.listar(self.v_filtro.get())
        for est, malla in filas:
            avance = f"{malla.avance:.0%}" if malla else ""
            self.lista.insert("", "end", iid=est.id,
                              values=(est.carne, est.nombre, planes.get(est.plan_id or "", "—"), avance))
        visibles = [i for i in seleccion if self.lista.exists(i)]
        if visibles:
            self.lista.selection_set(visibles)
        self.v_total.set(f"{len(filas)} estudiante(s)")
        self._cargar_planes_combo()
        if self.detalle and self.lista.exists(self.detalle.estudiante.id):
            self.mostrar(self.detalle.estudiante.id)
        elif self.detalle:
            self._limpiar_detalle()

    def _cargar_planes_combo(self) -> None:
        self._planes_por_texto = {_SIN_PLAN: None}
        for plan in self.planes_ctrl.listar():
            self._planes_por_texto[str(plan)] = plan.id
        self.combo_plan.configure(values=list(self._planes_por_texto))

    def _al_seleccionar(self, _evento=None) -> None:
        seleccion = self.lista.selection()
        if len(seleccion) == 1:
            self.mostrar(seleccion[0])

    def seleccionar_carne(self, carne: str) -> None:
        for item in self.lista.get_children():
            if self.lista.set(item, "carne") == carne:
                self.lista.selection_set(item)
                self.lista.see(item)
                self.mostrar(item)
                return

    @mostrar_errores
    def mostrar(self, estudiante_id: str) -> None:
        d = self.ctrl.detalle(estudiante_id)
        self.detalle = d
        if d is None:
            self._limpiar_detalle()
            return
        e = d.estudiante
        self.v_titulo.set(f"{e.carne} — {e.nombre}")
        if d.malla:
            m = d.malla
            self.v_resumen.set(
                f"Créditos aprobados: {numero(m.creditos_aprobados)} de {numero(m.creditos_plan)} "
                f"({m.avance:.1%})   ·   Matriculados: {numero(m.creditos_matriculados)}   ·   "
                f"Ciclo actual: {m.ciclo_actual or '—'}   ·   Disponibles: {len(m.disponibles)}   ·   "
                f"Fuera del plan: {len(m.otros_cursos)}"
            )
        else:
            self.v_resumen.set(f"{len(d.historial)} registros en el historial. Asigne un plan para ver la malla.")
        self.v_plan.set(str(d.plan) if d.plan else _SIN_PLAN)
        self.v_origen_plan.set("(asignado manualmente)" if e.plan_manual else "(detectado automáticamente)"
                               if d.plan else "")
        self.malla.mostrar(d.malla, "Sin plan de estudios asignado. Elija uno arriba o importe un plan.")
        self._escribir_curso("Haga clic en un curso de la malla para ver su detalle.")
        self._llenar_tablas(d)

    def _llenar_tablas(self, d: DetalleEstudiante) -> None:
        for tabla in (self.t_historial, self.t_disponibles, self.t_otros, self.t_solicitudes):
            limpiar(tabla)

        en_plan: dict[str, str] = {}
        if d.malla:
            for ec in d.malla.cursos:
                for intento in ec.intentos:
                    en_plan[intento.id] = ec.curso.sigla
        for h in d.historial:
            situacion = clasificar_estado(h.estado)
            self.t_historial.insert("", "end", tags=(situacion.value,), values=(
                h.sigla, h.nombre, numero(h.creditos), h.grupo, h.periodo_texto, h.estado, h.nota,
                en_plan.get(h.id, "—")))

        if d.malla:
            for ec in d.malla.disponibles:
                self.t_disponibles.insert("", "end", tags=("DISPONIBLE",), values=(
                    ec.curso.ciclo, ec.curso.sigla, ec.curso.nombre, numero(ec.curso.creditos),
                    " ".join(ec.curso.correquisitos), ec.estado_texto))
            for h in d.malla.otros_cursos:
                self.t_otros.insert("", "end", tags=(clasificar_estado(h.estado).value,), values=(
                    h.sigla, h.nombre, numero(h.creditos), h.periodo_texto, h.estado, h.nota))

        estados = {ec.curso.sigla: ec for ec in d.malla.cursos} if d.malla else {}
        for s in d.solicitudes:
            ec = estados.get(s.sigla)
            if ec is None:
                revision, etiqueta = "No está en el plan", Situacion.OTRO.value
            elif ec.situacion is Situacion.APROBADO:
                revision, etiqueta = "¡Ya aprobado!", Situacion.REPROBADO.value
            elif ec.disponible:
                revision, etiqueta = "Cumple requisitos", "DISPONIBLE"
            else:
                faltan = [k for k, v in ec.requisitos.items() if v is not Situacion.APROBADO]
                revision = "Faltan requisitos: " + " ".join(faltan) if faltan else ec.situacion.value
                etiqueta = Situacion.MATRICULADO.value
            self.t_solicitudes.insert("", "end", tags=(etiqueta,), values=(
                s.sigla, s.nombre, numero(s.creditos), s.autorizacion, "SI" if s.declaracion_jurada else "NO",
                revision))
        comentarios = []
        if d.estudiante.comentario_estudiante:
            comentarios.append(f"Comentario del estudiante: {d.estudiante.comentario_estudiante}")
        if d.estudiante.comentario_profesor:
            comentarios.append(f"Comentario hacia el estudiante: {d.estudiante.comentario_profesor}")
        if not d.solicitudes:
            comentarios.append("Sin prematrícula registrada. Use Datos → Procesar portapapeles con la "
                               "página de prematrícula copiada.")
        self.v_comentarios.set("\n".join(comentarios))

    def _mostrar_curso(self, ec: EstadoCurso) -> None:
        lineas = [f"{ec.curso.sigla} — {ec.curso.nombre} ({numero(ec.curso.creditos)} créditos, ciclo "
                  f"{ec.curso.ciclo}). Situación: {ec.situacion.value}" + ("  ·  DISPONIBLE" if ec.disponible else "")]
        if ec.requisitos:
            lineas.append("Requisitos: " + ", ".join(f"{s} ({v.value.lower()})" for s, v in ec.requisitos.items()))
        if ec.correquisitos:
            lineas.append("Correquisitos: " + ", ".join(f"{s} ({v.value.lower()})"
                                                       for s, v in ec.correquisitos.items()))
        if ec.intentos:
            lineas.append("Intentos: " + "; ".join(
                f"{i.sigla} {i.periodo_texto} {i.estado} {i.nota}".strip() for i in ec.intentos))
        self._escribir_curso("\n".join(lineas))

    def _escribir_curso(self, texto: str) -> None:
        self.txt_curso.configure(state="normal")
        self.txt_curso.delete("1.0", "end")
        self.txt_curso.insert("1.0", texto)
        self.txt_curso.configure(state="disabled")

    def _limpiar_detalle(self) -> None:
        self.detalle = None
        self.v_titulo.set("Seleccione un estudiante")
        self.v_resumen.set("")
        self.v_plan.set("")
        self.v_origen_plan.set("")
        self.malla.mostrar(None, "Seleccione un estudiante de la lista.")
        for tabla in (self.t_historial, self.t_disponibles, self.t_otros, self.t_solicitudes):
            limpiar(tabla)

    # --- acciones --------------------------------------------------------------
    @mostrar_errores
    def _cambiar_plan(self, _evento=None) -> None:
        if not self.detalle:
            return
        self.ctrl.asignar_plan(self.detalle.estudiante.id, self._planes_por_texto.get(self.v_plan.get()))
        self.refrescar()

    @mostrar_errores
    def _plan_automatico(self) -> None:
        if not self.detalle:
            return
        plan = self.ctrl.asignar_plan_automatico(self.detalle.estudiante.id, forzar=True)
        self.refrescar()
        if plan is None:
            messagebox.showinfo("Plan", "No hay planes de estudio importados.", parent=self)

    def _seleccion(self) -> list[str]:
        return list(self.lista.selection())

    @mostrar_errores
    def exportar_seleccion(self) -> None:
        ids = self._seleccion()
        if not ids:
            messagebox.showinfo("Exportar", "Seleccione uno o más estudiantes.", parent=self)
            return
        if len(ids) == 1:
            carne = self.lista.set(ids[0], "carne")
            nombre = self.lista.set(ids[0], "nombre").upper()
            ruta = filedialog.asksaveasfilename(parent=self, title="Guardar malla", defaultextension=".xlsx",
                                                initialfile=f"{carne}-{nombre}.xlsx",
                                                filetypes=[("Excel", "*.xlsx")])
            if ruta:
                self.ctrl.exportar_malla(ids[0], ruta)
                messagebox.showinfo("Exportar", f"Reporte guardado en:\n{ruta}", parent=self)
        else:
            ruta = filedialog.asksaveasfilename(parent=self, title="Guardar reporte consolidado",
                                                defaultextension=".xlsx", initialfile="reporte_consolidado.xlsx",
                                                filetypes=[("Excel", "*.xlsx")])
            if ruta:
                self.ctrl.exportar_consolidado(ruta, ids)
                messagebox.showinfo("Exportar", f"Reporte de {len(ids)} estudiantes guardado en:\n{ruta}",
                                    parent=self)

    @mostrar_errores
    def eliminar_seleccion(self) -> None:
        ids = self._seleccion()
        if not ids:
            return
        if messagebox.askyesno("Eliminar", f"¿Eliminar {len(ids)} estudiante(s) con su historial y "
                                           "prematrícula? Esta acción no se puede deshacer.", parent=self):
            for estudiante_id in ids:
                self.ctrl.eliminar(estudiante_id)
            self.refrescar()

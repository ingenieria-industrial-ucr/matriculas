"""Pestaña de planes de estudio."""
from __future__ import annotations

from tkinter import filedialog, messagebox, ttk
from typing import Callable

from ..controllers import PlanController
from .comunes import crear_tabla, limpiar, mostrar_errores, numero
from .dialogos import DialogoDatosPlan

_ROMANOS = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV"]


class PlanesView(ttk.Frame):
    def __init__(self, padre, controlador: PlanController, al_cambiar: Callable[[], None],
                 importar_html: Callable[[], None], importar_excel: Callable[[], None]) -> None:
        super().__init__(padre, padding=6)
        self.ctrl = controlador
        self.al_cambiar = al_cambiar

        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 6))
        ttk.Button(barra, text="Importar de eMatrícula…", command=importar_html).pack(side="left")
        ttk.Button(barra, text="Importar de Excel…", command=importar_excel).pack(side="left", padx=4)
        ttk.Button(barra, text="Exportar a Excel…", command=self.exportar).pack(side="left")
        ttk.Separator(barra, orient="vertical").pack(side="left", fill="y", padx=8)
        ttk.Button(barra, text="Editar código/nombre…", command=self.editar).pack(side="left")
        ttk.Button(barra, text="Marcar predeterminado", command=self.predeterminado).pack(side="left", padx=4)
        ttk.Button(barra, text="Eliminar", command=self.eliminar).pack(side="right")

        division = ttk.PanedWindow(self, orient="vertical")
        division.pack(fill="both", expand=True)
        cont, self.t_planes = crear_tabla(division, [
            ("codigo", "Código", 110), ("nombre", "Nombre", 260), ("carrera", "Carrera / énfasis", 300),
            ("cursos", "Cursos", 60), ("creditos", "Créditos", 70), ("estudiantes", "Estudiantes", 80),
            ("pred", "Predeterminado", 100),
        ], altura=5)
        division.add(cont, weight=1)
        self.t_planes.bind("<<TreeviewSelect>>", lambda _e: self._mostrar_cursos())

        cont, self.t_cursos = crear_tabla(division, [
            ("sigla", "Sigla", 80), ("curso", "Curso", 380), ("cred", "Créditos", 60),
            ("req", "Requisitos", 220), ("correq", "Correquisitos", 160),
        ], altura=18, mostrar_arbol=True)
        division.add(cont, weight=4)

    def refrescar(self) -> None:
        seleccion = self.t_planes.selection()
        limpiar(self.t_planes)
        for plan in self.ctrl.listar():
            carrera = f"{plan.carrera} - {plan.enfasis}" if plan.enfasis else plan.carrera
            self.t_planes.insert("", "end", iid=plan.id, values=(
                plan.codigo, plan.nombre, carrera, len(plan.cursos), numero(plan.total_creditos),
                self.ctrl.contar_estudiantes(plan.id), "✔" if plan.predeterminado else ""))
        visibles = [i for i in seleccion if self.t_planes.exists(i)]
        if visibles:
            self.t_planes.selection_set(visibles)
        elif self.t_planes.get_children():
            self.t_planes.selection_set(self.t_planes.get_children()[0])
        self._mostrar_cursos()

    def _plan_seleccionado(self) -> str | None:
        seleccion = self.t_planes.selection()
        return seleccion[0] if seleccion else None

    def _mostrar_cursos(self) -> None:
        limpiar(self.t_cursos)
        plan_id = self._plan_seleccionado()
        plan = self.ctrl.obtener(plan_id) if plan_id else None
        if plan is None:
            return
        for ciclo in plan.ciclos:
            cursos = plan.cursos_del_ciclo(ciclo)
            nombre = f"Ciclo {_ROMANOS[ciclo] if ciclo < len(_ROMANOS) else ciclo}"
            nodo = self.t_cursos.insert("", "end", text=nombre, open=True, values=(
                "", f"{len(cursos)} cursos", numero(sum(c.creditos for c in cursos)), "", ""))
            for c in cursos:
                self.t_cursos.insert(nodo, "end", values=(
                    c.sigla, c.nombre, numero(c.creditos), " ".join(c.requisitos), " ".join(c.correquisitos)))

    @mostrar_errores
    def exportar(self) -> None:
        plan_id = self._plan_seleccionado()
        if not plan_id:
            messagebox.showinfo("Exportar", "Seleccione un plan.", parent=self)
            return
        codigo = self.t_planes.set(plan_id, "codigo")
        ruta = filedialog.asksaveasfilename(parent=self, title="Exportar plan", defaultextension=".xlsx",
                                            initialfile=f"plan_{codigo}.xlsx", filetypes=[("Excel", "*.xlsx")])
        if ruta:
            self.ctrl.exportar_excel(plan_id, ruta)
            messagebox.showinfo("Exportar", f"Plan guardado en:\n{ruta}", parent=self)

    @mostrar_errores
    def editar(self) -> None:
        plan_id = self._plan_seleccionado()
        if not plan_id:
            return
        datos = DialogoDatosPlan(self, self.t_planes.set(plan_id, "codigo"), self.t_planes.set(plan_id, "nombre")).mostrar()
        if datos:
            self.ctrl.actualizar(plan_id, *datos)
            self.al_cambiar()

    @mostrar_errores
    def predeterminado(self) -> None:
        plan_id = self._plan_seleccionado()
        if plan_id:
            self.ctrl.marcar_predeterminado(plan_id)
            self.al_cambiar()

    @mostrar_errores
    def eliminar(self) -> None:
        plan_id = self._plan_seleccionado()
        if not plan_id:
            return
        cantidad = self.ctrl.contar_estudiantes(plan_id)
        aviso = f"\n\n{cantidad} estudiante(s) quedarán sin plan asignado." if cantidad else ""
        if messagebox.askyesno("Eliminar plan", f"¿Eliminar el plan {self.t_planes.set(plan_id, 'codigo')}?"
                                                f"{aviso}\nEsta acción no se puede deshacer.", parent=self):
            self.ctrl.eliminar(plan_id)
            self.al_cambiar()

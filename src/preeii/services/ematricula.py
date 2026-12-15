"""Cliente HTTP para descargar los expedientes asignados al docente en eMatrícula."""
from __future__ import annotations

import ssl
from typing import Callable, Iterator

from ..config import URL_LISTADO, URL_LOGIN, URL_NOTAS
from ..models.entities import RegistroHistorial
from .expediente_parser import EstudianteListado, parsear_expediente_html, parsear_listado_html


class CredencialesInvalidasError(Exception):
    pass


def _sesion_legacy():
    """Sesión de requests que acepta la renegociación SSL antigua del servidor de eMatrícula."""
    import requests
    import urllib3
    from requests.adapters import HTTPAdapter

    class _Adaptador(HTTPAdapter):
        def __init__(self, contexto, **kwargs):
            self._contexto = contexto
            super().__init__(**kwargs)

        def init_poolmanager(self, connections, maxsize, block=False, **kwargs):
            self.poolmanager = urllib3.poolmanager.PoolManager(
                num_pools=connections, maxsize=maxsize, block=block, ssl_context=self._contexto)

    contexto = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
    contexto.options |= 0x4  # OP_LEGACY_SERVER_CONNECT
    sesion = requests.Session()
    sesion.mount("https://", _Adaptador(contexto))
    return sesion


class ClienteEMatricula:
    def __init__(self, usuario: str, clave: str) -> None:
        self._usuario = usuario
        self._clave = clave
        self._sesion = None

    def iniciar_sesion(self) -> list[EstudianteListado]:
        self._sesion = _sesion_legacy()
        self._sesion.post(URL_LOGIN, data={"user": self._usuario, "password": self._clave}, timeout=60)
        respuesta = self._sesion.get(URL_LISTADO, timeout=60)
        if "Listado de estudiantes asignados al profesor" not in respuesta.text:
            raise CredencialesInvalidasError(
                "No se pudo obtener la información. Verifique su usuario y contraseña.")
        return parsear_listado_html(respuesta.text)

    def descargar_expediente(self, estudiante: EstudianteListado) -> list[RegistroHistorial]:
        respuesta = self._sesion.get(URL_NOTAS.format(estudiante.clave), timeout=60)
        return parsear_expediente_html(respuesta.text)

    def descargar_todos(
        self, progreso: Callable[[int, int, EstudianteListado], None] | None = None
    ) -> Iterator[tuple[EstudianteListado, list[RegistroHistorial]]]:
        estudiantes = self.iniciar_sesion()
        for i, est in enumerate(estudiantes, start=1):
            if progreso:
                progreso(i, len(estudiantes), est)
            yield est, self.descargar_expediente(est)

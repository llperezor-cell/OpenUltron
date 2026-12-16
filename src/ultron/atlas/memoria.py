r"""
Memoria traída de ATLAS (gastos, lista de compras, contactos, notas…), compartida entre la PC y el celular.

Si existe FIREBASE_URL (en ~/.openjarvis/cloud-keys.env, o en el .env de la carpeta ATLAS), todo se guarda
en Firebase Realtime Database y el celular (la app de Atlas) ve lo mismo. Si no, se guarda en
~/.openjarvis/atlas_memoria.json. La primera vez copia lo que ya tenía Atlas (Documentos\ATLAS\memoria.json).

Estructura (igual en la nube y en el archivo):
    notas/<id>:          {texto, proyecto, fecha, origen}
    chat/<id>:           {rol: "user"|"model", texto, fecha, origen}
    recordatorios/<id>:  {texto, cuando (segundos epoch), hecho, origen}
    estado:              {proyecto}
"""

import json
import os
import random
import re
import time
from pathlib import Path

import requests

from ultron.core.paths import get_config_dir

CARPETA_ATLAS = Path.home() / "Documents" / "ATLAS"   # el Atlas de antes (si existe)
ARCHIVO_LOCAL = get_config_dir() / "atlas_memoria.json"
ARCHIVOS_ENV = [get_config_dir() / "cloud-keys.env", CARPETA_ATLAS / ".env"]
ORIGEN = "pc"
MAX_CHAT = 40


def leer_env(nombre: str) -> str | None:
    """Lee una variable del entorno o del archivo .env."""
    valor = os.environ.get(nombre)
    if valor:
        return valor.strip()
    for archivo in ARCHIVOS_ENV:
        try:
            for linea in archivo.read_text(encoding="utf-8").splitlines():
                if linea.strip().startswith(nombre + "="):
                    valor = linea.split("=", 1)[1].strip().strip('"').strip("'")
                    if valor:
                        return valor
        except OSError:
            continue
    return None


def nuevo_id() -> str:
    return f"{int(time.time() * 1000)}-{random.randrange(16**4):04x}"


class Memoria:
    def __init__(self) -> None:
        url = leer_env("FIREBASE_URL")
        self.url = url.rstrip("/") if url else None
        self.datos: dict = {"notas": {}, "chat": {}, "recordatorios": {}, "estado": {},
                            "habitos": {}, "seguridad": {}, "finanzas": {}, "compras": {}, "contactos": {},
                            "lugares": {}}
        self.ultima_sincronizacion = 0.0
        self.cargar()

    # ------------------------------------------------------------------ base
    @property
    def en_la_nube(self) -> bool:
        return self.url is not None

    def _guardar_local(self) -> None:
        ARCHIVO_LOCAL.parent.mkdir(parents=True, exist_ok=True)
        ARCHIVO_LOCAL.write_text(json.dumps(self.datos, ensure_ascii=False, indent=1), encoding="utf-8")

    def _nube(self, metodo: str, ruta: str, valor=None):
        if not self.url:
            return None
        try:
            direccion = f"{self.url}/{ruta}.json" if ruta else f"{self.url}.json"
            r = requests.request(metodo, direccion, json=valor, timeout=8)
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError):
            return None

    def cargar(self) -> None:
        """Trae la memoria de la nube (o del archivo local si no hay nube)."""
        remoto = self._nube("GET", "")
        if isinstance(remoto, dict):
            for clave in self.datos:
                self.datos[clave] = remoto.get(clave) or {}
            self._guardar_local()
        else:
            origen = ARCHIVO_LOCAL if ARCHIVO_LOCAL.exists() else CARPETA_ATLAS / "memoria.json"
            try:
                guardado = json.loads(origen.read_text(encoding="utf-8"))
                for clave in self.datos:
                    self.datos[clave] = guardado.get(clave) or {}
            except (OSError, ValueError):
                pass
        self.ultima_sincronizacion = time.time()

    def sincronizar_si_toca(self, cada: int = 60) -> None:
        if self.en_la_nube and time.time() - self.ultima_sincronizacion > cada:
            self.cargar()

    def _poner(self, coleccion: str, id_: str, obj: dict) -> None:
        self.datos.setdefault(coleccion, {})[id_] = obj
        self._guardar_local()
        self._nube("PUT", f"{coleccion}/{id_}", obj)

    def _borrar(self, coleccion: str, id_: str) -> None:
        self.datos.get(coleccion, {}).pop(id_, None)
        self._guardar_local()
        self._nube("DELETE", f"{coleccion}/{id_}")

    @staticmethod
    def _ordenados(coleccion: dict) -> list[tuple[str, dict]]:
        return sorted(coleccion.items(), key=lambda par: par[0])

    # --------------------------------------------------------------- proyecto
    @property
    def proyecto(self) -> str | None:
        return (self.datos.get("estado") or {}).get("proyecto")

    def cambiar_proyecto(self, nombre: str | None) -> None:
        self.datos["estado"] = {"proyecto": nombre}
        self._guardar_local()
        self._nube("PUT", "estado", self.datos["estado"])

    def proyectos(self) -> list[str]:
        nombres = {n.get("proyecto") for n in self.datos["notas"].values() if n.get("proyecto")}
        return sorted(nombres)

    # ------------------------------------------------------------------ notas
    def recordar(self, texto: str) -> None:
        self._poner("notas", nuevo_id(), {
            "texto": texto,
            "proyecto": self.proyecto,
            "fecha": time.strftime("%Y-%m-%d %H:%M"),
            "origen": ORIGEN,
        })

    def notas(self, proyecto: str | None = None, limite: int = 60) -> list[dict]:
        lista = [n for _, n in self._ordenados(self.datos["notas"])]
        if proyecto:
            lista = [n for n in lista if (n.get("proyecto") or "").lower() == proyecto.lower()]
        return lista[-limite:]

    # ------------------------------------------------------------------- chat
    def guardar_mensaje(self, rol: str, texto: str) -> None:
        self._poner("chat", nuevo_id(), {
            "rol": rol, "texto": texto,
            "fecha": time.strftime("%Y-%m-%d %H:%M"), "origen": ORIGEN,
        })
        sobrantes = self._ordenados(self.datos["chat"])[:-MAX_CHAT]
        for id_, _ in sobrantes:
            self._borrar("chat", id_)

    def chat_reciente(self, cantidad: int) -> list[dict]:
        return [m for _, m in self._ordenados(self.datos["chat"])][-cantidad:]

    def olvidar_chat(self) -> None:
        self.datos["chat"] = {}
        self._guardar_local()
        self._nube("DELETE", "chat")

    # ---------------------------------------------------------- recordatorios
    def agregar_recordatorio(self, texto: str, cuando: float, tipo: str = "recordatorio") -> None:
        self._poner("recordatorios", nuevo_id(), {
            "texto": texto, "cuando": int(cuando), "hecho": False, "origen": ORIGEN, "tipo": tipo,
        })

    def recordatorios_vencidos(self) -> list[dict]:
        """Devuelve los recordatorios que ya tocan ({texto, tipo, ...}) y los marca como hechos."""
        ahora = time.time()
        vencidos = []
        for id_, r in list(self.datos["recordatorios"].items()):
            if r.get("tipo") == "lugar":  # esos los avisa el celular al llegar al lugar
                continue
            if not r.get("hecho") and r.get("cuando", 0) <= ahora:
                vencidos.append(r)
                r = dict(r, hecho=True)
                self._poner("recordatorios", id_, r)
        return vencidos

    def agregar_recordatorio_lugar(self, texto: str, lugar: str) -> None:
        self._poner("recordatorios", nuevo_id(), {
            "texto": texto, "cuando": 0, "hecho": False, "origen": ORIGEN, "tipo": "lugar", "lugar": lugar,
        })

    def lugares(self) -> list[str]:
        return [l.get("nombre", "") for l in self.datos.get("lugares", {}).values() if l.get("nombre")]

    def recordatorios_pendientes(self) -> list[dict]:
        return sorted(
            (r for r in self.datos["recordatorios"].values() if not r.get("hecho")),
            key=lambda r: r.get("cuando", 0),
        )

    # ---------------------------------------------------------------- hábitos
    def registrar_habito(self, accion: str) -> None:
        """Anota qué hizo Jeremy y a qué hora, para aprender sus costumbres."""
        ahora = time.localtime()
        self._poner("habitos", nuevo_id(), {
            "accion": accion, "fecha": time.strftime("%Y-%m-%d", ahora),
            "hora": ahora.tm_hour, "dia_semana": ahora.tm_wday,
        })
        limite = time.time() - 30 * 86400
        for id_, _ in self._ordenados(self.datos["habitos"]):
            if int(id_.split("-")[0]) / 1000 < limite:
                self._borrar("habitos", id_)
            else:
                break

    def habitos(self) -> list[dict]:
        return [h for _, h in self._ordenados(self.datos["habitos"])]

    # --------------------------------------------- finanzas, compras, contactos
    def agregar(self, coleccion: str, obj: dict) -> str:
        id_ = nuevo_id()
        self._poner(coleccion, id_, obj)
        return id_

    def lista(self, coleccion: str) -> list[tuple[str, dict]]:
        return self._ordenados(self.datos.get(coleccion) or {})

    def quitar(self, coleccion: str, id_: str) -> None:
        self._borrar(coleccion, id_)

    def poner_contacto(self, nombre: str, numero: str) -> None:
        clave = re.sub(r"[^a-z0-9áéíóúñü]", "", nombre.lower())
        self._poner("contactos", clave, {"nombre": nombre, "numero": numero})

    def contacto(self, nombre: str) -> dict | None:
        clave = re.sub(r"[^a-z0-9áéíóúñü]", "", nombre.lower())
        return (self.datos.get("contactos") or {}).get(clave)

    # -------------------------------------------------------------- seguridad
    def registrar_seguridad(self, texto: str, foto: str = "") -> None:
        self._poner("seguridad", nuevo_id(), {
            "texto": texto, "foto": foto, "fecha": time.strftime("%Y-%m-%d %H:%M"), "visto": False,
        })

    def seguridad_sin_ver(self) -> list[tuple[str, dict]]:
        return [(i, s) for i, s in self._ordenados(self.datos["seguridad"]) if not s.get("visto")]

    def marcar_seguridad_vista(self, id_: str) -> None:
        if id_ in self.datos["seguridad"]:
            self._poner("seguridad", id_, dict(self.datos["seguridad"][id_], visto=True))

    # ---------------------------------------------------------------- resumen
    def resumen_para_ia(self) -> str:
        """Texto con lo que Atlas sabe, para dárselo a la IA como contexto."""
        partes = []
        if self.proyecto:
            partes.append(f"Proyecto actual: {self.proyecto}.")
        notas = self.notas(limite=40)
        if notas:
            lineas = [
                f"- [{n.get('fecha', '')}{', ' + n['proyecto'] if n.get('proyecto') else ''}] {n.get('texto', '')}"
                for n in notas
            ]
            partes.append("Cosas que Jeremy te pidió recordar:\n" + "\n".join(lineas))
        pendientes = self.recordatorios_pendientes()
        if pendientes:
            lineas = [
                f"- {time.strftime('%d/%m %H:%M', time.localtime(r['cuando']))}: {r.get('texto', '')}"
                for r in pendientes
            ]
            partes.append("Recordatorios pendientes:\n" + "\n".join(lineas))
        return "\n\n".join(partes)


class _AlUsarla:
    """Crea la memoria recién cuando se usa (así no se conecta a internet al arrancar Ultron)."""
    _real: "Memoria | None" = None

    def __getattr__(self, nombre):
        if _AlUsarla._real is None:
            _AlUsarla._real = Memoria()
        else:
            _AlUsarla._real.sincronizar_si_toca()
        return getattr(_AlUsarla._real, nombre)


memoria = _AlUsarla()

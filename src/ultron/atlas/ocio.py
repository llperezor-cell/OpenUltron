"""Resumen de videos de YouTube y modos de la PC (traído de ATLAS)."""

from __future__ import annotations

import logging
import re
import subprocess
import sys
import time
import webbrowser
from urllib.parse import quote_plus

import httpx

from ultron.atlas import ia

logger = logging.getLogger(__name__)
_PATRON_YT = re.compile(r"(?:youtube\.com/(?:watch\?v=|shorts/|live/)|youtu\.be/)([\w-]{11})")


def primer_video(busqueda: str) -> str | None:
    """Enlace del primer video de YouTube para una búsqueda."""
    try:
        r = httpx.get("https://www.youtube.com/results?search_query=" + quote_plus(busqueda), timeout=15,
                      headers={"Accept-Language": "es-PE,es;q=0.9", "User-Agent": "Mozilla/5.0"})
        m = re.search(r'"videoId":"([\w-]{11})"', r.text)
        return f"https://www.youtube.com/watch?v={m.group(1)}" if m else None
    except httpx.HTTPError:
        return None


def resumir_video(video: str, pregunta: str = "") -> str:
    """video: enlace de YouTube o lo que hay que buscar. Gemini mira el video y lo resume."""
    m = _PATRON_YT.search(video or "")
    enlace = f"https://www.youtube.com/watch?v={m.group(1)}" if m else primer_video(video)
    if not enlace:
        return "No encontré ese video en YouTube."
    pedido = (f"Del video, responde a esto: {pregunta}. Si el video no lo trata, dilo." if pregunta else
              "Resume este video: de qué trata en una oración y luego las 3 a 5 ideas o datos más importantes, en "
              "prosa corta. Termina diciendo si vale la pena verlo completo.")
    texto = ia.ver_youtube(enlace, pedido)
    if texto:
        return texto
    return ("Para resumir videos necesito una clave de Gemini (gratis): agregue GEMINI_API_KEY en el archivo "
            "cloud-keys.env de la carpeta .openjarvis, o en el .env de Atlas.")


# ---------------------------------------------------------------------------
# Modos: con una frase prepara la PC
# ---------------------------------------------------------------------------
# acciones: ("abrir", programa o enlace), ("cerrar", proceso.exe), ("url", enlace)
MODOS: dict[str, list[tuple[str, str]]] = {
    "estudio": [("cerrar", "Discord.exe"), ("cerrar", "steam.exe"), ("abrir", "winword"),
                ("url", "https://www.youtube.com/results?search_query=lofi+para+estudiar")],
    "programación": [("abrir", "code"), ("url", "https://github.com")],
    "cine": [("url", "https://www.netflix.com")],
    "juego": [("abrir", "steam://open/main"), ("cerrar", "WINWORD.EXE")],
}
FRASES_MODO = {
    "estudio": "Modo estudio activado, señor. Cerré las distracciones y puse música para concentrarse.",
    "programación": "Modo programación listo. Visual Studio Code y GitHub abiertos.",
    "cine": "Modo cine. Disfrute la película, señor.",
    "juego": "Modo juego activado. Buena suerte, señor.",
}


def _sin_tildes(t: str) -> str:
    return t.lower().translate(str.maketrans("áéíóú", "aeiou"))


def activar_modo(nombre: str) -> str:
    clave = next((m for m in MODOS if _sin_tildes(m) == _sin_tildes(nombre).replace("modo ", "").strip()), None)
    if clave is None:
        return f"No conozco ese modo. Tengo: {', '.join(MODOS)}."
    for accion, valor in MODOS[clave]:
        try:
            if accion == "url" or valor.startswith(("http", "steam://")):
                webbrowser.open(valor)
            elif accion == "abrir" and sys.platform == "win32":
                subprocess.Popen(f'start "" {valor}', shell=True)
            elif accion == "cerrar" and sys.platform == "win32":
                subprocess.run(["taskkill", "/IM", valor, "/F"], capture_output=True)
            time.sleep(0.4)
        except Exception as exc:
            logger.warning("Modo %s: no pude %s %s: %s", clave, accion, valor, exc)
    return FRASES_MODO.get(clave, f"Modo {clave} activado.")

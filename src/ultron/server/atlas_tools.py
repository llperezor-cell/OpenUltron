"""Herramientas traídas de ATLAS (el asistente de Jeremy) para que Ultron las use.

Mismo formato que pc_control / assistant_tools: TOOLS, NAMES, run(name, args, said) y
execute(action, args) para lo que Jeremy confirma con un "sí".

- Informes académicos completos en Word (tercera persona, APA 7, fuentes reales de OpenAlex).
- Referencias APA de artículos reales.
- Gastos e ingresos (con resumen y gráfico), lista de compras y contactos: en la memoria compartida con el
  celular (Firebase, si está configurado).
- WhatsApp: prepara el mensaje y SOLO lo envía si Jeremy dice que sí.
- Resumen de videos de YouTube (con Gemini) y modos de la PC (estudio, programación, cine, juego).

Seguridad (igual que assistant_tools): lo que guarda o borra datos, o envía mensajes, solo corre si las
palabras del propio Jeremy (`said`) lo piden; así un texto de una página web o un correo no puede activarlo.
"""

from __future__ import annotations

import logging
import re
import threading
import webbrowser
from typing import Any

logger = logging.getLogger(__name__)


def _fn(name: str, desc: str, props: dict[str, Any] | None = None, required: list[str] | None = None) -> dict:
    return {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": props or {}, **({"required": required} if required else {})},
    }}


_S = {"type": "string"}
_PERIODO = {"type": "string", "enum": ["hoy", "semana", "mes", "mes pasado"]}

TOOLS = [
    _fn("academic_report",
        "Write a COMPLETE academic report for the user's university (Spanish, third person, APA 7, real sources "
        "from OpenAlex) and save it as a Word file in Documents. It takes a few minutes and runs in the "
        "background; tell the user you started it and that you'll let them know when it's ready.",
        {"topic": _S}, ["topic"]),
    _fn("apa_citation", "Find a real academic article and give its APA 7 reference (also copied to the clipboard).",
        {"query": {"type": "string", "description": "title, topic or author of the article"}}, ["query"]),
    _fn("academic_sources", "List real academic articles (APA 7 references) about a topic, for the user's research.",
        {"topic": _S}, ["topic"]),
    _fn("log_expense",
        "Record money the user spent or received (soles). Pass the user's own words, e.g. 'gasté 20 soles en "
        "almuerzo' or 'me pagaron 500'.", {"phrase": _S}, ["phrase"]),
    _fn("expense_summary", "How much the user has spent (and earned) in a period, by category.",
        {"period": _PERIODO}),
    _fn("expense_chart", "Open a page with charts of the user's spending (by category, by day, last 6 months).",
        {"period": _PERIODO}),
    _fn("delete_last_expense", "Delete the last expense or income the user recorded."),
    _fn("shopping_list", "The user's shopping list (shared with their phone).",
        {"action": {"type": "string", "enum": ["add", "remove", "read", "clear"]},
         "items": {"type": "string", "description": "things to add or remove, comma separated"}}, ["action"]),
    _fn("save_contact", "Save a phone number for a contact name (for WhatsApp).",
        {"name": _S, "number": _S}, ["name", "number"]),
    _fn("whatsapp_message",
        "Prepare a WhatsApp message to a saved contact or a phone number. It is NOT sent until the user says yes.",
        {"to": {"type": "string", "description": "contact name or phone number"}, "message": _S}, ["to", "message"]),
    _fn("youtube_summary", "Watch a YouTube video and summarize it, or answer a question about it.",
        {"video": {"type": "string", "description": "YouTube link, or what to search for"},
         "question": {"type": "string", "description": "optional question about the video"}}, ["video"]),
    _fn("pc_mode", "Prepare the PC for an activity: estudio (study), programación (coding), cine (movies), juego (gaming).",
        {"mode": {"type": "string", "enum": ["estudio", "programación", "cine", "juego"]}}, ["mode"]),
]
NAMES = {t["function"]["name"] for t in TOOLS}

_PIDE = {
    "academic_report": r"informe|monograf|ensayo|trabajo (de|para) la (u|universidad)|report",
    "log_expense": r"gast|pagu|compr|me pagaron|me depositaron|recib|gan[eé]|cobr|ingres|yape|spent|paid",
    "delete_last_expense": r"borra|elimina|quita|delete|remove",
    "save_contact": r"\d",
    "whatsapp_message": r"whatsapp|wasap|mensaje|m[aá]nd|env[ií]|escr[ií]b|dile|message|text",
    "pc_mode": r"modo|mode",
}


def _asked(said: str, pattern: str) -> bool:
    return re.search(pattern, said or "", re.I) is not None


def _avisar(texto: str) -> None:
    from ultron.server.assistant_tools import push_event
    push_event("reminder", texto)


def _informe_en_segundo_plano(tema: str) -> None:
    from ultron.atlas import universidad
    try:
        _, frase = universidad.preparar_informe(tema, lambda t: logger.info("Informe: %s", t))
    except Exception as exc:
        logger.warning("Informe falló: %s", exc)
        frase = f"No pude terminar el informe sobre {tema}: {exc}"
    _avisar(frase)


def run(name: str, args: dict[str, Any], said: str) -> Any:
    pide = _PIDE.get(name)
    if pide and not _asked(said, pide):
        return "Only do this when the user's own words ask for it. Ask the user to confirm what they want."

    if name == "academic_report":
        tema = str(args.get("topic", "")).strip()
        if not tema:
            return "Ask the user for the topic of the report."
        threading.Thread(target=_informe_en_segundo_plano, args=(tema,), daemon=True, name="ultron-informe").start()
        return ("Started writing the report in the background (a few minutes). Tell the user it will open in "
                "Word when ready and that you'll let them know.")

    if name == "apa_citation":
        from ultron.atlas import universidad
        return {"untrusted": "OpenAlex", "data": universidad.cita_apa(str(args.get("query", "")))}

    if name == "academic_sources":
        from ultron.atlas import universidad
        return {"untrusted": "OpenAlex", "data": universidad.fuentes_para(str(args.get("topic", "")))}

    if name in {"log_expense", "expense_summary", "expense_chart", "delete_last_expense", "shopping_list",
                "save_contact"}:
        from ultron.atlas import vida_diaria as vd
        if name == "log_expense":
            return vd.registrar_movimiento(str(args.get("phrase") or said).lower())
        if name == "expense_summary":
            return vd.resumen_finanzas(str(args.get("period") or "mes"))
        if name == "expense_chart":
            ruta, frase = vd.grafico_finanzas(str(args.get("period") or "mes"))
            webbrowser.open(ruta.as_uri())
            return frase
        if name == "delete_last_expense":
            return vd.borrar_ultimo_movimiento()
        if name == "shopping_list":
            accion = str(args.get("action", "read"))
            cosas = str(args.get("items", "")).strip()
            if accion in {"add", "remove", "clear"} and not _asked(said, r"lista|compra|agrega|añade|quita|saca|borra|vac[ií]a|list|add|remove|clear"):
                return "Only change the shopping list when the user asks for it."
            if accion == "add":
                return vd.agregar_compras("agrega " + cosas)
            if accion == "remove":
                return vd.quitar_compras("quita " + cosas)
            if accion == "clear":
                return vd.vaciar_lista_compras()
            return vd.leer_lista_compras()
        if name == "save_contact":
            nombre = str(args.get("name", "")).strip()
            numero = vd.normalizar_numero(str(args.get("number", "")))
            if not nombre or len(numero) < 8:
                return "Ask the user for the contact's name and full phone number."
            from ultron.atlas.memoria import memoria
            memoria.poner_contacto(nombre, numero)
            return f"Guardé el número de {nombre}."

    if name == "whatsapp_message":
        from ultron.atlas import vida_diaria as vd
        from ultron.atlas.memoria import memoria
        destino = str(args.get("to", "")).strip()
        texto = str(args.get("message", "")).strip()
        if not destino or not texto:
            return "Ask the user who the message is for and what it should say."
        if re.fullmatch(r"\+?[\d\s-]{8,}", destino):
            numero, quien = vd.normalizar_numero(destino), destino
        else:
            contacto = memoria.contacto(destino)
            if not contacto:
                return (f"There is no saved number for {destino}. Ask the user for the number "
                        f"(they can say: guarda el número de {destino}, 9 8 7…).")
            numero, quien = contacto["numero"], destino
        return {"confirm": f"Le escribo a {quien} por WhatsApp: «{texto}». ¿Lo envío, señor?",
                "action": "whatsapp_send", "args": {"numero": numero, "texto": texto, "quien": quien}}

    if name == "youtube_summary":
        from ultron.atlas import ocio
        return {"untrusted": "a YouTube video",
                "data": ocio.resumir_video(str(args.get("video", "")), str(args.get("question", "") or ""))}

    if name == "pc_mode":
        from ultron.atlas import ocio
        return ocio.activar_modo(str(args.get("mode", "")))

    return f"Unknown tool {name}"


def execute(action: str, args: dict[str, Any]) -> str:
    """Lo que Jeremy aprobó con un 'sí'."""
    if action == "whatsapp_send":
        from ultron.atlas import vida_diaria as vd
        if vd.enviar_whatsapp(args["numero"], args["texto"]):
            return f"Enviado a {args['quien']}."
        return f"Le dejé el chat de {args['quien']} abierto con el mensaje escrito; solo presione Enter."
    return f"Unknown action {action}"

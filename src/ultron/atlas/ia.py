"""
La IA para las funciones de Atlas dentro de Ultron.

- Si hay GEMINI_API_KEY (en ~/.openjarvis/cloud-keys.env o en el .env de ATLAS) usa Gemini: escribe mejor
  en español y además puede ver videos de YouTube.
- Si no, o si Gemini falla, usa el cerebro de Ultron (OmniRoute: NVIDIA / OpenRouter gratis).
"""

from __future__ import annotations

import json
import logging
import re
import time

import httpx

from ultron.atlas.memoria import leer_env

logger = logging.getLogger(__name__)

MODELO_GEMINI = "gemini-flash-latest"
URL_GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
_gemini_pausa = {"hasta": 0.0}


def _gemini(sistema: str, partes: list[dict], max_tokens: int, como_json: bool) -> str | None:
    clave = leer_env("GEMINI_API_KEY")
    if not clave or time.time() < _gemini_pausa["hasta"]:
        return None
    config = {"temperature": 0.6, "maxOutputTokens": min(16384, max(4096, max_tokens * 3)),
              "thinkingConfig": {"thinkingBudget": 512}}
    if como_json:
        config["responseMimeType"] = "application/json"
    cuerpo = {"system_instruction": {"parts": [{"text": sistema}]},
              "contents": [{"role": "user", "parts": partes}], "generationConfig": config}
    try:
        r = httpx.post(URL_GEMINI.format(modelo=MODELO_GEMINI), headers={"x-goog-api-key": clave},
                       json=cuerpo, timeout=240)
        if r.status_code == 400 and "thinking" in r.text.lower():
            cuerpo["generationConfig"].pop("thinkingConfig", None)
            r = httpx.post(URL_GEMINI.format(modelo=MODELO_GEMINI), headers={"x-goog-api-key": clave},
                           json=cuerpo, timeout=240)
        if r.status_code == 429:
            _gemini_pausa["hasta"] = time.time() + 60
            return None
        r.raise_for_status()
        trozos = r.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in trozos if not p.get("thought")).strip() or None
    except Exception as exc:
        logger.warning("Gemini falló: %s", exc)
        return None


def _ultron(sistema: str, pedido: str, max_tokens: int) -> str | None:
    """El cerebro de Ultron (OmniRoute, con el modelo local de respaldo)."""
    try:
        from ultron.server.ultron_brain import CLOUD_MODEL, OMNIROUTE
        r = httpx.post(f"{OMNIROUTE}/v1/chat/completions", timeout=180, json={
            "model": CLOUD_MODEL, "max_tokens": min(8000, max(1024, max_tokens)), "reasoning_effort": "none",
            "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": pedido}]})
        r.raise_for_status()
        return (r.json()["choices"][0]["message"].get("content") or "").strip() or None
    except Exception as exc:
        logger.warning("El cerebro de Ultron falló: %s", exc)
        return None


def preguntar(sistema: str, pedido: str, max_tokens: int = 2000) -> str | None:
    return _gemini(sistema, [{"text": pedido}], max_tokens, False) or _ultron(sistema, pedido, max_tokens)


def _json_de(texto: str | None):
    if not texto:
        return None
    texto = texto.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(texto)
    except ValueError:
        m = re.search(r"\{.*\}", texto, re.S)  # a veces la IA agrega texto alrededor del JSON
        if m:
            try:
                return json.loads(m.group())
            except ValueError:
                return None
    return None


def pedir_json(sistema: str, pedido: str, max_tokens: int = 3000):
    datos = _json_de(_gemini(sistema, [{"text": pedido}], max_tokens, True))
    if datos is None:
        datos = _json_de(_ultron(sistema + " Responde SOLO con JSON válido, sin texto alrededor.", pedido,
                                 max_tokens))
    return datos


def ver_youtube(enlace: str, pedido: str) -> str | None:
    """Gemini mira el video de YouTube (imagen y sonido). Solo con clave de Gemini."""
    return _gemini("Eres Ultron, asistente de Jeremy. Respondes en español, para leerse en voz alta, sin listas "
                   "ni símbolos.", [{"file_data": {"file_uri": enlace}}, {"text": pedido}], 2000, False)

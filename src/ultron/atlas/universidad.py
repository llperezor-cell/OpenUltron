"""
Universidad (traído de ATLAS):
- Informes: arma la estructura, busca fuentes académicas REALES (OpenAlex, gratis) y REDACTA el informe en
  tercera persona, citando en APA 7, en un Word en Documentos.
- Citas: busca un artículo y da su referencia en APA 7 (y la copia al portapapeles).
"""

import os
import re
import subprocess
import sys
import time
from pathlib import Path

import requests

from ultron.atlas import ia
from ultron.atlas.docx_simple import Documento
from ultron.atlas.memoria import memoria

DOCUMENTOS = Path.home() / "Documents"
PALABRAS_SECCION = 350  # palabras aproximadas por sección (súbelo para informes más largos)


# ---------------------------------------------------------------------------
# Fuentes y APA 7
# ---------------------------------------------------------------------------
def _nombre_apa(nombre: str) -> str:
    """'Juan Carlos Pérez García' -> 'Pérez García, J. C.'  (heurística; revísalo)."""
    partes = [p for p in re.split(r"\s+", nombre.strip()) if p]
    if len(partes) == 1:
        return partes[0]
    n_apellidos = 2 if len(partes) >= 4 else 1
    apellidos = " ".join(partes[-n_apellidos:])
    iniciales = " ".join(f"{p[0]}." for p in partes[:-n_apellidos] if p[0].isalpha())
    return f"{apellidos}, {iniciales}"


def referencia_apa(obra: dict) -> str:
    autores = [_nombre_apa(a["author"]["display_name"]) for a in obra.get("authorships", [])
               if a.get("author", {}).get("display_name")]
    if not autores:
        texto_autores = ""
    elif len(autores) == 1:
        texto_autores = autores[0]
    elif len(autores) <= 20:
        texto_autores = ", ".join(autores[:-1]) + ", & " + autores[-1]
    else:
        texto_autores = ", ".join(autores[:19]) + ", ... " + autores[-1]
    anio = obra.get("publication_year") or "s. f."
    titulo = (obra.get("display_name") or obra.get("title") or "").strip().rstrip(".")
    fuente = ((obra.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
    biblio = obra.get("biblio") or {}
    detalle = ""
    if fuente:
        detalle = f" {fuente}"
        if biblio.get("volume"):
            detalle += f", {biblio['volume']}"
            if biblio.get("issue"):
                detalle += f"({biblio['issue']})"
        if biblio.get("first_page"):
            detalle += f", {biblio['first_page']}" + (f"–{biblio['last_page']}" if biblio.get("last_page") else "")
        detalle += "."
    doi = obra.get("doi") or ""
    enlace = f" {doi}" if doi else ""
    inicio = f"{texto_autores} ({anio})." if texto_autores else f"{titulo}. ({anio})."
    cuerpo = f" {titulo}." if texto_autores else ""
    return f"{inicio}{cuerpo}{detalle}{enlace}".replace("..", ".")


def cita_en_texto(obra: dict) -> str:
    autores = [a["author"]["display_name"] for a in obra.get("authorships", [])
               if a.get("author", {}).get("display_name")]
    anio = obra.get("publication_year") or "s. f."
    if not autores:
        return f"({anio})"
    apellido = lambda n: _nombre_apa(n).split(",")[0]
    if len(autores) == 1:
        return f"({apellido(autores[0])}, {anio})"
    if len(autores) == 2:
        return f"({apellido(autores[0])} y {apellido(autores[1])}, {anio})"
    return f"({apellido(autores[0])} et al., {anio})"


def buscar_fuentes(consultas: list[str], cantidad: int = 8, desde: int = 2015) -> list[dict]:
    """Busca artículos reales con DOI en OpenAlex."""
    vistas, obras = set(), []
    for consulta in consultas:
        try:
            r = requests.get("https://api.openalex.org/works", params={
                "search": consulta, "per-page": 6,
                "filter": f"has_doi:true,from_publication_date:{desde}-01-01,type:article",
                "mailto": "ultron@example.com",
            }, timeout=15)
            r.raise_for_status()
            resultados = r.json().get("results", [])
        except (requests.RequestException, ValueError):
            continue
        for obra in resultados:
            if obra.get("doi") and obra["doi"] not in vistas:
                vistas.add(obra["doi"])
                obras.append(obra)
        if len(obras) >= cantidad:
            break
    return obras[:cantidad]


def copiar_al_portapapeles(texto: str) -> bool:
    if sys.platform != "win32":
        return False
    try:
        subprocess.run("clip", input=texto.encode("utf-16-le"), check=True)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def _abrir(ruta: Path) -> None:
    try:
        if sys.platform == "win32":
            os.startfile(str(ruta))  # type: ignore[attr-defined]
    except OSError:
        pass


def guardar_docx(documento, ruta: Path) -> Path:
    """Guarda el Word; si ese archivo está abierto en Word, lo guarda con otro nombre en vez de fallar."""
    try:
        documento.guardar(ruta)
        return ruta
    except PermissionError:
        otra = ruta.with_name(f"{ruta.stem} ({time.strftime('%H.%M.%S')}){ruta.suffix}")
        documento.guardar(otra)
        return otra


def _nombre_archivo(texto: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "", texto).strip()[:80] or "Informe"


def resumen_obra(obra: dict, maximo: int = 900) -> str:
    """Reconstruye el resumen (abstract) que OpenAlex guarda como índice de palabras."""
    indice = obra.get("abstract_inverted_index") or {}
    if not indice:
        return ""
    posiciones = [(pos, palabra) for palabra, lista in indice.items() for pos in lista]
    texto = " ".join(palabra for _, palabra in sorted(posiciones))
    return texto[:maximo]


def _redactar_seccion(tema: str, titulo_informe: str, seccion: dict, otras: list[str],
                      fuentes_texto: str, palabras: int) -> dict | None:
    sistema = (
        "Eres un redactor académico de una universidad peruana. Escribes SIEMPRE en TERCERA PERSONA "
        "(impersonal: 'se analiza', 'el presente informe', 'los autores señalan'), nunca en primera persona. "
        "Estilo formal, claro, con párrafos bien desarrollados. Para respaldar ideas, cita SOLO las fuentes de "
        "la lista, en formato APA 7 dentro del texto, copiando exactamente la cita que se te da, por ejemplo "
        "(Pérez y Gómez, 2021). No inventes autores, cifras ni estudios: si un dato no está en las fuentes, "
        "redáctalo de forma general sin cita.")
    subsecciones = seccion.get("subsecciones") or []
    pedido = (
        f"Informe: «{titulo_informe}» (tema: {tema}).\n"
        f"Redacta la sección «{seccion.get('titulo', '')}». Qué debe contener: {seccion.get('indicaciones', '')}\n"
        + (f"Desarrolla también estas subsecciones: {', '.join(subsecciones)}.\n" if subsecciones else "")
        + f"Otras secciones del informe (no repitas su contenido): {', '.join(otras)}.\n"
        f"Extensión total aproximada: {palabras} palabras.\n\nFUENTES DISPONIBLES:\n{fuentes_texto}\n\n"
        'Devuelve JSON: {"parrafos": ["párrafo introductorio de la sección", "..."], '
        '"subsecciones": [{"titulo": "...", "parrafos": ["...", "..."]}]}')
    datos = ia.pedir_json(sistema, pedido, 6000)
    return datos if isinstance(datos, dict) and (datos.get("parrafos") or datos.get("subsecciones")) else None


def preparar_informe(tema: str, avisar=lambda texto: None) -> tuple[Path | None, str]:
    """
    Crea un Word con el informe REDACTADO en tercera persona, citando fuentes reales en APA 7.
    avisar(texto) recibe el avance. Devuelve (ruta, frase final para decir).
    """
    avisar(f"Preparando el informe sobre {tema}: estructura y fuentes académicas.")
    plan = ia.pedir_json(
        "Eres un asesor de informes académicos de una universidad peruana. Todo lo redactas en "
        "TERCERA PERSONA (impersonal: 'se analiza', 'el presente informe'), nunca en primera persona.",
        f"Tema del informe: {tema}.\nDevuelve JSON con: "
        '{"titulo": "...", "secciones": [{"titulo": "...", "indicaciones": "qué debe contener", '
        '"subsecciones": ["..."]}], '
        '"busquedas": ["3 a 5 búsquedas cortas en inglés y español para encontrar artículos científicos"]}. '
        "Incluye Introducción (con realidad problemática y objetivos), Marco teórico o Desarrollo (con sus "
        "subsecciones), Conclusiones y Recomendaciones; no incluyas Referencias, se agregan aparte.", 3000)
    if not isinstance(plan, dict) or not plan.get("secciones"):
        return None, "No pude armar la estructura del informe ahora. Inténtelo en un momento, señor."
    titulo = plan.get("titulo", tema)
    fuentes = buscar_fuentes(plan.get("busquedas") or [tema], cantidad=10)
    fuentes_texto = "\n".join(
        f"- Cita: {cita_en_texto(o)} | Título: {o.get('display_name', '')} | Resumen: {resumen_obra(o) or 'sin resumen'}"
        for o in fuentes) or "(no se encontraron fuentes: redacta sin citas)"

    documento = Documento()
    documento.titulo(titulo)
    nombres = [sec.get("titulo", "") for sec in plan["secciones"]]
    texto_completo = ""
    vacias = 0
    for n, seccion in enumerate(plan["secciones"], 1):
        avisar(f"Redactando {seccion.get('titulo', 'la sección')}, {n} de {len(plan['secciones'])}.")
        contenido = _redactar_seccion(tema, titulo, seccion, [x for x in nombres if x != seccion.get("titulo")],
                                      fuentes_texto, PALABRAS_SECCION)
        documento.encabezado(seccion.get("titulo", ""), 1)
        if not contenido:
            vacias += 1
            documento.parrafo("(No se pudo redactar esta sección; pídaselo de nuevo a Ultron más tarde.) "
                              + seccion.get("indicaciones", ""), cursiva=True)
            continue
        for texto in contenido.get("parrafos", []):
            documento.parrafo(texto)
            texto_completo += texto
        for sub in contenido.get("subsecciones", []):
            documento.encabezado(sub.get("titulo", ""), 2)
            for texto in sub.get("parrafos", []):
                documento.parrafo(texto)
                texto_completo += texto

    documento.salto_de_pagina()
    documento.encabezado("Referencias", 1)
    citadas = [o for o in fuentes if cita_en_texto(o).strip("()").split(",")[0] in texto_completo]
    lista = citadas or fuentes
    if lista:
        for obra in sorted(lista, key=lambda o: referencia_apa(o).lower()):
            documento.referencia(referencia_apa(obra))
        documento.parrafo("Nota de Ultron: las fuentes son artículos reales (OpenAlex). Revisa cada artículo, que "
                          "los datos citados coincidan y que los nombres de los autores estén bien escritos antes "
                          "de entregar. Borra esta nota.", sangria=False, cursiva=True)
    else:
        documento.parrafo("No encontré fuentes ahora (¿sin internet?). Vuelve a pedírmelo más tarde.")

    DOCUMENTOS.mkdir(parents=True, exist_ok=True)
    ruta = guardar_docx(documento, DOCUMENTOS / f"Informe - {_nombre_archivo(titulo)}.docx")
    _abrir(ruta)
    try:
        memoria.recordar(f"Redacté el informe '{titulo}' con {len(lista)} fuentes en APA")
    except Exception:
        pass
    total = len(texto_completo.split())
    aviso = f" {vacias} secciones no se pudieron redactar; pídamelo de nuevo en un rato." if vacias else ""
    return ruta, (f"Listo, señor. Le dejé en Documentos el informe «{titulo}», redactado en tercera persona, con "
                  f"unas {total} palabras y {len(lista)} fuentes reales citadas en APA.{aviso} Revíselo y "
                  "ajústelo con sus propias palabras antes de entregarlo.")


def cita_apa(busqueda: str) -> str:
    fuentes = buscar_fuentes([busqueda], cantidad=1, desde=1900)
    if not fuentes:
        return "No encontré ese artículo."
    referencia = referencia_apa(fuentes[0])
    copiada = copiar_al_portapapeles(referencia)
    return (f"Encontré: {fuentes[0].get('display_name', '')}. Referencia APA: {referencia}"
            + (" (La copié al portapapeles: péguela con Control V.)" if copiada else ""))


def fuentes_para(tema: str, cantidad: int = 6) -> list[str]:
    """Referencias APA de artículos reales sobre un tema."""
    return [referencia_apa(o) for o in buscar_fuentes([tema], cantidad=cantidad)]

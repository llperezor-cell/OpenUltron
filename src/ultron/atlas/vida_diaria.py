"""
Vida diaria (traído de ATLAS): gastos e ingresos con gráfico, lista de compras, contactos y WhatsApp.
Se guarda en la memoria compartida con el celular (ver memoria.py).
"""

import datetime
import os
import re
import sys
import time
import urllib.parse
import webbrowser
from pathlib import Path

import requests

from ultron.atlas.memoria import memoria

WHATSAPP_ESPERA_SEG = 6  # lo que espera a que abra el chat antes de enviar

# ---------------------------------------------------------------------------
# Números dichos con palabras ("veinte", "ciento cincuenta y cinco")
# ---------------------------------------------------------------------------
UNIDADES = {"cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
            "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14,
            "quince": 15, "dieciséis": 16, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19,
            "veinte": 20, "veintiuno": 21, "veintidós": 22, "veintidos": 22, "veintitrés": 23, "veintitres": 23,
            "veinticuatro": 24, "veinticinco": 25, "veintiséis": 26, "veintiseis": 26, "veintisiete": 27,
            "veintiocho": 28, "veintinueve": 29, "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60,
            "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100, "doscientos": 200,
            "trescientos": 300, "cuatrocientos": 400, "quinientos": 500, "seiscientos": 600,
            "setecientos": 700, "ochocientos": 800, "novecientos": 900, "medio": 0.5}


def numero_en(texto: str) -> float | None:
    """Primer monto del texto: '20', '15.50', '15,50', 'veinte', 'ciento cincuenta y cinco', 'mil'."""
    m = re.search(r"\d+(?:[.,]\d{1,2})?", texto)
    if m:
        return float(m.group().replace(",", "."))
    total, actual, encontrado = 0.0, 0.0, False
    for palabra in re.findall(r"\w+", texto.lower()):
        if palabra in UNIDADES:
            actual += UNIDADES[palabra]
            encontrado = True
        elif palabra == "mil" and (encontrado or True):
            total += (actual or 1) * 1000
            actual, encontrado = 0, True
        elif palabra == "y" and encontrado:
            continue
        elif encontrado:
            break
    return total + actual if encontrado else None


# ---------------------------------------------------------------------------
# Finanzas
# ---------------------------------------------------------------------------
CATEGORIAS = {
    "comida": ["almuerzo", "desayuno", "cena", "comida", "menú", "menu", "pollo", "snack", "café", "cafe",
               "galletas", "gaseosa", "pizza", "hamburguesa", "mercado", "lonche", "postre", "chifa"],
    "transporte": ["pasaje", "pasajes", "taxi", "uber", "didi", "indrive", "bus", "micro", "combi", "metropolitano",
                   "gasolina", "moto", "colectivo", "tren"],
    "universidad": ["pensión", "pension", "libro", "copias", "impresiones", "matrícula", "matricula", "útiles",
                    "utiles", "universidad", "curso"],
    "servicios": ["internet", "luz", "agua", "celular", "recarga", "plan", "teléfono", "telefono", "alquiler",
                  "cuarto", "gas"],
    "entretenimiento": ["cine", "juego", "juegos", "steam", "netflix", "spotify", "salida", "fiesta", "concierto",
                        "mod", "playstation", "xbox", "serie"],
    "compras": ["ropa", "zapatillas", "polo", "pantalón", "pantalon", "audífonos", "audifonos", "regalo"],
    "salud": ["farmacia", "medicina", "pastillas", "doctor", "consulta"],
}


def _categoria(descripcion: str) -> str:
    d = descripcion.lower()
    for categoria, palabras in CATEGORIAS.items():
        if any(re.search(rf"\b{re.escape(p)}\b", d) for p in palabras):
            return categoria
    return "otros"


def es_ingreso(orden: str) -> bool:
    return bool(re.search(r"\b(me pagaron|me depositaron|recib[ií]|gan[eé]|cobr[eé]|ingres[eé]|me dieron|me yapearon)\b",
                          orden))


def registrar_movimiento(orden: str) -> str:
    monto = numero_en(orden)
    if monto is None:
        return "No entendí el monto. Dígame, por ejemplo: gasté 20 soles en almuerzo."
    ingreso = es_ingreso(orden)
    m = re.search(r"\b(?:en|de|por|para)\s+(?:el\s+|la\s+|los\s+|las\s+|un\s+|una\s+)?(.+)$", orden)
    descripcion = m.group(1).strip(" ,.") if m else ("ingreso" if ingreso else "gasto")
    descripcion = re.sub(r"^\d+(?:[.,]\d+)?\s*(soles|sol|s/)?\s*", "", descripcion).strip() or descripcion
    categoria = "ingreso" if ingreso else _categoria(descripcion)
    memoria.agregar("finanzas", {
        "tipo": "ingreso" if ingreso else "gasto", "monto": round(monto, 2), "descripcion": descripcion,
        "categoria": categoria, "fecha": time.strftime("%Y-%m-%d"),
    })
    monto_txt = f"{monto:g} soles"
    if ingreso:
        return f"Anotado: ingreso de {monto_txt}."
    gastado_mes = sum(f["monto"] for _, f in memoria.lista("finanzas")
                      if f["tipo"] == "gasto" and f["fecha"][:7] == time.strftime("%Y-%m"))
    return f"Anotado: {monto_txt} en {descripcion}, categoría {categoria}. Este mes lleva {gastado_mes:g} soles gastados."


def resumen_finanzas(orden: str) -> str:
    hoy = datetime.date.today()
    if "hoy" in orden:
        desde, periodo = hoy, "hoy"
    elif "semana" in orden:
        desde, periodo = hoy - datetime.timedelta(days=hoy.weekday()), "esta semana"
    elif "mes pasado" in orden:
        primero = hoy.replace(day=1)
        desde = (primero - datetime.timedelta(days=1)).replace(day=1)
        hoy, periodo = primero - datetime.timedelta(days=1), "el mes pasado"
    else:
        desde, periodo = hoy.replace(day=1), "este mes"
    movimientos = [f for _, f in memoria.lista("finanzas")
                   if desde.isoformat() <= f["fecha"] <= hoy.isoformat()]
    gastos = [f for f in movimientos if f["tipo"] == "gasto"]
    ingresos = sum(f["monto"] for f in movimientos if f["tipo"] == "ingreso")
    total = sum(f["monto"] for f in gastos)
    if not movimientos:
        return f"No tiene gastos anotados {periodo}."
    por_categoria: dict[str, float] = {}
    for f in gastos:
        por_categoria[f["categoria"]] = por_categoria.get(f["categoria"], 0) + f["monto"]
    top = sorted(por_categoria.items(), key=lambda par: -par[1])[:3]
    texto = f"{periodo.capitalize()} gastó {total:g} soles"
    if top:
        texto += ", sobre todo en " + ", ".join(f"{c} ({m:g})" for c, m in top)
    texto += "."
    if ingresos:
        texto += f" Ingresó {ingresos:g} soles, así que le quedan {ingresos - total:g}."
    return texto


def borrar_ultimo_movimiento() -> str:
    lista = memoria.lista("finanzas")
    if not lista:
        return "No hay movimientos para borrar."
    id_, f = lista[-1]
    memoria.quitar("finanzas", id_)
    return f"Borré el último: {f['monto']:g} soles en {f['descripcion']}."


# ---------------------------------------------------------------------------
# Lista de compras
# ---------------------------------------------------------------------------
def _cosas(texto: str) -> list[str]:
    texto = re.sub(r"\b(a|de|en)\s+la\s+lista(\s+de\s+compras)?\b.*$", "", texto)
    partes = re.split(r",|\s+y\s+", texto)
    return [p.strip(" .") for p in partes if p.strip(" .")]


def agregar_compras(orden: str) -> str:
    texto = re.sub(r"^.*?\b(agrega|añade|anade|pon|apunta)\s+", "", orden)
    cosas = _cosas(texto)
    if not cosas:
        return "¿Qué agrego a la lista de compras?"
    for cosa in cosas:
        memoria.agregar("compras", {"cosa": cosa, "fecha": time.strftime("%Y-%m-%d")})
    return f"Agregué {', '.join(cosas)} a la lista de compras."


def quitar_compras(orden: str) -> str:
    texto = re.sub(r"^.*?\b(quita|saca|elimina|borra)\s+", "", orden)
    cosas = _cosas(texto)
    quitadas = []
    for id_, item in memoria.lista("compras"):
        if any(c.lower() in item["cosa"].lower() for c in cosas):
            memoria.quitar("compras", id_)
            quitadas.append(item["cosa"])
    return f"Quité {', '.join(quitadas)} de la lista." if quitadas else "No encontré eso en la lista."


def texto_lista_compras() -> str:
    cosas = [item["cosa"] for _, item in memoria.lista("compras")]
    return "\n".join(f"• {c}" for c in cosas)


def leer_lista_compras() -> str:
    cosas = [item["cosa"] for _, item in memoria.lista("compras")]
    if not cosas:
        return "La lista de compras está vacía."
    return f"En la lista hay {len(cosas)} cosa{'s' if len(cosas) > 1 else ''}: " + ", ".join(cosas) + "."


def vaciar_lista_compras() -> str:
    for id_, _ in memoria.lista("compras"):
        memoria.quitar("compras", id_)
    return "Listo, vacié la lista de compras."


# ---------------------------------------------------------------------------
# WhatsApp (desde WhatsApp de escritorio)
# ---------------------------------------------------------------------------
def normalizar_numero(numero: str) -> str:
    solo = re.sub(r"\D", "", numero)
    if len(solo) == 9 and solo.startswith("9"):  # celular peruano sin código
        solo = "51" + solo
    return solo


def guardar_contacto(orden: str) -> str:
    m = re.search(r"n[uú]mero de\s+(.+?)\s+(?:es\s+)?((?:\+?\d[\d\s-]{7,}))", orden)
    if not m:
        return "Dígame, por ejemplo: guarda el número de Nicole, nueve ocho siete seis cinco cuatro tres dos uno."
    nombre, numero = m.group(1).strip(" ,."), normalizar_numero(m.group(2))
    memoria.poner_contacto(nombre, numero)
    return f"Guardé el número de {nombre}."


def entender_mensaje(orden: str) -> tuple[str | None, str]:
    """'mándale a Nicole: hola, qué haces' -> ('nicole', 'hola, qué haces')."""
    m = re.search(r"(?:m[aá]ndale|env[ií]ale|escr[ií]bele|resp[oó]ndele|dile)\s+(?:un mensaje\s+)?(?:a\s+)?"
                  r"([a-záéíóúñ]+(?:\s+[a-záéíóúñ]+)?)\s*(?::|,|\s+que\s+diga|\s+que|\s+diciendo)\s*(.+)$", orden)
    if not m:
        return None, ""
    nombre = m.group(1).strip()
    texto = m.group(2).strip()
    texto = texto[0].upper() + texto[1:] if texto else texto
    return nombre, texto


def abrir_chat(numero: str, texto: str) -> None:
    enlace = f"whatsapp://send?phone={numero}&text={urllib.parse.quote(texto)}"
    if sys.platform == "win32":
        try:
            os.startfile(enlace)  # type: ignore[attr-defined]
            return
        except OSError:
            pass
    webbrowser.open(f"https://web.whatsapp.com/send?phone={numero}&text={urllib.parse.quote(texto)}")


def enviar_whatsapp(numero: str, texto: str) -> bool:
    """Abre el chat con el texto escrito y pulsa Enter. Devuelve False si no pudo."""
    abrir_chat(numero, texto)
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        time.sleep(WHATSAPP_ESPERA_SEG)
        teclado = ctypes.windll.user32
        teclado.keybd_event(0x0D, 0, 0, 0)      # Enter
        teclado.keybd_event(0x0D, 0, 0x0002, 0)  # soltar Enter
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Gráfico de gastos (página que se abre en el navegador; sin internet ni librerías)
# ---------------------------------------------------------------------------
COLORES_CATEGORIA = {
    "comida": "#ef4444", "transporte": "#f59e0b", "universidad": "#3b82f6", "servicios": "#14b8a6",
    "entretenimiento": "#a855f7", "compras": "#ec4899", "salud": "#22c55e", "otros": "#94a3b8",
}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]


def _rango(orden: str) -> tuple[datetime.date, datetime.date, str]:
    hoy = datetime.date.today()
    if "mes pasado" in orden:
        fin = hoy.replace(day=1) - datetime.timedelta(days=1)
        return fin.replace(day=1), fin, f"{MESES[fin.month - 1]} {fin.year}"
    if "semana" in orden:
        return hoy - datetime.timedelta(days=hoy.weekday()), hoy, "esta semana"
    return hoy.replace(day=1), hoy, f"{MESES[hoy.month - 1]} {hoy.year}"


def _dona(partes: list[tuple[str, float]], total: float) -> str:
    import math
    if total <= 0:
        return ""
    cx = cy = 110
    r, grosor = 80, 34
    svg, angulo = [], -math.pi / 2
    for nombre, monto in partes:
        frac = monto / total
        if frac >= 0.999:
            svg.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{COLORES_CATEGORIA.get(nombre, "#94a3b8")}" '
                       f'stroke-width="{grosor}"/>')
            break
        a2 = angulo + frac * 2 * math.pi
        x1, y1 = cx + r * math.cos(angulo), cy + r * math.sin(angulo)
        x2, y2 = cx + r * math.cos(a2), cy + r * math.sin(a2)
        grande = 1 if frac > 0.5 else 0
        svg.append(f'<path d="M{x1:.1f},{y1:.1f} A{r},{r} 0 {grande} 1 {x2:.1f},{y2:.1f}" fill="none" '
                   f'stroke="{COLORES_CATEGORIA.get(nombre, "#94a3b8")}" stroke-width="{grosor}"><title>{nombre}: '
                   f'S/ {monto:.2f}</title></path>')
        angulo = a2
    svg.append(f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" class="grande">S/ {total:,.2f}</text>'
               f'<text x="{cx}" y="{cy + 18}" text-anchor="middle" class="tenue">gastado</text>')
    return f'<svg viewBox="0 0 220 220" class="dona">{"".join(svg)}</svg>'


def _barras(etiquetas: list[str], valores: list[float], alto: int = 180, color: str = "#ef4444",
            resaltar: int | None = None) -> str:
    n = max(1, len(valores))
    ancho_barra = 600 / n
    maximo = max(valores) if valores and max(valores) > 0 else 1
    partes = []
    for i, (et, v) in enumerate(zip(etiquetas, valores)):
        h = (v / maximo) * (alto - 30)
        x = i * ancho_barra + ancho_barra * 0.15
        y = alto - 20 - h
        opacidad = "1" if resaltar is None or i == resaltar else "0.55"
        partes.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{ancho_barra * 0.7:.1f}" height="{h:.1f}" rx="3" '
                      f'fill="{color}" opacity="{opacidad}"><title>{et}: S/ {v:.2f}</title></rect>')
        if n <= 12 or i % max(1, n // 10) == 0:
            partes.append(f'<text x="{x + ancho_barra * 0.35:.1f}" y="{alto - 5}" text-anchor="middle" '
                          f'class="eje">{et}</text>')
    return f'<svg viewBox="0 0 600 {alto}" class="barras">{"".join(partes)}</svg>'


def grafico_finanzas(orden: str = "") -> tuple[Path, str]:
    """Arma la página con los gráficos de gastos. Devuelve (ruta del archivo, frase corta para decir)."""
    import html
    desde, hasta, nombre_periodo = _rango(orden)
    todos = [f for _, f in memoria.lista("finanzas")]
    del_periodo = [f for f in todos if desde.isoformat() <= f["fecha"] <= hasta.isoformat()]
    gastos = [f for f in del_periodo if f["tipo"] == "gasto"]
    ingresos = sum(f["monto"] for f in del_periodo if f["tipo"] == "ingreso")
    total = sum(f["monto"] for f in gastos)

    por_cat: dict[str, float] = {}
    for f in gastos:
        por_cat[f["categoria"]] = por_cat.get(f["categoria"], 0) + f["monto"]
    cats = sorted(por_cat.items(), key=lambda p: -p[1])

    dias = (hasta - desde).days + 1
    por_dia = [0.0] * dias
    for f in gastos:
        por_dia[(datetime.date.fromisoformat(f["fecha"]) - desde).days] += f["monto"]
    etiquetas_dia = [str((desde + datetime.timedelta(days=i)).day) for i in range(dias)]

    # últimos 6 meses
    hoy = datetime.date.today()
    meses_et, meses_val = [], []
    for k in range(5, -1, -1):
        y, m = hoy.year, hoy.month - k
        while m <= 0:
            m += 12
            y -= 1
        clave = f"{y:04d}-{m:02d}"
        meses_et.append(MESES[m - 1][:3])
        meses_val.append(sum(f["monto"] for f in todos if f["tipo"] == "gasto" and f["fecha"][:7] == clave))

    leyenda = "".join(
        f'<li><span class="punto" style="background:{COLORES_CATEGORIA.get(c, "#94a3b8")}"></span>'
        f'<span class="nom">{html.escape(c)}</span><span class="val">S/ {m:,.2f}</span>'
        f'<span class="pct">{m / total * 100:.0f}%</span></li>' for c, m in cats) if total else ""
    filas = "".join(
        f'<tr><td>{f["fecha"][8:]}/{f["fecha"][5:7]}</td><td>{html.escape(f["descripcion"])}</td>'
        f'<td>{html.escape(f["categoria"])}</td><td class="{"mas" if f["tipo"] == "ingreso" else ""}">'
        f'{"+" if f["tipo"] == "ingreso" else ""}S/ {f["monto"]:,.2f}</td></tr>'
        for f in sorted(del_periodo, key=lambda f: f["fecha"], reverse=True))
    promedio = total / max(1, (min(hasta, hoy) - desde).days + 1)
    resumen = [f"<div><b>S/ {total:,.2f}</b><span>gastado</span></div>",
               f"<div><b>S/ {promedio:,.2f}</b><span>promedio por día</span></div>"]
    if ingresos:
        resumen.append(f"<div><b>S/ {ingresos - total:,.2f}</b><span>le queda (ingresó S/ {ingresos:,.2f})</span></div>")

    pagina = f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Gastos {html.escape(nombre_periodo)}</title>
<style>
body{{margin:0;background:#111014;color:#eee;font:15px/1.45 'Segoe UI',system-ui,sans-serif}}
main{{max-width:900px;margin:auto;padding:24px 16px}}
h1{{font-size:26px;margin:0 0 4px}} h2{{font-size:17px;margin:28px 0 10px;color:#f87171}}
.tenue{{fill:#999;color:#999;font-size:13px}} .grande{{fill:#fff;font-size:20px;font-weight:600}}
.tarjetas{{display:flex;gap:12px;flex-wrap:wrap;margin-top:16px}}
.tarjetas div{{flex:1;min-width:150px;background:#1c1a20;border:1px solid #2c2930;border-radius:10px;padding:12px 14px}}
.tarjetas b{{display:block;font-size:22px}} .tarjetas span{{color:#aaa;font-size:13px}}
.fila{{display:flex;gap:24px;align-items:center;flex-wrap:wrap}} .dona{{width:220px;flex:none}}
ul{{list-style:none;padding:0;margin:0;flex:1;min-width:220px}}
li{{display:flex;gap:10px;align-items:center;padding:6px 0;border-bottom:1px solid #222}}
.punto{{width:12px;height:12px;border-radius:3px}} .nom{{flex:1;text-transform:capitalize}} .pct{{color:#999;width:42px;text-align:right}}
.barras{{width:100%;height:auto;background:#1c1a20;border-radius:10px}} .eje{{fill:#888;font-size:11px}}
table{{width:100%;border-collapse:collapse}} td{{padding:7px 6px;border-bottom:1px solid #222}} td:last-child{{text-align:right}}
.mas{{color:#4ade80}}
</style></head><body><main>
<h1>Gastos de {html.escape(nombre_periodo)}</h1><div class="tenue">Hecho por Ultron · {time.strftime('%d/%m/%Y %H:%M')}</div>
<div class="tarjetas">{''.join(resumen)}</div>
{'<h2>En qué se fue</h2><div class="fila">' + _dona(cats, total) + '<ul>' + leyenda + '</ul></div>' if total else '<p>No hay gastos anotados en este periodo.</p>'}
<h2>Día por día</h2>{_barras(etiquetas_dia, por_dia)}
<h2>Últimos 6 meses</h2>{_barras(meses_et, meses_val, 160, "#f87171", resaltar=5)}
<h2>Movimientos</h2><table>{filas or '<tr><td>Sin movimientos.</td></tr>'}</table>
</main></body></html>"""
    carpeta = Path.home() / "Documents"
    if not carpeta.exists():
        carpeta = Path.home()
    ruta = carpeta / "Ultron gastos.html"
    ruta.write_text(pagina, encoding="utf-8")
    if total:
        mayor = cats[0]
        frase = (f"Le abrí el gráfico de {nombre_periodo}: gastó {total:g} soles, "
                 f"la mayor parte en {mayor[0]}, con {mayor[1]:g} soles.")
    else:
        frase = f"Le abrí el gráfico, pero no hay gastos anotados en {nombre_periodo}."
    return ruta, frase

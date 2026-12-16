"""
Escribe documentos de Word (.docx) sin librerías extra (un .docx es un zip con XML).

Lo justo para los informes en APA 7: Times New Roman 12, doble espacio, título, títulos de nivel 1 y 2,
párrafos con sangría de primera línea, sangría francesa para las referencias, cursiva y salto de página.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

_TIPOS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""

_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

_DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'

# APA 7: Times New Roman 12, doble espacio (line=480), títulos en negrita
_ESTILOS = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles {_W}>
<w:docDefaults>
 <w:rPrDefault><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman" w:eastAsia="Times New Roman"/>
  <w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:val="es-PE"/></w:rPr></w:rPrDefault>
 <w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="480" w:lineRule="auto"/></w:pPr></w:pPrDefault>
</w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/>
 <w:pPr><w:jc w:val="center"/><w:spacing w:after="240"/></w:pPr><w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>
 <w:pPr><w:keepNext/><w:jc w:val="center"/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/>
 <w:pPr><w:keepNext/><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/></w:rPr></w:style>
</w:styles>"""


def _run(texto: str, cursiva: bool = False) -> str:
    props = "<w:rPr><w:i/></w:rPr>" if cursiva else ""
    return f'<w:r>{props}<w:t xml:space="preserve">{escape(texto)}</w:t></w:r>'


class Documento:
    def __init__(self) -> None:
        self._cuerpo: list[str] = []

    def titulo(self, texto: str) -> None:
        self._cuerpo.append(f'<w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr>{_run(texto)}</w:p>')

    def encabezado(self, texto: str, nivel: int = 1) -> None:
        estilo = "Heading1" if nivel <= 1 else "Heading2"
        self._cuerpo.append(f'<w:p><w:pPr><w:pStyle w:val="{estilo}"/></w:pPr>{_run(texto)}</w:p>')

    def parrafo(self, texto: str, sangria: bool = True, cursiva: bool = False) -> None:
        """Párrafo normal (APA: sangría de 0.5 pulgadas = 720 en la primera línea)."""
        ppr = '<w:pPr><w:ind w:firstLine="720"/></w:pPr>' if sangria else ""
        self._cuerpo.append(f"<w:p>{ppr}{_run(texto.strip(), cursiva)}</w:p>")

    def referencia(self, texto: str) -> None:
        """Referencia con sangría francesa (APA)."""
        self._cuerpo.append(f'<w:p><w:pPr><w:ind w:left="720" w:hanging="720"/></w:pPr>{_run(texto)}</w:p>')

    def salto_de_pagina(self) -> None:
        self._cuerpo.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

    def guardar(self, ruta: Path) -> None:
        documento = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document {_W}><w:body>'
                     + "".join(self._cuerpo)
                     + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'  # A4
                       '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" '
                       'w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>')
        with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", _TIPOS)
            z.writestr("_rels/.rels", _RELS)
            z.writestr("word/_rels/document.xml.rels", _DOC_RELS)
            z.writestr("word/document.xml", documento)
            z.writestr("word/styles.xml", _ESTILOS)

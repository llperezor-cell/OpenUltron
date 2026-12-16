# Ultron en español (copia de Jeremy)

Esta copia (fork) de OpenUltron está cambiada para usarse en español:

- **Escucha en español**: Whisper multilingüe (`tiny` para detectar "Ultron", `small` para entender la orden;
  la primera vez descarga unos 460 MB). Para que sea más rápido, aunque entienda un poco peor, pon
  `ULTRON_DESKTOP_STT=base` en `%USERPROFILE%\.openjarvis\cloud-keys.env`.
- **Responde en español** y trata al usuario de "señor".
- **Habla en español** con la voz `es-MX-JorgeNeural` (cámbiala con `ULTRON_VOICE=` en `cloud-keys.env`,
  por ejemplo `es-ES-AlvaroNeural` o `es-PE-AlexNeural`).
- En la ventana (HUD), el idioma **Español** viene elegido por defecto.

Para traer novedades del proyecto original: en GitHub, botón **Sync fork**, y luego `git pull` en la PC.

## Funciones traídas de Atlas

Ultron ahora también sabe hacer lo que hacía Atlas (sin quitarle nada de lo suyo):

| Le dices… | Qué hace |
|---|---|
| "Hazme un informe sobre la anemia infantil" | Redacta el informe completo en Word (tercera persona, APA 7, fuentes reales). Tarda unos minutos; te avisa al terminar y lo abre. |
| "Dame la cita APA de …" | Busca el artículo real y te da su referencia (y la copia). |
| "Búscame fuentes sobre …" | Lista de artículos reales en APA. |
| "Gasté 20 soles en almuerzo" / "me pagaron 500" | Lo anota. |
| "¿Cuánto gasté este mes?" / "muéstrame el gráfico de mis gastos" | Resumen o página con gráficos. |
| "Agrega pan y leche a la lista de compras" / "¿qué hay en la lista?" | Lista de compras. |
| "Guarda el número de Nicole, 987 654 321" | Guarda el contacto. |
| "Mándale a Nicole por WhatsApp que ya llegué" | Te lee el mensaje y SOLO lo envía si dices "sí". |
| "Resume este video: <enlace>" / "resume el video de …" | Resume videos de YouTube (necesita clave de Gemini). |
| "Modo estudio" / "modo programación" / "modo cine" / "modo juego" | Prepara la PC. |

**Tus datos de Atlas**: la primera vez copia lo que Atlas tenía en `Documentos\ATLAS\memoria.json`
(gastos, lista de compras, contactos). Si en el `.env` de Atlas (o en `cloud-keys.env`) está `FIREBASE_URL`,
comparte todo con el celular.

**Claves opcionales** (en `%USERPROFILE%\.openjarvis\cloud-keys.env`; si no están, las busca en el `.env` de ATLAS):
- `GEMINI_API_KEY=` → informes mejor redactados en español y resumen de videos.
- `FIREBASE_URL=` → memoria compartida con el celular.

El código está en `src/ultron/atlas/` y las herramientas en `src/ultron/server/atlas_tools.py`.

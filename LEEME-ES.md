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

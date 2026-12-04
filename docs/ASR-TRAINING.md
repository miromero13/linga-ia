# Entrenar reconocimiento de voz en una vista separada

Entrá como administrador en **Administración → Reconocimiento de voz** (`/admin/asr-training`). Esta vista entrena **audio quechua → texto quechua** con Whisper. La vista **Traducción IA** sigue siendo únicamente texto → texto.

## Cómo probar

1. Reiniciá el backend y recargá la aplicación.
2. Abrí Reconocimiento de voz → Entrenamiento y descargá la plantilla, o usá `docs/plantilla-asr.xls`.
3. Completá una fila por grabación real. Necesitás el Excel **y** los WAV; el Excel solo no entrena.
4. Subí el Excel y un ZIP con los archivos en las rutas indicadas.
5. Presioná **Iniciar entrenamiento**. La pantalla valida el ZIP, inicia el proceso real de Whisper y consulta su estado. La primera vez puede descargar el modelo base; en CPU puede tardar varios minutos o más.
6. Mirá la comparación WER/CER y el resultado de activación. **Menor error es mejor.** Si no mejora, conserva el modelo anterior; no simula éxito ni precisión.
7. Abrí **Probador**, elegí un WAV de prueba y presioná **Transcribir**. Verás el texto realmente reconocido y el identificador del modelo. La transcripción esperada opcional solo sirve para comparar, no se envía como respuesta del modelo.

## Excel y ZIP

Guardá el Excel como **Excel 2003 XML `.xls`**, no `.xlsx` ni `.xls` binario. La plantilla descargada ya tiene ese formato.

| id | audio_path | texto_quechua | speaker_id |
|---|---|---|---|
| Q001 | audio/Q001.wav | Umay nanawan. | speaker_01 |
| Q002 | audio/Q002.wav | Umay nanawan. | speaker_01 |
| Q003 | audio/Q003.wav | Umay nanawan. | speaker_01 |

En este ejemplo son tres tomas diferentes de la misma frase, **no copias del mismo archivo**. `texto_quechua` debe coincidir exactamente con lo pronunciado. `speaker_id` es opcional y usa `speaker_01` si falta o está vacío; no necesitás traducciones españolas.

El ZIP debe contener:

```text
audio/
├── Q001.wav
├── Q002.wav
└── Q003.wav
```

Si el ZIP contiene `Q001.wav` sin carpeta, el Excel también debe decir `Q001.wav`, no `audio/Q001.wav`. El sistema no puede adivinar ni buscar archivos de tu computadora.

## Qué grabar y límites

Para la demo propuesta: una persona, 50 frases cortas, cuatro tomas reales por frase, aproximadamente 200 audios. Podés empezar con menos; el mínimo técnico son tres grabaciones distintas, pero ese mínimo **no garantiza un entrenamiento útil**.

- WAV sin compresión, **mono, PCM 16-bit, 16 kHz**, entre 0,25 y 30 segundos. Para las frases, preferí 2–10 segundos sin ruido fuerte.
- Cada WAV hasta 1 MiB; ZIP hasta 64 MiB comprimido y 128 MiB expandido, máximo 1.000 miembros. Excel hasta 2 MiB y 1.000 filas.
- Se rechazan archivos faltantes, audios idénticos aunque tengan otro nombre, rutas peligrosas, enlaces simbólicos y ZIPs inválidos. Los datos ya validados no se sobrescriben.
- No se inventan ni incluyen audios en la plantilla. No mezcles español dentro de una grabación que vas a transcribir como quechua.

## Qué mide la demo

Cada ejecución vuelve al Whisper base configurado. Se separan grabaciones aproximadamente 80/10/10 entre entrenamiento, validación y prueba. Elige la mejor época por WER/CER de validación y compara la prueba con el modelo base. Solo activa si mejora la prueba sin retroceder en validación.

Con una sola persona, **son grabaciones separadas de una voz conocida**, no una prueba con hablantes nuevos. Tener 200 archivos no garantiza que funcione bien y usar una voz de IA no demuestra precisión con personas reales.

El Whisper activado se usa para quechua en el probador y el flujo ASR existente. Una grabación en vivo que ya comenzó mantiene su modelo; el cambio se carga cuando no quedan capturas activas. Aymara y el respaldo MMS no se reemplazan. Los modelos y datos anteriores se conservan.

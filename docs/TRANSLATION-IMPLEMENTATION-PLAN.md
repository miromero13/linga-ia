# Plan incremental de implementación del sistema de traducción

## 1. Objetivo general

Extender LingaIA para ofrecer traducción bidireccional de voz a voz entre el quechua boliviano y el español, aprovechando la base existente de autenticación, permisos, ASR, traducción local, transporte WebSocket, frontend y evaluación.

Este documento **no describe la creación de un proyecto nuevo**. Describe las capacidades que se agregarán o ampliarán sobre la arquitectura actual.

El resultado objetivo es:

- Traducir voz en quechua boliviano a voz en español.
- Traducir voz en español a voz en quechua boliviano.
- Visualizar la transcripción y la traducción como texto.
- Incorporar la traducción al flujo clínico de LingaIA, con validación profesional cuando corresponda.

La implementación debe avanzar de forma incremental: primero se evalúan y mejoran los modelos, luego se incorporan sus adaptadores a la arquitectura existente y finalmente se amplía el flujo clínico y de voz.

## 2. Arquitectura existente y alcance de esta ampliación

LingaIA ya cuenta con una aplicación web y un backend funcionales:

```text
frontend/                         backend/
React + Vite                      FastAPI
  └─ features/transcription/        ├─ api/                 # composición de routers
     ├─ api.ts                     ├─ ai/asr/              # ASR y streaming
     ├─ audio.ts                   ├─ ai/translation/      # proveedores y métricas
     └─ types.ts                   ├─ ai/tts/              # límite preparado para TTS
                                    ├─ modules/translations/ # contratos y transporte
                                    ├─ modules/consultations/
                                    ├─ core/                # config, seguridad, permisos
                                    └─ shared/              # auditoría y esquemas
```

La arquitectura de ejecución es:

```text
React/Vite ── HTTPS/WebSocket autenticado ── FastAPI
                                              ├─ permisos/RBAC
                                              ├─ ASR (Whisper/MMS)
                                              ├─ traducción (NLLB/proveedor)
                                              ├─ TTS (adaptador a incorporar)
                                              ├─ módulos clínicos
                                              └─ evaluación y métricas
```

### 2.1 Capacidades que ya existen

- `backend/app/ai/asr/` contiene adaptadores, capacidades, segmentación, evaluación y coordinación de ASR.
- `backend/app/ai/translation/service.py` define la interfaz de proveedor y la coordinación lazy del modelo NLLB local.
- La traducción actual acepta `quy` y `ayr` como idiomas de origen y genera español (`spa_Latn`).
- `backend/app/modules/translations/` expone el contrato HTTP `POST /translations`, el catálogo de capacidades y el transporte WebSocket autenticado.
- `POST /transcribe` recibe PCM y devuelve la transcripción junto con la traducción disponible.
- El WebSocket `/ws` recibe PCM mono de 16 kHz, segmenta el audio y emite transcripciones finales.
- El frontend ya captura el micrófono, convierte el audio a PCM, mantiene la sesión autenticada y consume el WebSocket.
- `backend/app/ai/translation/evaluate.py` y `metrics.py` ya proporcionan evaluación basada en manifiestos, incluyendo chrF++.
- Existen pruebas de API, contratos, ASR, traducción, métricas y evaluación.

### 2.2 Lo que todavía no debe darse por implementado

- La traducción español → quechua todavía no forma parte del contrato actual.
- No existe evidencia de un flujo TTS integrado de extremo a extremo.
- La persistencia de traducciones clínicas, glosario y validación profesional debe alinearse con los módulos clínicos existentes antes de incorporarse.
- La calidad lingüística para quechua boliviano no se puede inferir solamente porque el modelo cargue correctamente.
- No se debe reemplazar la aplicación, crear otro backend ni duplicar el transporte de audio.

### 2.3 Límites de esta fase

El entrenamiento y la evaluación de modelos siguen siendo parte del plan. Lo que cambia es dónde se incorporan sus resultados:

- Los experimentos, datasets y checkpoints se mantienen fuera del código de producción y fuera de Git.
- Los modelos entrenados se conectan mediante interfaces dentro de `backend/app/ai/`.
- Las reglas de negocio y permisos permanecen en `backend/app/modules/`.
- Los contratos HTTP/WebSocket se amplían de manera compatible y con pruebas de regresión.
- La interfaz existente se extiende desde `frontend/src/features/transcription/` sin recrear el frontend.

## 3. Tecnologías y componentes

| Tecnología | Uso en la ampliación |
|---|---|
| Python y PyTorch | Entrenamiento y evaluación de modelos fuera del flujo HTTP |
| Hugging Face | Modelos y datasets compatibles |
| Whisper/MMS | ASR; se reutilizan los adaptadores existentes |
| NLLB-200, mT5 u otro modelo | Traducción; se incorpora mediante `TranslationProvider` |
| VITS u otro modelo | Candidato para TTS; se incorpora detrás de un adaptador |
| Google Colab o GPU disponible | Entrenamiento cuando sea necesario |
| FFmpeg | Normalización y conversión de audio en preparación/evaluación |
| FastAPI | API existente que será extendida, no creada desde cero |
| React/Vite | Frontend existente que consumirá los contratos ampliados |
| pytest, Vitest y evaluación por manifiestos | Verificación y métricas |

Los modelos definitivos se seleccionarán después de comprobar compatibilidad con el quechua boliviano, calidad, licencias y recursos disponibles.

---

## Fase 0. Creación del dataset mínimo para el prototipo

### Objetivo

Preparar primero los pares de **texto quechua → texto español** para entrenar desde el panel administrador. No hace falta grabar ni subir audio para esta primera vuelta.

- [ ] Escribir las 100 frases específicas en quechua y su traducción española.
- [ ] Completar la plantilla descargable de la pestaña Entrenamiento: `id`, `source_language`, `source_text`, `target_language`, `target_text`.
- [ ] Cargar el Excel e iniciar el entrenamiento de texto.

Los audios de las secciones siguientes son **opcionales y se posponen** hasta abordar ASR/TTS. No bloquean el entrenamiento de texto. Esta fase no busca entrenar un modelo general ni soportar conversaciones abiertas.

### Audios opcionales para una etapa posterior

- [ ] Crear **100 frases específicas** del caso de uso.
- [ ] Grabar **100 audios en quechua boliviano**, uno por frase.
- [ ] No mezclar español y quechua dentro del mismo audio.
- [ ] Reservar 10 audios para la prueba final.
- [ ] Usar un modelo TTS preentrenado para generar el audio en español.
- [ ] No grabar audios en español durante esta fase.

Para cada frase se necesita:

```text
Audio quechua + transcripción quechua + traducción escrita al español
```

Ejemplo:

```text
Q001.wav
Texto quechua: Umay nanawan.
Traducción española: Me duele la cabeza.
```

### Cómo crear los audios

- [ ] Grabar una sola frase por archivo.
- [ ] Utilizar un lugar silencioso y una pronunciación clara.
- [ ] Mantener el micrófono a una distancia constante.
- [ ] Dejar un breve silencio al inicio y al final.
- [ ] Evitar música, conversaciones y ruido fuerte.
- [ ] Guardar cada archivo como WAV, PCM 16-bit, mono y 16 kHz.
- [ ] Mantener la transcripción exactamente igual a lo pronunciado.
- [ ] Usar nombres consecutivos, por ejemplo `Q001.wav`, `Q002.wav` y `Q003.wav`.

### Registro mínimo

Crear un archivo `metadata.csv` con estas columnas:

| Campo | Ejemplo |
|---|---|
| `id` | `Q001` |
| `audio_path` | `audio/Q001.wav` |
| `texto_quechua` | `Umay nanawan.` |
| `traduccion_espanol` | `Me duele la cabeza.` |
| `speaker_id` | `speaker_01` |
| `split` | `train` |

Dividir los audios de esta manera:

| Conjunto | Cantidad | Uso |
|---|---:|---|
| Training | 80 | Preparación del prototipo |
| Validation | 10 | Ajustes básicos |
| Testing | 10 | Prueba final; no se usan para preparar el prototipo |

Los audios y modelos deben mantenerse fuera de Git. Para la primera vuelta basta el Excel de pares de texto; los 100 audios y `metadata.csv` se preparan únicamente cuando se avance con ASR.

---

## Fase 1. Traducción automática de texto a texto (NMT)

### Vista administrativa disponible

En **Administración → Traducción IA** (`/admin/translation-training`), las cuentas con rol `Administrator` tienen dos pestañas:

- **Entrenamiento:** descarga de plantilla Excel 2003 XML (`.xls`), carga local, revisión de columnas y vista previa de frases. Columnas: `id`, `source_language`, `source_text`, `target_language`, `target_text`; dirección admitida: `quy` → `es`. Máximo 2 MB y 5.000 filas. Debe conservarse el formato XML de la plantilla: no admite `.xlsx` ni `.xls` binario.
- **Probador:** traducción mediante `POST /translations`, si la cuenta tiene `translations:use`. Usa automáticamente el último checkpoint entrenado correctamente para quechua; antes del primer entrenamiento usa el modelo base. Aymara mantiene el modelo base para conservar el comportamiento existente.

La vista previa es local; al iniciar, se envían y guardan las filas de texto para preparación y entrenamiento. Cada inicio parte del modelo base, sin acumular datasets. `completed` significa que terminó el trabajo, no que se activó: el panel distingue **Modelo activado** de **Modelo no activado** y conserva el anterior cuando no hay mejora. `audio_path` sigue siendo opcional y se ignora.

### Objetivo

Mejorar la traducción existente y agregar progresivamente la dirección español → quechua, manteniendo el contrato de proveedor y la coordinación actuales.

El flujo actual es **neuronal y automático**, sin diccionario, búsqueda de respuestas ni generación de traducciones nuevas:

1. Limpiar campos y eliminar pares duplicados. Rechazar fuentes normalizadas con traducciones contradictorias o IDs reutilizados para pares diferentes.
2. Agrupar familias léxicas usando similitud de origen o referencia, y separar familias completas en entrenamiento, validación y prueba. Requiere al menos tres familias; la agrupación no garantiza reconocer todas las paráfrasis semánticas.
3. Ajustar los últimos dos bloques del encoder y del decoder usando **solo entrenamiento**. Elegir la mejor época por chrF++ de **validación**, con parada tras tres evaluaciones sin mejora.
4. Guardar y recargar el checkpoint elegido. Evaluar entonces **prueba**, que no participó en el ajuste ni en elegir la época, y comparar con NLLB base sobre esas mismas frases.
5. Activar únicamente si mejora chrF++ de prueba frente a la base y no retrocede en validación. Si no mejora, completar el informe sin reemplazar el modelo anterior.

Con el Excel actual de 200 pares se obtienen 162 de entrenamiento, 19 de validación y 19 de prueba, agrupados en 140 familias. La partición es determinista y queda registrada por trabajo; puede cambiar al modificar el dataset. El panel muestra métricas base/seleccionado, época elegida y hasta cinco ejemplos de prueba de menor puntuación. La prueba automática mide coincidencia con las referencias del Excel, **no certifica que el quechua ni la traducción médica sean correctos**.

Para probar: reiniciar el backend, cargar `docs/plantilla-traduccion.xls` en Administración → Traducción IA e iniciar. Revisar el resultado de prueba y el estado de activación. Solo si quedó activado, copiar una entrada del bloque de prueba al Probador y contrastar la salida. Los trabajos anteriores de memorización se conservan pero no equivalen a esta evaluación independiente. Cambiar el código no modifica los pesos del modelo activo.

### Estado inicial que se reutiliza

El backend ya tiene `TranslationProvider`, `TranslationCoordinator`, el proveedor NLLB local y `POST /translations`. La implementación actual cubre quechua/Aymara → español y no debe romperse al agregar nuevas direcciones.

### Modelo y dataset

Evaluar NLLB-200, mT5 u otros modelos especializados con pares de textos en quechua boliviano y español. Los mismos pares pueden servir para ambas direcciones.

### Actividades de entrenamiento

- [ ] Evaluar el modelo actual antes del fine-tuning.
- [ ] Limpiar y normalizar textos.
- [ ] Preparar manifiestos para ambas direcciones.
- [ ] Realizar fine-tuning cuando la evidencia de datos lo justifique.
- [ ] Evaluar BLEU, chrF/chrF++ y revisión humana.
- [ ] Corregir problemas de datos y repetir el entrenamiento de forma controlada.
- [ ] Versionar el identificador, configuración y métricas del modelo fuera de Git.
- [ ] Validar vocabulario hospitalario, síntomas, medicamentos, cantidades y negaciones.

### Actividades de integración incremental

- [ ] Extender el contrato del proveedor para indicar explícitamente idioma origen y destino.
- [ ] Mantener compatibilidad con el contrato actual de origen indígena → español.
- [ ] Agregar español → quechua solo cuando el modelo y sus métricas estén disponibles.
- [ ] Actualizar `backend/app/ai/translation/` y su configuración, no crear otro servicio.
- [ ] Actualizar `backend/app/modules/translations/schemas.py` y `router.py` con validación de dirección.
- [ ] Reutilizar y ampliar el evaluador existente.
- [ ] Agregar pruebas de regresión para el flujo actual y pruebas para la nueva dirección.
- [ ] Actualizar el cliente de `frontend/src/features/transcription/` cuando el contrato esté estable.

### Resultado esperado

Un traductor de texto bidireccional integrado al backend existente:

- Texto quechua → texto español.
- Texto español → texto quechua.

La dirección actual se conserva mientras se incorpora la nueva.

---

## Fase 2. Reconocimiento de voz (ASR)

### Vista de entrenamiento disponible

Se administra por separado en **Administración → Reconocimiento de voz** (`/admin/asr-training`). Recibe un Excel con `id`, `audio_path`, `texto_quechua` y `speaker_id` opcional, más un ZIP con las grabaciones WAV reales. Plantilla: `docs/plantilla-asr.xls`; pasos completos: [ASR-TRAINING.md](ASR-TRAINING.md).

El entrenamiento de Whisper es real y parte siempre del checkpoint base. Valida los audios, separa grabaciones, elige por WER/CER de validación y compara prueba con el modelo base antes de activar. Si no mejora o falla, conserva el anterior. El probador recibe un WAV y devuelve la transcripción del modelo, no una búsqueda del Excel. No se necesitan traducciones españolas para ajustar ASR.

Se admite una sola persona: los resultados son de tomas separadas de una voz conocida, no demuestran reconocimiento de hablantes nuevos. Los tests con un Whisper pequeño y ondas sintéticas verifican el mecanismo, no la calidad de voz humana. El modelo activado se usa para quechua en el flujo ASR existente sin reemplazar Aymara/MMS ni cambiar una captura en curso.

### Objetivo

Mejorar el ASR existente para obtener transcripciones confiables en quechua boliviano y español, reutilizando la coordinación, segmentación, transporte y pruebas actuales.

### Estado inicial que se reutiliza

LingaIA ya cuenta con adaptadores Whisper/MMS, evaluación, métricas, streaming WebSocket autenticado y captura frontend. Esta fase no crea un endpoint ni un transporte paralelo.

### Actividades de entrenamiento

- [ ] Evaluar Whisper preentrenado para español.
- [ ] Evaluar Whisper/MMS para quechua sin entrenamiento adicional.
- [ ] Preparar audio y transcripciones en el formato usado por los evaluadores actuales.
- [ ] Verificar correspondencia entre cada audio y transcripción.
- [ ] Eliminar grabaciones dañadas o incorrectas.
- [ ] Realizar fine-tuning de Whisper cuando los datos lo permitan.
- [ ] Evaluar con hablantes nuevos, distintas velocidades y ruido.
- [ ] Medir WER y CER.
- [ ] Guardar configuración y checkpoints fuera de Git.

### Actividades de integración incremental

- [ ] Incorporar el modelo elegido detrás de los adaptadores de `backend/app/ai/asr/`.
- [ ] Mantener el contrato PCM mono de 16 kHz del WebSocket existente.
- [ ] Mantener permisos, autenticación, segmentación y mensajes de error actuales.
- [ ] Conectar el texto producido al coordinador de traducción existente.
- [ ] Agregar pruebas de regresión para `/transcribe` y `/ws` antes de cambiar modelos.
- [ ] Actualizar la interfaz solo cuando cambien eventos o contratos públicos.

### Resultado esperado

- Audio quechua → texto quechua.
- Audio español → texto español.
- Audio quechua → texto español al combinar ASR y traducción.
- Audio español → texto quechua cuando la Fase 1 habilite esa dirección.

---

## Fase 3. Síntesis de voz (TTS)

### Objetivo

Agregar síntesis de voz al límite de IA existente sin acoplar la lógica clínica a un proveedor específico.

### Modelo y dataset

Para español se puede utilizar un modelo preentrenado. Para quechua se evaluarán modelos existentes o un modelo adaptado como VITS. Las grabaciones deben tener calidad, pronunciación y autorización suficientes.

### Actividades de entrenamiento

- [ ] Investigar modelos TTS compatibles.
- [ ] Seleccionar modelo de español y modelo base para quechua.
- [ ] Preparar y validar el dataset de voz.
- [ ] Procesar y normalizar audio y transcripciones.
- [ ] Entrenar o adaptar el modelo de quechua cuando sea necesario.
- [ ] Evaluar claridad, pronunciación, naturalidad y tiempo de generación con hablantes nativos.
- [ ] Guardar checkpoints y metadatos fuera de Git.

### Actividades de integración incremental

- [ ] Definir una interfaz de proveedor TTS dentro de `backend/app/ai/tts/`.
- [ ] Implementar un coordinador lazy y manejo de errores siguiendo el patrón de ASR/NMT.
- [ ] Definir el contrato de audio generado y sus límites de seguridad.
- [ ] Extender `modules/translations` o el módulo clínico correspondiente sin mezclar proveedor y reglas de negocio.
- [ ] Agregar pruebas de contrato y disponibilidad del proveedor.
- [ ] Añadir reproducción en el frontend solo después de estabilizar el contrato.

### Resultado esperado

- Texto quechua → audio quechua.
- Texto español → audio español.

El TTS no se considerará listo para uso clínico únicamente por generar audio: requiere validación lingüística y de comprensión.

---

## Fase 4. Integración incremental de voz a voz y flujo clínico

### Objetivo

Componer los componentes existentes y los nuevos dentro de LingaIA, respetando autenticación, permisos, auditoría y límites clínicos.

### Flujo objetivo

1. El usuario autenticado selecciona idioma origen y destino.
2. El frontend reutiliza la captura y el transporte WebSocket existentes.
3. El backend valida permisos y parámetros.
4. ASR convierte el audio en texto.
5. NMT traduce el texto al idioma destino.
6. TTS genera audio cuando esté habilitado.
7. El backend devuelve eventos y resultado de texto/audio según el contrato.
8. El frontend muestra transcripción y traducción y reproduce el audio.
9. En un flujo clínico, la salida queda provisional hasta la validación autorizada.

### Cambios previstos sobre la arquitectura actual

- [ ] Extender contratos y esquemas existentes, sin crear otro backend.
- [ ] Extender `backend/app/ai/translation/` para soportar origen y destino explícitos.
- [ ] Incorporar `backend/app/ai/tts/` mediante una interfaz de proveedor.
- [ ] Mantener `backend/app/modules/translations/` como límite HTTP/WebSocket y de permisos.
- [ ] Integrar persistencia clínica en `modules/consultations` cuando el alcance lo autorice.
- [ ] Incorporar glosario y validación profesional con modelos, permisos y auditoría existentes.
- [ ] Mantener el audio y los registros fuera de almacenamiento permanente salvo que exista un requisito clínico explícito.
- [ ] Extender `frontend/src/features/transcription/` y el shell actual, sin recrear la aplicación.
- [ ] Reutilizar evaluación por manifiestos y añadir un conjunto de prueba independiente.
- [ ] Medir latencia de ASR, NMT, TTS y del flujo completo.
- [ ] Documentar configuración, modelos, licencias y limitaciones clínicas.

### Evaluación

- Precisión de transcripción: WER y CER.
- Precisión de traducción: BLEU y chrF/chrF++ más evaluación humana.
- Calidad de voz: claridad, pronunciación, naturalidad y comprensión.
- Latencia total y consumo de recursos.
- Funcionamiento en ambas direcciones.
- Pruebas con vocabulario hospitalario y hablantes nativos.
- Pruebas de permisos, fallas de proveedores y ausencia de persistencia no autorizada.

### Resultado esperado

Un flujo integrado, habilitado por capacidades reales y no por supuestos:

- Voz quechua → texto español.
- Voz español → texto quechua, cuando NMT y ASR estén validados.
- Voz quechua → voz español, cuando TTS español esté integrado.
- Voz español → voz quechua, cuando TTS quechua esté integrado y validado.

---

## 4. Estructura del repositorio existente

No se creará una estructura paralela como `quechua-translator/`. Los cambios se ubicarán en:

```text
backend/
├── app/ai/
│   ├── asr/                    # Adaptadores, streaming y evaluación ASR existentes
│   ├── translation/            # Proveedores NMT, coordinación y métricas existentes
│   └── tts/                    # Adaptadores TTS a incorporar progresivamente
├── app/modules/translations/   # Contratos, permisos y transporte existentes
├── app/modules/consultations/  # Integración clínica cuando corresponda
├── tests/                      # Regresión y nuevos contratos
└── pyproject.toml

frontend/
└── src/features/transcription/ # Captura, WebSocket y API existentes

evaluation/                     # Manifiestos y documentación de evaluación

docs/                           # Arquitectura, sprints y este plan
```

Datasets, modelos, checkpoints y audios sensibles deben almacenarse fuera de Git, usando los mecanismos de almacenamiento aprobados para el proyecto.

## 5. Secuencia y dependencias

La secuencia debe alinearse con el plan general del repositorio:

| Orden | Trabajo | Dependencia |
|---|---|---|
| 0 | Datasets, licencias y evaluación | Base existente |
| 1 | NMT y nueva dirección | Proveedor NMT actual |
| 2 | ASR y calidad de quechua | Adaptadores y WebSocket actuales |
| 3 | TTS | Interfaz AI y contratos definidos |
| 4 | Voz a voz y flujo clínico | ASR, NMT, TTS, permisos y módulos clínicos |

La implementación debe coordinarse con los sprints existentes de `docs/IMPLEMENTATION-PLAN.md`, especialmente:

- Sprint 2: ASR autenticado y traducción al español.
- Sprint 3: traducción del paciente, glosario, TTS y registro clínico bilingüe.

El cronograma original de 16 semanas es orientativo. No debe interpretarse como una promesa hasta conocer la disponibilidad y calidad de los datasets.

## 6. Consideraciones generales

- Priorizar datasets de quechua boliviano y documentar variantes.
- Aprovechar modelos preentrenados antes de entrenar desde cero.
- Mantener interfaces de proveedores para que la lógica clínica no dependa de Whisper, NLLB o un proveedor TTS.
- Verificar licencias de modelos, datasets y voces.
- No almacenar datasets, checkpoints ni audio sensible en Git.
- Evaluar cada modelo antes de conectarlo al backend.
- No usar datos de prueba durante entrenamiento.
- Validar resultados con hablantes nativos y profesionales autorizados.
- Mantener autenticación, RBAC, auditoría y manejo de errores del sistema existente.
- Tratar la salida automática como provisional en situaciones clínicas.
- No utilizar el sistema como sustituto de un intérprete profesional en situaciones médicas críticas sin validación adecuada.

## 7. Resumen

| Fase | Trabajo sobre la base existente | Resultado |
|---|---|---|
| 0 | Preparar datasets y manifiestos | Datos evaluables |
| 1 | Mejorar NLLB/proveedor y agregar dirección explícita | NMT bidireccional |
| 2 | Mejorar adaptadores ASR y reutilizar WebSocket | ASR confiable |
| 3 | Incorporar proveedor TTS | Voz sintetizada |
| 4 | Componer IA, frontend y módulos clínicos existentes | Flujo de voz a voz |

## 8. Resultado final del proyecto

LingaIA evolucionará desde su implementación actual de ASR y traducción local hacia un sistema modular de traducción bidireccional para atención intercultural. La ampliación conservará la aplicación, sus límites de seguridad y sus contratos probados; únicamente agregará capacidades de modelos, direcciones de traducción, TTS y flujos clínicos a medida que estén entrenados, evaluados y validados.

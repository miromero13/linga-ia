# HISTORIAS DE USUARIO

> Registro histórico: las historias y los estados de traducción, reconocimiento local y entrenamiento quedaron retirados. No describen funcionalidades disponibles actualmente. Consultá `README.md` y `docs/IMPLEMENTATION-PLAN.md` para el alcance vigente.

## Objetivo

Convertir el prototipo de LingaIA en un sistema funcional para la atención intercultural en establecimientos de salud, con gestión clínica, traducción entre español y lenguas originarias, expediente bilingüe y despliegue operativo.

## Estado actual de las historias de usuario

| HU | Historia | Estado |
|---|---|---|
| HU-01 | Documentar el flujo de atención intercultural | ✅ Lista |
| HU-02 | Preparar el entorno de trabajo | ⏳ Pendiente: Docker y CI están fuera del alcance local actual |
| HU-03 | Gestionar usuarios, roles e inicio de sesión | ✅ Lista localmente |
| HU-04 | Gestionar personal médico | ✅ Lista localmente |
| HU-05 | Registrar pacientes | ✅ Lista localmente |
| HU-06 | Registrar signos vitales | ✅ Lista localmente |
| HU-07 | Transcribir la voz del médico | ✅ Lista localmente |
| HU-08 | Transcribir la voz en lengua originaria | ⚠️ Parcial: Quechua y Aymara disponibles; Guaraní y WER real pendientes |
| HU-09 | Traducir al español lo que dice el paciente | ✅ Lista localmente; la línea base chrF++ requiere un dataset consentido |
| HU-10 | Recibir en su lengua las indicaciones del médico | ⏳ Pendiente |
| HU-11 | Aplicar un glosario médico validado | ⏳ Pendiente |
| HU-12 | Escuchar la traducción en audio | ⏳ Pendiente |
| HU-13 | Guardar la intervención bilingüe | ⏳ Pendiente |
| HU-14 | Registrar diagnósticos, recetas y evoluciones | ✅ Lista localmente |
| HU-15 | Programar citas | ✅ Lista localmente; no incluye cuentas de acceso para pacientes |
| HU-16 | Generar reportes y consultar la bitácora | ✅ Lista localmente |
| HU-17 | Emitir certificados médicos bilingües | ⏳ Pendiente |
| HU-18 | Usar el sistema en distintos dispositivos | ✅ Lista localmente |
| HU-19 | Desplegar el sistema en la nube | ⏳ Pendiente |

> “Lista localmente” significa que la implementación y las verificaciones disponibles en el entorno local pasaron; la verificación independiente de seguridad continúa bloqueada por el guard de autorización.

## Resumen de sprints

| Sprint | Alcance | Puntos |
|---|---|---:|
| Sprint 0 | Preparación | 10 |
| Sprint 1 | Usuarios, personal y pacientes | 21 |
| Sprint 2 | Reconocimiento de voz y traducción al español | 34 |
| Sprint 3 | Traducción al paciente, glosario, TTS y expediente bilingüe | 40 |
| Sprint 4 | Citas, reportes, certificados, responsive y despliegue | 39 |
| **Total** |  | **144** |

---

## Sprint 0: Preparación — 10 puntos

### HU-01 — Documentar el flujo de atención intercultural

- **Usuario:** Product Owner
- **Responsable:** Todo el equipo
- **Prioridad:** Alta
- **Riesgo:** Baja
- **Puntos:** 5

**Descripción:** Levantar información en el establecimiento de salud y modelar cómo se atiende hoy a un paciente hablante de lengua originaria.

**Condición de satisfacción:** Contar con el modelo de negocio y el Product Backlog inicial aprobado.

### HU-02 — Preparar el entorno de trabajo

- **Usuario:** Equipo de desarrollo
- **Responsable:** Todo el equipo
- **Prioridad:** Alta
- **Riesgo:** Baja
- **Puntos:** 5

**Descripción:** Crear el repositorio, el tablero Scrum, el entorno con Docker y un pipeline base de integración continua.

**Condición de satisfacción:** Todos los integrantes pueden clonar, ejecutar y subir cambios al proyecto.

---

## Sprint 1: Usuarios, personal y pacientes — 21 puntos

### HU-03 — Gestionar usuarios, roles e inicio de sesión

- **Usuario:** Administrador
- **Responsable:** María Ilse Romero
- **Prioridad:** Alta
- **Riesgo:** Media
- **Puntos:** 8

**Descripción:** Se podrá iniciar sesión y el administrador podrá ver, añadir, modificar y dar de baja usuarios, asignándoles un rol con sus permisos.

**Condición de satisfacción:** Cada usuario accede solo a las funciones que su rol permite.

**Tareas del Sprint Backlog:**

- Diseñar tablas usuario, rol y permiso (2 h)
- Inicio de sesión con token JWT (4 h)
- Registrar, editar y dar de baja usuarios (3 h)
- Matriz de permisos RBAC en la API (4 h)
- Vistas de usuarios y roles (3 h)

### HU-04 — Gestionar personal médico

- **Usuario:** Administrador
- **Responsable:** María Ilse Romero
- **Prioridad:** Media
- **Riesgo:** Baja
- **Puntos:** 5

**Descripción:** Se podrá registrar, modificar o dar de baja al personal médico, de enfermería y administrativo, con su cargo y especialidad.

**Condición de satisfacción:** Tener registrado al personal para asignarle consultas, citas y cuentas de usuario.

**Tareas del Sprint Backlog:**

- Registrar personal (2 h)
- Editar y dar de baja personal (2 h)
- Asignar cargo y especialidad (2 h)
- Listado y búsqueda de personal (2 h)

### HU-05 — Registrar pacientes

- **Usuario:** Administrativo
- **Responsable:** José Carrillo
- **Prioridad:** Alta
- **Riesgo:** Media
- **Puntos:** 5

**Descripción:** Se registrarán los datos filiatorios del paciente, su procedencia, su lengua materna y sus antecedentes.

**Condición de satisfacción:** Abrir el expediente del paciente sin registros duplicados.

**Tareas del Sprint Backlog:**

- Registrar paciente con lengua materna (3 h)
- Validar datos obligatorios y duplicados (1 h)
- Editar paciente (2 h)
- Buscador de pacientes (2 h)

### HU-06 — Registrar signos vitales

- **Usuario:** Enfermería
- **Responsable:** José Carrillo
- **Prioridad:** Media
- **Riesgo:** Baja
- **Puntos:** 3

**Descripción:** Se registrarán presión arterial, temperatura, pulso y peso del paciente antes de la consulta.

**Condición de satisfacción:** El médico ve los signos vitales del día al abrir la consulta.

**Tareas del Sprint Backlog:**

- Registrar signos vitales (3 h)
- Historial de signos vitales (2 h)

---

## Sprint 2: Reconocimiento de voz y traducción al español — 34 puntos

### HU-07 — Transcribir la voz del médico

- **Usuario:** Médico
- **Responsable:** Alexandra Porcel
- **Prioridad:** Alta
- **Riesgo:** Alta
- **Puntos:** 8

**Descripción:** El médico habla en español y el sistema muestra en pantalla lo que captó (reconocimiento automático de voz).

**Condición de satisfacción:** La transcripción aparece en pantalla mientras el médico habla.

**Tareas del Sprint Backlog:**

- Capturar audio desde el navegador (3 h)
- Enviar audio por streaming (WebSocket) (4 h)
- Integrar Whisper para español (4 h)
- Mostrar transcripción en pantalla (2 h)

### HU-08 — Transcribir la voz en lengua originaria

- **Usuario:** Paciente
- **Responsable:** Alexandra Porcel
- **Prioridad:** Alta
- **Riesgo:** Alta
- **Puntos:** 13

**Descripción:** El paciente habla en quechua, aymara o guaraní y el sistema transcribe su voz.

**Condición de satisfacción:** Se obtiene la transcripción y la línea base de error (WER) por lengua.

**Tareas del Sprint Backlog:**

- Recolectar audios con hablantes nativos (6 h)
- Preparar conjunto de datos de voz (4 h)
- Ajuste fino de Whisper para las tres lenguas (8 h)
- Medir línea base de WER (2 h)

### HU-09 — Traducir al español lo que dice el paciente

- **Usuario:** Médico
- **Responsable:** Alexandra Porcel
- **Prioridad:** Alta
- **Riesgo:** Alta
- **Puntos:** 13

**Descripción:** El sistema traduce al español la transcripción del paciente para que el médico comprenda sus síntomas.

**Condición de satisfacción:** El médico lee en español lo que el paciente dijo en su lengua.

**Tareas del Sprint Backlog:**

- Integrar NLLB (lengua originaria → español) (6 h)
- Servicio de traducción en la API (4 h)
- Mostrar traducción al médico (3 h)
- Medir línea base de chrF++ (2 h)

---

## Sprint 3: Traducción al paciente, glosario, TTS y expediente bilingüe — 40 puntos

### HU-10 — Recibir en su lengua las indicaciones del médico

- **Usuario:** Paciente
- **Responsable:** Alexandra Porcel
- **Prioridad:** Alta
- **Riesgo:** Alta
- **Puntos:** 8

**Descripción:** Las preguntas e indicaciones del médico se traducen del español a la lengua del paciente.

**Condición de satisfacción:** El paciente recibe en su lengua lo que el médico le pregunta o indica.

**Tareas del Sprint Backlog:**

- Traducción español → lengua originaria (5 h)
- Mostrar traducción al paciente (2 h)
- Probar con frases médicas (2 h)

### HU-11 — Aplicar un glosario médico validado

- **Usuario:** Médico
- **Responsable:** Alexandra Porcel
- **Prioridad:** Alta
- **Riesgo:** Alta
- **Puntos:** 8

**Descripción:** Los términos médicos (síntomas, partes del cuerpo, medicamentos) se traducen con un glosario validado por hablantes nativos.

**Condición de satisfacción:** Los términos del glosario se traducen siempre según lo validado.

**Tareas del Sprint Backlog:**

- Construir glosario médico (5 h)
- Validar glosario con hablantes nativos (3 h)
- Aplicar glosario en la traducción (4 h)

### HU-12 — Escuchar la traducción en audio

- **Usuario:** Paciente
- **Responsable:** Alexandra Porcel
- **Prioridad:** Alta
- **Riesgo:** Alta
- **Puntos:** 8

**Descripción:** El sistema reproduce la traducción con síntesis de voz para que el paciente la comprenda sin leer.

**Condición de satisfacción:** El paciente escucha la traducción en su lengua en menos de 3 segundos.

**Tareas del Sprint Backlog:**

- Integrar motor de síntesis de voz (TTS) (5 h)
- Conectar flujo voz a voz completo (4 h)
- Medir latencia extremo a extremo (2 h)

### HU-13 — Guardar la intervención bilingüe

- **Usuario:** Médico
- **Responsable:** José Carrillo
- **Prioridad:** Alta
- **Riesgo:** Media
- **Puntos:** 8

**Descripción:** Cada intervención se guarda en el expediente con su texto original y su traducción validada por el médico.

**Condición de satisfacción:** Ambas versiones quedan registradas y vinculadas a la consulta.

**Tareas del Sprint Backlog:**

- Crear tablas consulta y traducción (2 h)
- Guardar texto original y traducción (3 h)
- Corregir y validar traducción (con versiones) (3 h)

### HU-14 — Registrar diagnósticos, recetas y evoluciones

- **Usuario:** Médico
- **Responsable:** José Carrillo
- **Prioridad:** Alta
- **Riesgo:** Media
- **Puntos:** 8

**Descripción:** El médico registra el diagnóstico, la receta y las indicaciones de la consulta.

**Condición de satisfacción:** El historial del paciente muestra cada consulta con su diagnóstico y receta.

**Tareas del Sprint Backlog:**

- Registrar diagnóstico (3 h)
- Registrar receta e indicaciones (3 h)
- Vista del expediente clínico (3 h)

---

## Sprint 4: Citas, reportes, certificados, responsive y despliegue — 39 puntos

### HU-15 — Programar citas

- **Usuario:** Administrativo
- **Responsable:** José Carrillo
- **Prioridad:** Media
- **Riesgo:** Baja
- **Puntos:** 5

**Descripción:** Se podrán programar, reprogramar y cancelar citas de control; el paciente podrá ver sus citas.

**Condición de satisfacción:** No se permiten dos citas del mismo médico a la misma hora.

**Tareas del Sprint Backlog:**

- Programar cita (3 h)
- Reprogramar y cancelar cita (2 h)
- Vista “mis citas” del paciente (2 h)

### HU-16 — Generar reportes y consultar la bitácora

- **Usuario:** Administrador
- **Responsable:** María Ilse Romero
- **Prioridad:** Media
- **Riesgo:** Media
- **Puntos:** 8

**Descripción:** Se generan reportes de atenciones por lengua, período y personal, y se consulta la bitácora de auditoría.

**Condición de satisfacción:** Los totales de los reportes coinciden con los registros de la base de datos.

**Tareas del Sprint Backlog:**

- Reportes por lengua y período (4 h)
- Tablero de uso del sistema (3 h)
- Bitácora de auditoría (4 h)

### HU-17 — Emitir certificados médicos bilingües

- **Usuario:** Médico
- **Responsable:** María Ilse Romero
- **Prioridad:** Media
- **Riesgo:** Baja
- **Puntos:** 5

**Descripción:** El médico emite un certificado en PDF con la versión en español y en la lengua del paciente.

**Condición de satisfacción:** El certificado se genera con los datos de la consulta en ambos idiomas.

**Tareas del Sprint Backlog:**

- Plantilla de certificado bilingüe (2 h)
- Generar certificado en PDF (3 h)

### HU-18 — Usar el sistema en distintos dispositivos

- **Usuario:** Usuario
- **Responsable:** Todo el equipo
- **Prioridad:** Alta
- **Riesgo:** Media
- **Puntos:** 8

**Descripción:** La interfaz se adapta a computadora, tableta y celular (diseño responsive).

**Condición de satisfacción:** Las pantallas principales se usan sin problemas en los tres tipos de dispositivo.

**Tareas del Sprint Backlog:**

- Diseño responsive de las pantallas (4 h)
- Pruebas en celular y tableta (2 h)
- Ajustes de usabilidad (2 h)

### HU-19 — Desplegar el sistema en la nube

- **Usuario:** Equipo de desarrollo
- **Responsable:** Todo el equipo
- **Prioridad:** Alta
- **Riesgo:** Alta
- **Puntos:** 13

**Descripción:** El sistema se despliega en contenedores con integración continua, versionado y monitoreo de los modelos.

**Condición de satisfacción:** Despliegue automático y acta de aceptación firmada por el Product Owner.

**Tareas del Sprint Backlog:**

- Contenedores Docker (4 h)
- Pipeline CI/CD con GitHub Actions (4 h)
- Versionado y monitoreo de modelos (3 h)
- Despliegue en la nube (3 h)
- Pruebas de aceptación con personal de salud (3 h)

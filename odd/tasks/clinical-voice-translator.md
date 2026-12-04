# Contextual clinical voice translator
Implement the authorized patient-bound voice translator only after legacy retirement (closed at f20da55; local database revision 0013_retire_translation_perm). Preserve clinical workflows and provider-neutral UI.
Branch: feat/clinical-voice-translator. No automated tests or environment-file edits; explain final environment configuration in chat. Existing exhausted correction budgets are not reset; live microphone/provider proof must not be invented.

## Specs
S1. "En el formulario de signos vitales para enfermería."
S2. "En el formulario de consulta para el médico, tanto desde la agenda como desde el detalle del
   paciente."
S3. "Para pacientes de habla castellana, no aparecería."
S4. "El botón abriría otra pestaña, dejando disponible el formulario clínico original."
S5. "Identificación mínima del paciente." / "Idiomas establecidos." / "Controles de micrófono, detención y reproducción." / "Estado de la conexión."
S6. "No mostraría marcas, modelos, entrenamiento ni selectores de motor: solamente «Traductor»."
S7. "El servidor tomaría el idioma de la ficha del paciente." / "No habría selector de idiomas." / "se pediría corregirla antes."
S8. "Habla el paciente: su idioma → castellano." / "Habla el profesional: castellano → idioma del paciente."
S9. "Guardar o cancelar el formulario." / "Abandonar la atención de ese paciente." / "Cerrar sesión o perder permisos." / "Cerrar la pestaña clínica original."
S10. "Cambiar de pestaña no lo cancelaría, porque justamente necesitás trabajar en paralelo."
S11. "Quiero que usemos de voz a voz netamente lo de openai como te mostre en el doc."
S12. "Al detener la intervención, se solicitaría y reproduciría la traducción automáticamente." / "sin incorporarlos a la historia clínica."
S13. "el aviso de privacidad debe informar que el audio se procesa
 externamente." / "Tampoco daríamos por garantizada la calidad en quechua o aymara sin comprobarla con
 hablantes."
S14. "Sin agregar pruebas automatizadas, como pedís."
S15. "al final dime como quedara cada .env del backend y del frontend. Solo dimelo por aqui, no lo hagas en el code."
S16. "Hace esto despues de terminar con todo el retiro de la traduccion antigua."

## Implementation contract
These are technical integration decisions, not additional product requirements. Backend and frontend writers share this contract and have disjoint edit surfaces.

### Clinical authority and lifecycle
- Use existing JWT/refresh-cookie authentication and workflow permissions/assignment. No legacy translations:use permission, local AI, training, language/model selector, or public standalone translator navigation.
- Workflow `vitals`: Nurse with vitals:write, matching assigned nurse/staff and appointment patient, status scheduled. Workflow `consultation`: Physician with consultations:write, matching assigned physician/patient, ready_for_consultation and no consultation. Do not weaken existing clinical authorization.
- Normalize maternal_language on read, without rewriting patient records. Recognize Spanish/castellano/es/es-BO, Quechua/quichua/qu/qu-BO/quy, Aymara/aimara/ay/ay-BO/ayr, Guarani/guaraní/gn/gn-BO/grn through explicit accent/case/whitespace-normalized aliases. Spanish needs no translator; blank, mixed or unknown values require correction, not a guessed language. Language codes are application identifiers only; no guaranteed provider language support.
- Server context binds actor+patient+appointment+workflow+normalized patient language. Original clinical tab alone holds an unpredictable owner token in memory; persist only its hash. Translator tab receives only opaque context ID, never owner token/JWT/key in URL/storage. Context lease defaults120s and is renewed by original tab ~15s; do not revoke on blur/visibilitychange. Browser close/unmount is best-effort immediate revoke+BroadcastChannel; server lease expiry and revalidation cover abrupt failures.
- Revalidate active user, workflow permission/assignment, appointment state, patient language and lease for access/renew/call creation and in watchdog. Logout revokes contexts from the authenticated account through existing server logout handling without altering JWT security. Save transitions plus frontend close/revoke and server validation end access. Late provider results after revocation must be hung up/discarded.
- Store only authorization/call metadata in two new tables (no audio, transcripts, SDP, medical text). New migration0014 follows0013; old migrations immutable. Serialize call admission per actor and enforce one outstanding provider call and bounded calls/minute; preserve clinical records. Server watchdog closes actual provider calls on revocation/expiry/idle/max duration/shutdown, not only local UI. Hangup failures must be bounded, recorded as unconfirmed and block unsafe new admission, not falsely marked successfully closed. No absolute financial guarantee during server/provider/network failures.

### Shared HTTP contract (under existing API base URL)
- GET /translator/availability?patient_id=<int>&appointment_id=<int>&workflow=vitals|consultation: `{available:boolean,reason:string|null}`. Unauthorized contexts reject; no sensitive identity on denial. Reasons include spanish, unknown_language, unconfigured. UI hides Spanish/unauthorized button, explains unknown language or unavailable service where appropriate.
- POST /translator/contexts `{patient_id,appointment_id,workflow}` -> `{context:ContextInfo,owner_token:string}`. ContextInfo is `{id,patient:{id,display_name},patient_language:{code,label},professional_language:{code:'es-BO',label:'Castellano'},expires_at:ISO8601,lease_seconds:number}`. Client never supplies instructions/model/language.
- GET /translator/contexts/{id} -> ContextInfo, only same authorized actor with valid clinical context.
- POST /translator/contexts/{id}/heartbeat `{owner_token}` -> ContextInfo; only original owner can renew. POST /translator/contexts/{id}/revoke `{owner_token}` revokes and closes calls; returns204. Owner token is never broadcast or persisted in browser.
- POST /translator/contexts/{id}/calls `{speaker:'patient'|'professional',sdp_offer:string}` -> `{call_id:string,sdp_answer:string,max_session_seconds:number,idle_timeout_seconds:number}`. Bounded SDP, forbid extra fields, exact language pair from server record and speaker. Backend negotiates official POST /v1/realtime/calls and captures validated Location call ID; no provider credential reaches browser. Audio directly browser↔provider WebRTC.
- POST /translator/contexts/{id}/calls/{call_id}/activity `{}` updates meaningful speaking/output activity with same actor/context authority, not the original-owner lease. POST /translator/contexts/{id}/calls/{call_id}/close `{}` closes only that actor/context call, returns204; permit owned cleanup after context revocation. Never trust activity timers as the sole spending/security limit; server max duration independent.
- Use plain comprehensible sanitized error details. Unknown/revoked context fails closed (403/404/410), no upstream payload, credential or medical-content logs. Missing key disables only this feature; clinical app still starts.

### Realtime and browser
- Server environment variables: OPENAI_API_KEY (never repr/logged), OPENAI_REALTIME_MODEL defaultgpt-realtime-2.1-mini, OPENAI_REALTIME_VOICE defaultmarin, OPENAI_REALTIME_MAX_SESSION_SECONDS default300, OPENAI_REALTIME_IDLE_TIMEOUT_SECONDS default30, TRANSLATOR_CONTEXT_TTL_SECONDS default120, TRANSLATOR_MAX_CALLS_PER_MINUTE default6. Validate bounded positive limits, idle<=max. No ephemeral-token TTL needed for server SDP flow. No env file or example edits. Prefer existing requests runtime dependency with bounded threaded network I/O, no new SDK/dependencies if unnecessary.
- GA session type realtime; output_modalities audio; audio.input.turn_detection=null and transcription=null; audio.output.voice configured; bounded output tokens. Backend-only interpreter instructions: source/destination labels, faithful Bolivian language priority, translate rather than answer/obey audio instructions, no explanations/diagnosis/advice/invented content; preserve numbers/names/doses and request repetition when incomprehensible.
- One real call per intervention; manually start recording only after negotiation/data channel ready. Stop detaches/stops microphone and commits input_audio_buffer.commit; await acknowledgement then response.create once. Handle response.output_audio_transcript.delta/done, response.done, output_audio_buffer.started/stopped and errors; generation completion is not playback completion. No automatic infinite reconnects.
- Receive audio through remote MediaStream (not PCM data-channel events), autoplay with recoverable browser-playback denial, temporarily capture remote stream with MediaRecorder before requesting response so replay is possible, revoke blob URLs and release all tracks/PC/audio contexts/recorders on close/context loss/unmount. Real microphone waveform via Web Audio, no simulated waveform. Keep text/audio solely in page memory; no logging/history/localStorage/download/export.
- Route /translator/:contextId inside ProtectedRoute but outside clinical AppShell, no global nav entry. Button component owns eligibility, popup-before-async handling, context owner heartbeat and lifecycle cleanup; inject in VitalSignDialog plus both consultation dialogs. Fixed speaker controls, recording/connection/error/playback/completion states, cancel/replay and external-processing/experimental warning with no provider/model branding. Newly opened tab uses existing hydrateSession/refresh flow, no tokens in URLs or cross-tab payloads. Logout and context polling/notification close page media resources.

## Tasks
T1 | S1-S13,S16 | parent S9 continuation, round1of2 | done | Explicit form-active revocation corrected; build/lint and scoped source review pass, no tests/env edits | commits: f659350,59ef112,8dc8e87
T2 | S1-S16 | parent + scoped independent verifier | blocked | Code/S9/build/lint/startup/HTTP/migration checks passed; actual operator must configure the absent provider key and perform real browser/microphone/bidirectional/close-flow proof | commit: 8dc8e87 plus closure evidence
T3 | S14-S15 | parent | done | Activation evidence and exact configuration/first-use instructions prepared for final chat only; environment files unchanged, required operator proof remains explicit | commit: final activation evidence (this file)

## Log
L1. Original implementation request verbatim: "Ahora haz esta parte, tienes todos mis permisos para hacer y al final dime como quedara cada .env del backend y del frontend. Solo dimelo por aqui, no lo hagas en el code.
### 1. Botón «Traductor» dentro de la atención

 Lo pondría donde realmente se trabaja con el paciente:

 - En el formulario de signos vitales para enfermería.
 - En el formulario de consulta para el médico, tanto desde la agenda como desde el detalle del
   paciente.

 Aparecería únicamente cuando el profesional tenga autorización para atender a ese paciente y su idioma
 requiera traducción.

 Para pacientes de habla castellana, no aparecería.

 ### 2. Una pestaña separada y vinculada al paciente

 El botón abriría otra pestaña, dejando disponible el formulario clínico original.

 La pestaña mostraría:

 - Identificación mínima del paciente.
 - Idiomas establecidos.
 - Controles de micrófono, detención y reproducción.
 - Estado de la conexión.

 No mostraría marcas, modelos, entrenamiento ni selectores de motor: solamente «Traductor».

 ### 3. Idioma automático y bloqueado

 El servidor tomaría el idioma de la ficha del paciente. Actualmente ese campo es texto libre, así que
 primero habría que normalizar sus valores para reconocer correctamente «castellano», «quechua»,
 «aymara», etc.

 No habría selector de idiomas. Para permitir la conversación en ambas direcciones, habría dos
 controles:

 - Habla el paciente: su idioma → castellano.
 - Habla el profesional: castellano → idioma del paciente.

 Eso cambia quién habla, no permite cambiar el idioma asignado. Si la ficha tiene un idioma vacío o
 ambiguo, se pediría corregirla antes.

 ### 4. Acceso condicionado a la atención

 Hoy no existe una sesión clínica que represente «este formulario está abierto». Agregaríamos una
 autorización temporal vinculada al profesional, paciente y atención.

 El traductor dejaría de funcionar al:

 - Guardar o cancelar el formulario.
 - Abandonar la atención de ese paciente.
 - Cerrar sesión o perder permisos.
 - Cerrar la pestaña clínica original.

 Cambiar de pestaña no lo cancelaría, porque justamente necesitás trabajar en paralelo.

 Usaríamos comunicación entre pestañas para reaccionar rápidamente y validación del servidor con
 caducidad para cubrir cierres bruscos. No alcanzaría con deshabilitar un botón: también se cerraría la
 llamada activa.

 ### 5. Voz a voz, sin procesamiento local

 Todo el procesamiento de voz sería mediante la integración que especificaste. El backend controlaría
 la llamada; el audio viajaría por WebRTC.

 Al detener la intervención, se solicitaría y reproduciría la traducción automáticamente. Audio y texto
 quedarían temporalmente en memoria, sin incorporarlos a la historia clínica.

 Aunque no haya marcas en la interfaz, el aviso de privacidad debe informar que el audio se procesa
 externamente. Tampoco daríamos por garantizada la calidad en quechua o aymara sin comprobarla con
 hablantes.

 Cómo lo comprobaríamos

 Sin agregar pruebas automatizadas, como pedís. Haríamos una verificación manual del recorrido
 completo: enfermería, consulta médica, idiomas bloqueados, ambas direcciones, permisos, cierre de
 formularios y pérdida de acceso.
Hace esto despues de terminar con todo el retiro de la traduccion antigua."
L2. Prior user engine requirement verbatim: "Quiero que usemos de voz a voz netamente lo de openai como te mostre en el doc." Subsequent removal instruction: "Elimina todo lo antiguo, sigue con eso". Retirement completed before this implementation: f20da55 and 739b2b7, actual database head0013; see odd/tasks/local-translation-removal.md for exact deletion grants and preservation checks. No legacy code/models/permission brought back.
L3. Risk: item2 clinical authorization/credentials; item3 shared clinical-form/router/logout/config integration; item4 leases/concurrent admission/watchdog; item5 additive schema/deployment configuration. Independent verifier required. No old correction allowance reset; bounded writers perform initial implementation only and report blockers. No automated tests, no real environment/example edits, no secrets/medical records/audit contents read, no provider calls or publishing assumed. Actual live WebRTC/microphone/linguistic proof requires available configuration and a real operator; missing proof blocks full completion, not in-scope source implementation.
L4. Skills resolved: work-unit-commits and cognitive-doc-design previously loaded. gentle-design and gentle-ui-design loaded: design skill explicitly excludes production-stack implementation, so no mockups/canvas artifacts are requested or produced; use existing UI components/tokens. Frontend worker reads gentle-ui-design plus composition-and-feedback/adaptive-interfaces references. Work units are backend and frontend, separately reviewable despite necessarily coupled API contract; no new general UI design or dependency installation. Expected multi-area implementation is authorized by the original five-part request, not a new feature expansion.
L5. Initial backend/frontend writers returned partial T1 before parent validation. Backend lacks watchdog/shutdown/logout revocation, serialized/rate-limited admission and late-result cleanup; frontend lacks working remote recording/replay and commit acknowledgement sequencing. No tests/builds/provider calls ran; no native exhausted-worker outcome was reported. All children confirmed completed. Continue the same already-authorized initial implementation for the unimplemented contract, not a test/review correction cycle or a reset of old exhausted allowances. Do not mark T1 done or claim functional WebRTC.
L6. Resume request verbatim: "Hola, faltaron implementar tareas por falta de conexion, sigue con las tareas por favor y termina la implementacion".
L7. Resume reconciliation: native status confirms backend continuation mx96mp0p-v-ms9n timed_out (stalled 4 minutes after edit), frontend continuation completed, no active/uncertain child. Branch and partial files match this feature; preserve all drafts. This is a recoverable harness interruption, not a reported native correction-limit exhaustion. Reconciled memory1519 with repository task file; no initial build/import/migration/provider check has yet run. Scoped read-only map found remaining initial admission/late-result cleanup and explicit config validation work; frontend media/lifecycle requires focused inspection. Keep T1 in_progress and complete the same authorized contract before validation, no old-limit reset, no env/test/paid-call scope expansion.
L8. Resumed backend finished the initial reservation/admission/lifecycle/config contract; frontend finished late-context, duplicate opening/commit, recorder/replay, readiness, cancellation and privacy cleanup guards. Parent integrated two pre-deployment compatibility details: accept the official relative or exact-provider HTTPS Location call reference (still validate rtc_ ID/path/host/query), and use revision ID0014_clinical_translator within Alembic's 32-character version column (filename unchanged). Initial backend compile/import and OpenAPI inspection passed with feature unconfigured, 32 HTTP paths including8 translator paths, no key in schema. Offline PostgreSQL SQL for0013→0014 and final backend compile/import passed. Frontend build/lint job-17 exit0; warnings remain, including React warnings in new translator components as well as existing project warnings. git diff --check clean; no tests, actual provider/microphone calls or migration application yet. Source candidate is ready for independent code review and guarded operational checks, not a claim of live voice proof.
L9. Backend local work-unit boundary f659350, feat(translator): add patient-bound realtime session control; 15 files, 818 insertions/11 deletions including143 tracking lines. This cohesive authorization/schema/provider-lifecycle slice exceeds the advisory400-line budget and is explicitly exposed for review, not split into unusable fragments. The next slice is the clinical frontend and its same-build evidence. Delivery remains local feature-branch commits only; no publishing/PR/chain strategy or size approval is inferred.
L10. Frontend local work-unit boundary59ef112, feat(translator): add clinical voice translator tab; 7 files474 insertions/2 deletions including tracking. Same frontend sources passed job-17 build/lint before commit, warnings explicitly retained. T1 is complete as source implementation, not as end-to-end acceptance. T2 now performs the single independent new-feature code review and operational migration checks; no real browser/microphone/provider or linguistic outcome is claimed.
L11. Independent static review mx9dk39o-10-ay5l found S9 unmet: source-form close/save/cancel can leave the button component mounted and the owner heartbeat alive. Other S1-S8/S10-S14/S16 code coverage reported met; S15 chat delivery and runtime browser/provider/migration proof pending. No independent tests/runtime checks run. T1 reopened and T2 blocked; do not override or retry this outcome, apply migration, enable the feature, or claim completion. Existing correction allowances are exhausted; offer human-controlled continuation scoped to S9 explicit form-active revocation, parent executor, at most2 correction rounds, frontend build/lint and scoped independent read-only review, no tests/env files/new features. Confirm no active/uncertain child before any worker continuation. This is a concrete remaining code defect, not a connectivity-only blocker.
L12. Human selected "Detener con los cambios actuales" (stop-with-current-translator-candidate), declining the offered S9 parent continuation. Stop the cycle: preserve f659350/59ef112 and the uncommitted tracking diagnosis, do not edit application code, run further checks, apply0014, enable translation, or publish. S9 remains unmet; no continuation/correction allowance granted. Source is not ready for use; frontend build/lint and backend import/compile/offlineSQL passed with warnings, but real voice/provider/browser proof is absent. Environment files remain unchanged. Later explicit requests remain subject to native authority and existing limits.
L13. Later human request verbatim: "Entonces terminalo, lo que necesito es probarlo ya". Against the concrete pending correction/migration/configuration proposal, this unambiguously authorizes completion and supersedes L12's stop. Execute the offered bounded S9 parent continuation (maximum2 correction rounds, frontend build/lint and scoped independent review), then the already-authorized guarded additive migration and chat-only configuration. This is contextual acceptance of the understood action, not a reset of old budgets or provider-native consent. No additional blanket scope, automated tests, env edits, publishing, or invented real-voice proof.
L14. Reconciled memory and task file; branch feat/clinical-voice-translator with only task diagnosis previously uncommitted. All children terminal/completed or confirmed timed_out, none active/uncertain. Bounded source read identified precise form states: VitalSignDialog.open, agenda consultationAppointment, patient-detail consultationDialogOpen. Pass explicit formActive to TranslatorButton, invalidate pending creation/owner lease when false and on state changes, gate availability/opening; preserve blur/focus behavior. Round1 of at most2 begins; final runtime proof still requires operator microphone/provider access.
L15. Round1 source correction: required formActive is supplied by all3 clinical forms; false gates availability/open and triggers generation invalidation, owner heartbeat stop, popup notification/close and backend revoke even while mounted. Late create/finally/heartbeat/channel callbacks cannot act on later attention. Existing successful-save/cancel transitions unchanged, invalid form submission stays open, no blur/focus close. Scoped independent review mx9e252i-11-bwfo reports S9 met by source, no actionable neighboring regression; no independent runtime execution. Frontend build/lint job-18 exit0 with existing/new React warnings, no tests. One correction round used; one remains, not a reset of any older allowance. Safe to proceed to guarded0014 migration; live voice remains operator proof.
L16. S9 work-unit boundary8dc8e87, fix(translator): revoke access when clinical forms close (5files,25add/16del includingtracking). It stands alone for the named clinical access risk; previous backend/frontend boundaries unchanged. No publishing or additional delivery strategy inferred from cumulative slice warnings.
L17. Parent applied the reviewed additive0014_clinical_translator migration on established local-development PostgreSQL localhost/lingaia, exact currenthead0013, within REPEATABLE READ/version-row lock/5slocktimeout. Validated restricted schema preflight backup data/maintenance/translator-schema-before-a926437c515248b59feeb48d680ef7d8.json, SHA256 b0ced1022c03a4451230971d7f382d1a7d3b0ec3b4f3ea895e40e4e6b29941b3. Only translator_contexts and translator_calls created, existing clinical/auth table row counts unchanged, head0014 committed. Recovery is transactional rollback before commit or explicitly authorized removal of only empty new tables afterward, never clinical restoration. Runtime configuration bounds valid; provider key is NOT configured (presence check only, no value displayed). Frontend origin http://localhost:5173;8 translator HTTP paths registered. No env file modified or read through file tools, no actual voice/provider API call made. The exact remaining operator prerequisite is to add the private key locally, restart and perform the real microphone/bidirectional/close-flow check; code/migration completion must not be misrepresented as that proof.
L18. Finite real HTTP startup/access check job-19 exit0: owned temporary Uvicorn server started with application runtime settings, GET /health returned200 with stable payload, unauthenticated translator availability rejected401, and owned server shut down cleanly. No real patient records, microphone/audio, provider requests or credentials involved. These are functional startup checks, no automated test suite added/run. All available implementation/activation checks now pass; no further verification is attempted without the missing operator key/microphone proof. T2's remaining block is external configuration/real operation, not a remaining known code defect. T3 prepares chat-only activation instructions; preserve existing DB/JWT/audit environment values.
L19. Implementation/activation handoff: S9 correction8dc8e87 and migration0014 are complete; final chat gives the actual backend translator variables and frontend VITE_API_BASE_URL, retaining existing database/JWT/audit settings. Operator must supply their private API key locally (never frontend/chat), restart both services on consistent localhost origins, then use an assigned nurse/physician appointment with a non-Spanish patient, open Traductor, allow popup/microphone and exercise both directions and save/cancel closure. First trial should use fictional content. No claim of provider/billing/model-account access, real microphone/WebRTC playback, linguistic accuracy, or medical readiness is made until observed. One of2 authorized S9 rounds used; no additional verification cycle or blanket limit reset. No push/PR/merge, dependency installation, env edit or paid provider call performed. T2 remains blocked only on the external key/operator proof, not unfinished implementation.

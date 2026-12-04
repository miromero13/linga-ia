# Remove local translation and training
Removal-only stage: retire the local speech/text pipeline and its training features; preserve clinical functionality and records. Do not implement the replacement translator yet.
Branch: chore/remove-local-translation. Baseline: 8ed88df. No automated tests requested; use builds, import/route checks, and independent read-only verification. Existing correction budgets remain exhausted.

## Specs
S1. "Entonces primero retiremos lo necesario pero igual quiero borrar los modelos guardados y todo lo que hice a la traduccion y el entrenamiento. Okey?"
S2. "No quiero pruebas automatizadas"
S3. "Sí, borrar también las tres cachés"
S4. "para que pueda usar en la pestana actual lo de agregar signos vitales y el doctor hacer lo de agregar consulta y eso"
S5. "al final dime como quedara cada .env del backend y del frontend. Solo dimelo por aqui, no lo hagas en el code."
S6. "Elimina todo lo antiguo, sigue con eso"

## Tasks
T1 | S1,S2,S4 | parent deletion + bounded writer for nondestructive wiring edits | done | Retire local frontend/features/navigation; leave an authenticated neutral home and clinical routes intact | commit: 7c7c1fe
T2 | S1,S2,S4 | parent deletion + bounded writer for nondestructive wiring/docs edits | done | Retire local backend endpoints/ML modules/feature-only tests/config/dependencies and current feature docs; preserve migrations, RBAC, audit and clinical records | commit: c47d640
T3 | S1,S3,S4 | parent only | done | Delete project training artifacts and three explicitly authorized shared model-cache directories, without backups; record absence and preservation evidence | commit: 352425e
T6 | S1,S2,S4-S6 | parent only; independent read-only verification | done | Retire translations:use from runtime RBAC, migrate the exact stored permission, and delete owned generated egg-info; unrelated state preserved | commit: 739b2b7
T4 | S1-S6 | parent + independent verifier | done | Retirement closed after code/scope review and observed database/artifact/import/compile/route checks; no automated tests or environment-file edits | commit: 739b2b7
T5 | S1,S5 | excluded by later user instruction | dropped | Do not edit environment files; explain configuration in chat only. Existing sensitive-path denial remains binding, not overridden | commit: not applicable

## Log
L1. Original request verbatim: "Entonces primero retiremos lo necesario pero igual quiero borrar los modelos guardados y todo lo que hice a la traduccion y el entrenamiento. Okey?"
L2. Previous user constraint: "Ya, No quiero pruebas automatizadas, simplemente quiero que cuando el enfermero o el doctor es con el paciente aparezca para el boton de traducir o algo asi. Y que se abra, mientras tenga todo habilitado que pueda usar eso, que abra una vista en otra pagina otra pestana para el traductor para que pueda usar en la pestana actual lo de agregar signos vitales y el doctor hacer lo de agregar consulta y eso y en paralelo lo de traducir y cuando quite lo otro que ya no lo deje, en automatico deberia estar el traductor con el idioma original que se necesita, para el castellano del paciente no. Pero para el quechua, aymara o demas que el traductor ya sepa el idioma y que no pueda cambiarse. Quiero que usemos de voz a voz netamente lo de openai como te mostre en el doc. Y sabes que? Borremos todo lo que tenemos porque no esta sirviendo muy bien. Dime que borraras y que agregar solo usando openai, pero obviamente no digas que usaras eso en ningun lado, solo usalo y ya."
L3. Scope: this request authorizes removal first, not implementation of the future contextual translator. Keep patient/appointment/consultation/vitals/auth/audit/report modules, database records and migration history. Keep old ODD records as historical evidence, not active setup instructions. Preserve installed environments and unrelated caches. Source recovery remains available in Git; deleted model/training files have no backup by explicit choice.
L4. Explicit external-path consent: user selected "También revisar la caché compartida" (project-and-inspect-huggingface-cache), allowing inspection only of the host's $HOME/.cache/huggingface/hub. After the exact three absolute directories and shared-project impact were shown, user selected "Sí, borrar también las tres cachés" (delete-project-training-and-three-listed-model-caches). Deletion grant is limited to backend/data/translation-training/ and these exact hub children: models--facebook--mms-1b-all; models--facebook--nllb-200-1.3B; models--facebook--nllb-200-distilled-600M. Do not delete the hub root, other cache entries, or environment files.
L5. Preflight: clean main at 8ed88df; created chore/remove-local-translation. Project training directory is a regular directory, no symlinks, 30 files, 7,478,074,356 bytes. Default backend/data/asr-training absent. No Python translation/ASR training worker process found. Shared authorized cache children contain respectively 3,878,568,787 / 5,505,152,675 / 4,943,002,296 regular-file bytes (snapshot symlinks excluded from sizes). Preserve backend/data/audit.enc and audit.enc.lock without reading their contents.
L6. Risk: item 1 (irreversible deletion of trained artifacts), item 3 (shared route/bootstrap/config/navigation wiring), item 5 (retiring optional local-ML dependency declarations). Independent verification is required; no automated tests are authorized. No old correction limit is reset by this removal request. Parent alone performs deletion; bounded writer may only edit explicitly allowed wiring/documentation files, never delete files, data, caches, migrations, dependencies installed in environments, or run maintenance commands.
L7. Review workload: broad, predominantly deletions of retired feature code. Frontend and backend are separate cohesive work units; neither is split into unusable fragments merely to meet an advisory line budget. No push, PR, merge, package uninstall, live paid API call, or database mutation is authorized.
L8. T1 implementation: bounded writer changed only App.tsx, app-shell.tsx, router.tsx and obsolete shell-test expectations. Parent removed three retired frontend feature directories, recording-store.ts, App.css and App.test.tsx after checking tracked ownership and absence of untracked additions. Clinical routes/guards and permission filtering unchanged. Frontend build and lint job-16 exit 0; existing lint/chunk warnings remain. Retired frontend-reference scan and git diff --check exit 0. No automated tests executed. Workload: 22 frontend files, 7 insertions and 2,188 deletions.
L9. Local commit boundary T1: 7c7c1fe, refactor(ui): retire local translation and training screens. Review slice is the retired frontend, predominantly deletions; it exceeds the advisory 400-line budget (2,220 including tracking). Next independent boundary is retired backend plus its setup docs. Delivery strategy remains local feature-branch commits only, no PR/chain/publishing authorization inferred. Source removal is intentionally layer-cohesive, not an assertion that a large deletion fits the advisory budget.
L10. T2 worker stopped with interaction_required before any edit because the sensitive-path safeguard denied reading backend/.env.example. Parent will not read, edit, delete, or access that file by another tool. T5 isolates this external authorization blocker; other authorized source retirement continues with that path explicitly excluded. This is not permission to bypass the safeguard, retry the denied read, reset correction budgets, or declare complete removal while T5 remains unresolved.
L11. New user request verbatim: "Ahora haz esta parte, tienes todos mis permisos para hacer y al final dime como quedara cada .env del backend y del frontend. Solo dimelo por aqui, no lo hagas en el code.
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
L12. S5 excludes edits to environment files; T5 is dropped by scope change, not completed or access-authorized. Keep all env-named files untouched and give configuration in chat. Complete removal T1-T4 first; then the separately tracked contextual voice translator is authorized. Broad user permission does not override native safeguards, expand external-path grants, or reset exhausted correction budgets.
L13. T2 implementation: bounded writer edited seven allowed bootstrap/router/settings/dependency/current-doc files, with all env-named files excluded. Parent deleted local ai modules, translation/asr-training modules, evaluation assets, templates/draft dataset and feature-only backend tests. In mixed health/config test files parent removed retired-feature cases/imports while retaining existing health and security checks; no tests added or executed. Historical mixed sprint/story docs are marked retired rather than treating old instructions as active. compileall succeeded; application import succeeded without reading environment files or connecting to the real database. Initial inspection helper assumed app.routes entries all had .path and failed on FastAPI's lazy _IncludedRouter; corrected only the inspection helper to use public app.openapi(), not application code. Public schema exposes 24 retained clinical/auth/health paths, no retired HTTP paths; no torch/transformers/numpy/soundfile modules loaded. Source comparison against 8ed88df shows no changes to clinical/auth/database/migration modules or clinical frontend features. Active retired-reference scan and git diff --check clean. No old-model corrective implementation cycle was resumed.
L14. T2 local slice boundary c47d640, refactor(backend): retire local speech models and training services; 89 files, 140 insertions and 10,492 deletions including generated workbook XML. Large deletion-focused review workload remains explicit, no PR/publishing strategy inferred. Environment files, clinical modules, migrations and audit data unchanged.
L15. T3 parent-only deletion completed after rechecking each exact authorized directory and its ancestors for symlinks, and confirming no training worker. Removed backend/data/translation-training/ plus the three specifically granted hub model directories. All four targets confirmed absent. Previously measured regular-file bytes removed: 21,804,798,114 (~21.8 GB logical size; no claim about filesystem-reclaimed blocks). Audit files retained identical inode/size/mtime; all other backend/data and hub entries preserved. No backups made, no model/data contents read, no installed packages or other external paths touched.
L16. T3 evidence-only local commit boundary 352425e, docs(maintenance): record authorized model artifact deletion. Actual deleted artifacts were ignored/unversioned; Git stores only authorization and preservation evidence. T4 performs one independent read-only verification of the removal boundaries and the observed checks before the replacement feature begins.
L17. Independent verifier returned S1 partial because translations:use remains in preserved RBAC and generated ignored backend/lingaia_backend.egg-info/requires.txt retains the old asr extra; S2/S4 met, S3 met from parent evidence, S5 met for untouched-file scope. Verification was static only; no independent runtime rerun. A broad verifier search unintentionally surfaced a fragment of audit.enc; parent did not receive/repeat the fragment or copy it into project records, and the file was not modified. No additional sensitive-file access authorized.
L18. Human cancelled the scope/continuation choice; neither exclusion acceptance nor a new two-round implementation continuation was granted. Current functional pipeline and four authorized model/artifact roots are removed, but final retirement closure remains blocked on disposition of RBAC/generated metadata. New contextual translator has not started. User asked: "A ver, acabaste con todo el retiro o no?"
L19. User instruction verbatim: "Elimina todo lo antiguo, sigue con eso". This selects elimination of the two remaining legacy artifacts, not the proposed exclusions. T6 implements this newly specified removal; T4 resumes after it. It is not a reset of old correction budgets or authorization to override a safeguard. The previously authorized contextual translator remains ordered after complete retirement.
L20. T6 scope: remove translations:use from the live permission catalog/default role assignments; retire only that permission and its role links through a new migration after 0012_nurse_workflow, never rewrite historical migrations or other permissions. Delete only generated ignored backend/lingaia_backend.egg-info after verifying ownership/no symlinks. Keep installed libraries, user/role rows, all clinical records, audit data, and all env-named files intact. Before any online migration require exact current-head/local-target checks, narrow RBAC backup and a recovery path; stop if the target cannot be established. No package uninstall or new correction allowance.
L21. T6 code: removed the obsolete permission from DEFAULT_PERMISSIONS and the Physician tuple (Administrator derives from the catalog); removed only obsolete existing-test assertions and kept clinical/security assertions. Added 0013_retire_translation_perm after the exact parent 0012_nurse_workflow; upgrade deletes only the obsolete permission's role links then the permission, and downgrade blocks automatic privilege restoration. README documents backup and explicit recovery. New independent static review mx95pedx-r-u9gx found no actionable code/scope defect; operational work was correctly left pending, not a new correction cycle.
L22. T6 operations: parent confirmed generated ignored egg-info name/ownership, exact five regular generated files, no symlinks/untracked source, and deleted only backend/lingaia_backend.egg-info. compileall, offline PostgreSQL migration SQL, application import after deletion, 24 retained public HTTP paths, and runtime catalog/default-role absence all observed successfully. No automated tests run. Parent then used the application's normal runtime settings without displaying credentials or inspecting/modifying env files through file tools. Required local-development PostgreSQL localhost/lingaia and exact current revision 0012_nurse_workflow; used one REPEATABLE READ transaction with version-row lock and 5s lock timeout. Validated mode-0600 narrow backup data/maintenance/retired-permission-2e169eb1e79b43078467f5b6c6716975.json (SHA256 26e3b2013d1829735e8a3629aa5917aa9a1adae43b19aece18879a5d6eb70131); no clinical dump. Applied the reviewed migration and revision stamp transactionally: removed 1 permission and 2 role links, committed head 0013_retire_translation_perm, and verified remaining permissions/role links plus clinical/user table counts unchanged. This newly explicit authorization supersedes L7's no-database-mutation scope only for this exact retired permission; all other data preservation and native safeguards remain binding.
L23. Final residual security/maintenance slice 739b2b7, refactor(auth): retire obsolete translation permission (56 additions/14 deletions including tracking). T4 closure: initial independent partial findings are now concretely removed by the newly user-authorized T6, whose separate independent code review had no actionable findings and whose operational prerequisites/checks were observed by the parent. Runtime translation/training code, four authorized model/artifact roots, legacy runtime/stored permission and generated old package metadata are retired. Historical migrations and ODD/sprint records remain as history, not active functionality. Environment files and unrelated clinical/authorization state preserved. No tests, dependency uninstall, publishing, or paid API call performed. The original clinical-translator implementation is now eligible to proceed in its own feature document.

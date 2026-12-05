# Datasetes lingüísticos (API)

La API permite a un usuario activo con el rol exacto `Administrator` importar y consultar corpus de Quechua (`qu`), Guaraní (`gn`) y Aymara (`ay`). `Administrative staff` y los roles clínicos no tienen acceso.

## Uso

- `GET /datasets` devuelve `{ "items": [...] }` con los resúmenes disponibles.
- `POST /datasets` acepta JSON `{ "language": "qu", "filename": "quechua.csv", "csv_text": "..." }` y responde `201` con el resumen creado.
- El estado `simulated` significa que la importación se guardó; no se ejecutó entrenamiento ni se conectó a ningún proveedor de traducción.

El nombre se deriva del nombre base seguro del archivo `.csv`; no se usa ninguna ruta del sistema de archivos. CSV debe estar codificado en UTF-8 (se admite BOM), separado por coma o punto y coma, y llevar `texto_origen` y `texto_espanol`. `audio_path` es opcional y queda almacenado como metadato inerte: nunca se abre, solicita ni ejecuta. Excel debe exportarse como CSV UTF-8; XLS/XLSX binario no se admite. En el modal se puede seleccionar el archivo o arrastrar un CSV al área de carga. La vista previa informa cuántas filas tienen `audio_path` no vacío; son referencias del CSV, no archivos de audio cargados.

Se aceptan campos entrecomillados, comillas escapadas y saltos de línea dentro de campos. Las filas completamente vacías se ignoran. Se rechaza el archivo completo, sin insertar datos parciales, si el encabezado no es válido, falta uno de los textos, o se exceden los límites: 5.000 filas, 2 MiB, 4.000 caracteres por texto, 1.000 por `audio_path` y 160 para el nombre de archivo. Los conteos son filas válidas y palabras de origen separadas por espacios.

## Persistencia y migración

Los datos se almacenan en `datasets` y `dataset_examples`; ejemplos permanecen disponibles para una futura función de recuperación, todavía no integrada con traducción. La revisión aditiva `0016_admin_datasets` sigue a `0015_standalone_translator`. Aplique migraciones solo mediante el proceso de despliegue autorizado; esta documentación no aplica migraciones a bases de datos.

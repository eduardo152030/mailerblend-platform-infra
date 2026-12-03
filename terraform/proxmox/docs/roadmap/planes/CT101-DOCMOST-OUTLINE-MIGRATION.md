# CT101 — Migración de Docmost a Outline

Estado **DONE** el 03/12/2026 (Europe/Madrid). Trabajo de la Fase 7,
plataforma privada de conocimiento CT633–635.

- Rama `ops/docmost-ct101-outline-migration`, worktree dedicado
  `/tmp/mailerblend-docmost-ct101-migration`, base
  `c0a2f46d2a3779c3a243ccdfcbad56360af5b717`.
- Entrega documental en [PR #172](https://github.com/eduardo152030/mailerblend-platform-infra/pull/172).
- Flujo híbrido consultado en el [PR #166](https://github.com/eduardo152030/mailerblend-platform-infra/pull/166),
  HEAD verificado `489b114a5ae837cf0951bc6abdcaf24dcc30902a`.
- El propietario autorizó autenticar al administrador existente por Dex,
  provisionar las diez colecciones privadas y dar edición al Content Agent
  exclusivamente en esas colecciones para la migración. No se autorizaron
  modificaciones a CT101 ni a otras colecciones.

## Evidencia operativa

- Docmost 0.23.2. Checkpoint de origen de 92 páginas, 27 relaciones de
  jerarquía, 281 bloques de código, 51 tablas y seis PNG de 516.077 bytes
  en total. Los registros sin cuerpo persisten en el inventario.
- El manifiesto y la extracción están en el almacén local del operador
  `~/.local/state/docmost-ct101-migration/`. Los datos privados y las
  credenciales quedan fuera de Git.
- El administrador de Outline coincide con el miembro directo de los diez
  espacios. El grupo de Product Management contiene esa misma identidad.
  Las colecciones se verificaron con permiso general nulo y compartición
  desactivada. El Content Agent conserva su rol global de miembro.
- Los seis archivos originales se recuperaron en solo lectura y tienen
  SHA-256 calculado. El criterio de validación exige comprobar también
  sus bytes recuperados del destino.

## Criterios de cierre

Reconciliar el contenido y la jerarquía, comprobar los adjuntos y diagramas,
revisar las publicaciones con API y navegador, y repetir la operación sin
duplicados ni nuevas revisiones. Registrar redacciones autorizadas y
excepciones de conservación antes de declarar la aceptación técnica.

## Resultado de la publicación

- 10 colecciones privadas, 92 documentos de origen y cero documentos
  organizadores nuevos. Verificados por API los conjuntos de UUID por
  colección, las 27 relaciones y las revisiones. Dos lecturas finales
  conservaron los 92 UUID, revisiones y hashes de texto.
- 281 bloques de código y 51 tablas reconciliados en la representación
  Markdown de Outline. La verificación visual cubrió 18 páginas prioritarias.
  Los cuatro registros sin cuerpo original se publicaron con procedencia.
- Seis PNG originales descargados desde Outline y comparados con SHA-256.
  Los bloques Mermaid conservan su fuente. Se reconstruyeron tres secuencias
  en PlantUML, con PNG y fuente .puml, y la repetición devolvió `unchanged`.
  Un flujo Mermaid se publicó como diagrama nativo Draw.io, con
  `files.create` HTTP 200 y reapertura comprobada en el editor.
- Se documentaron tres redacciones conservadoras de posibles credenciales.
  El contenido original permanece protegido en Docmost. Las trece páginas
  de infraestructura incluyen notas de vigencia y referencias versionadas.
  Tres menciones a páginas de Docmost tienen enlaces equivalentes en Outline.
- El informe privado por colección y página, el manifiesto actualizado y
  las evidencias de navegador están en el almacén local del operador.

En el cierre técnico inicial quedaron pendientes la revisión editorial y
la comprobación visual de las páginas restantes.
Las fuentes Mermaid restantes siguen disponibles para edición de su código.
No se crearon privilegios globales nuevos ni se modificó infraestructura.
La comprobación inicial de alcance creó dos borradores vacíos en la cuenta
del Content Agent, fuera de las diez colecciones. En la primera intervención se conservaron y quedaron excluidos de los
totales de migración.

## Cierre editorial y visual · 03/12/2026

Ronda de cierre desde `786f2327c60b6187d96bcc981f4b63458b346500` en la
misma rama y el mismo worktree. El propietario autorizó la organización
editorial y gráfica, la eliminación de los dos borradores de comprobación
y la integración del PR tras verificar los controles obligatorios.

- Nueve índices temáticos con enlaces verificados en Chromium. Gestifix
  mantiene su única página como entrada directa. Los 92 UUID originales
  y sus 27 relaciones se conservaron. Se revisó el renderizado de las 92
  páginas. Se restauraron dos identificadores de columnas omitidos en
  el renderizado de una página NocoDB.
- Los 26 bloques del inventario gráfico quedan reconciliados: 21
  representaciones Draw.io con SVG persistido, XML extraíble y reapertura
  verificada en CT634, cuatro PlantUML con PNG y fuente .puml, y un bloque
  vacío conservado como excepción sin gráfico. Las representaciones
  incluyen una reconstrucción de un flujo ASCII de seis cajas que venía
  etiquetado como Mermaid. Se conservaron las fuentes originales.
- Se mantuvieron las notas de vigencia de las 13 páginas de
  infraestructura. Se contrastaron aprovisionamiento, borde TLS,
  monitorización y CRM con el inventario IaC y sus runbooks vigentes.
- Dos comprobaciones por API conservaron los UUID, revisiones y hashes
  de las 92 páginas y los nueve índices. Se reconciliaron los 281
  bloques de código, las 51 tablas y los seis SHA-256 de los PNG.
- Se verificaron las diez colecciones privadas y los accesos nominales
  autorizados. Se eliminaron únicamente los dos borradores de comprobación
  tras verificar UUID, autor, hora de creación, revisión inicial y que
  seguían vacíos y fuera de las colecciones.
- Evidencia privada del operador: `informe.md`, `manifest.json`,
  `mermaid-closeout.json`, `visual-closeout.json` e
  `index-browser-evidence.json`. CT101 permanece operativo.

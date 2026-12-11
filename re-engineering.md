# Re-engineering de brainia

Documento vivo. Recoge cómo se va a rehacer brainia para que se use, y se alimenta
entre sesiones. Cada sesión lee esto primero, actualiza lo que cambió y deja su entrada
en el registro del final. Lo que no esté escrito aquí no se da por decidido.

Estado: **diseño abierto, nada implementado.** Última actualización: sesión 1.

## Por qué

El stack tiene tres módulos que se instalan por separado: [harnessing](harnessing/README.md),
[devaing](devaing/README.md) y [brainia](brainia/README.md). Un caso real mostró que la
parte útil para alguien que no programa no depende de brainia tal como está.

**El caso.** Un profesional autónomo de servicios, sin perfil técnico, usó solo la
doctrina de harnessing y una entrevista tipo "grill me" para entender cómo trabaja. El
resultado fue un árbol de carpetas con `.md` anidados y heredables, sincronizado en un
Drive. Un asistente conectado a esa carpeta lo lee y funciona como su asistente.

```
AI/                          raíz: pointer y reglas generales
  autonomo/                  frente del negocio
    <lugar>/                 proyecto
    crecimiento/             proyecto
  finanzas-personales/       otro frente, separado
```

Lo que enseña el caso:

- El esqueleto de capas funciona para un usuario no técnico.
- El árbol contiene solo `.md` de memoria y contexto del negocio. Los datos son hojas
  de cálculo y otros archivos que el árbol referencia, no contiene.
- **Ese árbol ya es un vault** en el sentido de brainia: el conocimiento `.md` vive en
  la estructura y apunta a las fuentes, que están en otro sitio. Lo que no tiene es la
  maquinaria alrededor (Obsidian, git, rutinas, skills).
- Brainia no intervino, y no podía: su instalación asume shell, git y un directorio local.
- Lo montó una persona que conoce el repo, dándole instrucciones al asistente. Hoy el
  repo no le dice a un agente por dónde empezar si solo le pasan el link.

## El problema que resuelve este trabajo

1. **Dar el link de buistack a un asistente y que funcione** con pocas instrucciones.
2. **Que arme la memoria de la persona** (el árbol de contexto, o un vault) desde una
   entrevista, sin que el usuario sepa qué es una capa.
3. **Que brainia se use.** Hoy es el módulo más grande y el de más fricción de
   instalación. Se desconoce quién lo usa fuera de su autor.

## Decisiones tomadas

| # | Decisión | Razón |
|---|---|---|
| D1 | Buistack es un contenedor de productos. La raíz es catálogo y punto de entrada, no instalador | Estructuralmente ya es un monorepo con marketplace. Falta que la raíz se comporte como tal |
| D2 | La doctrina se queda en harnessing. No se mueve a brainia | Alcanza a todo lo que se hace con un agente, no solo al vault. Moverla rompe "sugerir, nunca requerir" y la regla de elegir la capa por alcance |
| D3 | El grill y la creación del árbol de contexto son responsabilidad de brainia | Montar los frentes de una persona es el trabajo de brainia. Harnessing declara el contrato de capas, brainia lo rellena para un humano |
| D4 | Brainia necesita un **modo ligero**: produce el vault como árbol de `.md`, sin shell, git ni Obsidian | Sin él, el usuario del caso no puede usar brainia |
| D5 | El punto de entrada para agentes enruta por necesidad y no arranca por ningún instalador | Lo contrario deja a quien no tiene shell sin ruta |
| D6 | El vault es la estructura de `.md`. Obsidian es un visor opcional que se instala o no, y el vault es el mismo | Ninguna regla del vault depende del programa. `SETUP.md` ya lo marca como "recommended (optional)", pero `AGENTS.md` y `SETUP.md` abren presentándolo como parte del motor |
| D7 | El modo ligero y el modo completo deben ser el mismo vault, de modo que pasar de uno a otro sea añadir maquinaria (git, rutinas, skills, Obsidian) y no reorganizar. **Es una meta, no un hecho**: el árbol del caso cumple una parte del modelo de brainia (conocimiento `.md` que apunta a fuentes externas) y se aparta en otra (ver P8) | Corregido tras leer `AGENTS.md`: brainia separa instrucciones y conocimiento, y el árbol del caso los mezcla en las mismas carpetas |

## Arquitectura objetivo

| Capa | Papel |
|---|---|
| Raíz de buistack | Catálogo y router para agentes: qué quieres hacer, a qué producto ir |
| [harnessing](harnessing/README.md) | Doctrina y contrato de capas. Sin cambios de fondo |
| [devaing](devaing/README.md) | Construir software |
| [brainia](brainia/README.md) | Sistema operativo del humano: grill y vault de `.md`. La maquinaria (git, rutinas, skills, Obsidian) se añade encima del mismo vault |

Cómo funcionaría el caso de uso: el agente lee la raíz, ve que la necesidad es organizar
el trabajo o la vida de una persona, y va a brainia en modo ligero. Si el entorno tiene
shell y la persona quiere captura, rutinas o memoria entre frentes, el agente ofrece
añadir esa maquinaria en una línea, sobre el mismo vault. Si ya existe una instancia de
brainia, la usa y no crea una paralela.

## Especificación de niveles del árbol

Es la pieza que sostiene todo lo demás: el grill existe para rellenarla. Versión para
una persona, sin el nivel de workspace (se refiere a la máquina y no aplica aquí). El
contrato general está en [harnessing/structure/README.md](harnessing/structure/README.md).

| Nivel | Guarda | Nunca guarda | Hereda de |
|---|---|---|---|
| Raíz `AI/` | Quién es la persona, idioma y tono, reglas válidas para todo (incluye qué datos no entran en el árbol), orden de lectura: raíz, frente, proyecto | Detalle de un negocio o de un proyecto | nada |
| Frente | Qué es el dominio, su vocabulario, sus restricciones, las tareas recurrentes que tiene | Lo que solo aplica a un proyecto. Nada que ya diga la raíz | raíz |
| Proyecto | Estado actual, decisiones tomadas, pendientes puntuales, lo específico del lugar o del caso | Reglas que valdrían para todo el frente | raíz y frente |

Reglas de herencia, tomadas de la [doctrina](harnessing/doctrine/universal.md):

- El nivel se elige por hasta dónde llega la regla, no por comodidad al escribir.
- Un nivel nunca repite al de arriba. La copia envejece sin que nadie lo note.
- Un frente no hereda de otro frente.
- Un hallazgo se escribe cuando aparece, en el nivel que alcanza.

**Herencia fuera de Claude Code.** Cargar el `CLAUDE.md` del directorio y de sus padres es
una mecánica de Claude Code. Con un asistente que lee un Drive, nadie carga los padres:
el asistente lo hace porque una instrucción se lo dice. Eso es instrucción, no
cumplimiento, y nada avisa si se la salta. Por eso cada archivo debe decir que se lea
primero el padre, y la raíz debe fijar el orden. Se prueba con una pregunta que solo se
responda bien si se leyó el padre.

## Pendiente de decidir

| # | Pregunta | Inclinación actual |
|---|---|---|
| P1 | Nombres de archivo por nivel. Harnessing usa `CONTEXT.md` y `AGENTS.md`, con `CLAUDE.md` como cascarón | Un único `CONTEXT.md` por nivel en el modo ligero, porque quien usa Drive no usa Claude Code. Distinto del contrato de harnessing, hay que justificarlo |
| P2 | Quién es la fuente de las plantillas de capas, harnessing o brainia | Evitar duplicarlas: el repo ya sufre con copias que se desincronizan. Brainia debe valerse sola si harnessing no está |
| P3 | Dónde viven los pendientes puntuales en el modo ligero | Un `.md` de pendientes por frente. Brainia ya tiene `TO-DO.md` y soporte de Obsidian Tasks para el modo completo |
| P4 | Qué pasa con las tareas recurrentes: skill por frente con prompt, tools y datos | Plantilla de skill de tarea. Hoy esas skills solo existen en brainia y devaing |
| P5 | Permiso de escritura del asistente sobre la carpeta. Si solo lee, los hallazgos no vuelven al árbol | Depende del conector. Definir qué puede tocar y proteger los archivos de enrutado de la raíz |
| P6 | Qué hacer con el tamaño actual de brainia: 12 skills core, 7 workers, adaptaciones a cuatro superficies | Recortar las adaptaciones a runtimes que nadie usa, antes de decidir si el módulo sigue |
| P7 | El grill frente al diseño del onboarding de brainia. El onboarding actual es deliberadamente mínimo: una pregunta abierta, pocas preguntas, "no un formulario", y la ocupación es opcional y no condiciona nada. Los frentes se detectan del sistema de archivos ("never from a job interview"). Un grill que entrevista el proceso de trabajo va en sentido contrario | **Tensión real, no compatibilidad.** Inclinación: el grill es una skill aparte y opcional que la persona invoca, y el onboarding sigue siendo mínimo. Nada se bloquea ni se recorta según lo que el grill averigüe. Decisión del autor |
| P8 | Forma del vault y reparto instrucciones/conocimiento. Brainia separa por tipo y por lector: las instrucciones para agentes (`AGENTS.md`, `CLAUDE.md`) viven fuera del vault, en la carpeta que instruyen; el conocimiento `.md` privado vive en `vault/` (`me/`, `fronts/`, `projects/`, `inbox/`, `cross/`); las fuentes se quedan en la carpeta hermana y el vault las cita. El caso agrupa por frente y mezcla en las mismas carpetas instrucciones y memoria | Sin decidir. Las fuentes por puntero coinciden con brainia; el resto no. Es la diferencia real y condiciona D7 |
| P9 | Enlaces del vault. 16 archivos de brainia usan `[[...]]`, y `worker-file-ops` exige `[[path/to/file\|Display Name]]`. Las tareas usan el formato de emojis de Obsidian Tasks, y las skills piden frontmatter "Obsidian-compatible" | Los enlaces markdown normales sirven en cualquier visor y los valida el lint del repo. El formato de tareas se lee como texto plano, así que puede quedarse. Cambiar los enlaces implica tocar un agente, no solo texto |
| P10 | Acceso del asistente a las fuentes. Si el asistente solo ve la carpeta del árbol y las hojas de cálculo están fuera, ve los punteros pero no abre los archivos | Sin confirmar en el caso. `front-sync` ya fija una regla útil: la carpeta hermana es de solo lectura y el vault nunca recibe sus archivos de trabajo. Definir en la raíz qué fuentes puede abrir y cuáles solo referencia |
| P11 | Obsidian aparece como parte del motor en más sitios de lo que se creía: `AGENTS.md` y `SETUP.md` ("Cognition + Obsidian + Git"), el mensaje de bienvenida del onboarding ("Claude + Obsidian + Git"), su cierre ("Searchable in Obsidian") y el nombre de la nota de proyecto ("because Obsidian labels graph nodes by file name") | Reescribirlo como visor opcional. Son cambios de texto en varios archivos, no de lógica |
| P12 | Entidades que cruzan frentes (personas, organizaciones, clientes, conceptos). Un árbol es una jerarquía y una entidad pertenece a varios frentes. **Lo que ya existe:** para personas, una ficha canónica en `vault/fronts/people/` y la regla de que las notas de un proyecto enlazan a la ficha en vez de repetirla (`AGENTS.md`). Para organizaciones, solo notas `competitive-<company-slug>.md` por proyecto y limitadas a la lista de vigilancia. `vault/cross/` recibe patrones, marcos consolidados y hallazgos por stack, no entidades. La comprobación de si una persona existe es por nombre de archivo (`<firstname-lastname>.md`), sin alias: dos personas homónimas se fusionan y dos grafías de una misma persona se duplican | Generalizar la regla que ya existe para personas: una nota canónica por entidad con tipo y alias; resolución por nombre o alias antes de crear; un índice de entidades que el asistente lea sin Obsidian; una revisión periódica de duplicados y menciones sin enlazar. Depende de P9 |
| P13 | Fichas de personas. **La creación automática ya existe:** el agente `brief-people-updater` crea o actualiza fichas tras los team briefs y el procesamiento de reuniones, y las fichas suben de nivel solas según el número de menciones (1 mención: esbozo; 3 o más: moderada; 8 o más o reunión directa: completa). Tiene límites explícitos: no sobrescribir, sin información privada, sin juicios negativos, "nada que no compartirías con la persona", y cada observación lleva fuente y confianza. `braindump` no crea fichas de personas. Lo que falta es decidir qué hace el modo ligero | En el modo ligero, apagado por defecto. Si se activa, el asistente propone y el usuario confirma, como ya hace `front-sync` con sus promociones. Las fichas de terceros de los que se guardan datos sensibles quedan fuera, tal como dice ya `AGENTS.md` para registros de pacientes |
| P14 | Frontera de escritura y puntero del contenedor. El onboarding no escribe el `AGENTS.md` de la raíz del contenedor que dice dónde está el vault: lo añade el usuario a mano. Una sesión de brainia solo puede escribir dentro de `vault/`, con un hook que solo existe en Claude Code. Brainia nombra su propio hueco conocido: un agente sin archivo de instrucciones local que cargue solo no tiene sitio cargado y no versionado. Es el caso del asistente conectado a un Drive | Para "doy el link y funciona", el puntero de la raíz tiene que poder crearlo el agente. Decidir qué puede escribir y dónde en el modo ligero, y reconocer que sin hook la frontera es solo instrucción |
| P15 | Actualizaciones sin git. Hoy la instancia es una copia del framework y se actualiza con `brainia-update.sh` (bash, git y red) o con `update-brainia`, que también usa git. Un usuario del modo ligero, sin shell, no puede recibir mejoras | Sin decidir. Opciones: que el modo ligero no sea una copia sino un puntero al framework; o aceptar que se actualiza volviendo a pedirle al agente que regenere desde el repo. Decidir junto con P2 |
| P16 | Higiene previa: las incoherencias y el residuo de COG de la sección "Hallazgos" (URL de upstream, lista de archivos de la skill de actualización, ejemplos con nombres concretos, marcadores `[CUSTOMIZE]`) | Arreglarlas antes de presentar brainia a nadie más. Son cambios pequeños y de texto en su mayoría |

## Hallazgos de la lectura completa de brainia

Resultado de leer las skills y los archivos de instalación enteros. Cada punto dice si
lo comprobé yo en el código o si es lo que reportó un agente de lectura y no lo he
contrastado.

**Entidades**
- Ninguna skill resuelve entidades. La comprobación de existencia es por nombre de archivo
  (fichas de personas), por búsqueda de texto (`scout`, por dominio o nombre de
  herramienta) o no está especificada (frameworks, marcadores y notas relacionadas en
  `knowledge-consolidation` y `url-dump`). Reportado por agentes.
- `meeting-transcript` guarda los participantes como nombres en texto plano y no enlaza ni
  crea fichas. Comprobado: no contiene ninguna referencia a `people` ni a
  `brief-people-updater`. Pero `AGENTS.md` lista a ese agente como llamado "tras el
  procesamiento de reuniones": la documentación dice más que el código.
- Las fichas de personas se encuentran solo por la convención `<nombre>-<apellido>.md`;
  no hay índice ni búsqueda. Comprobado en `vault/fronts/people/README.md`.

**Obsidian**
- Ninguna skill necesita el programa. Lo que hay es sintaxis: enlaces `[[...]]`
  (`knowledge-consolidation`, `braindump`, `url-dump`, `worker-file-ops`) y el formato
  de tareas con emoji (`braindump`, `daily-brief`, `weekly-checkin`, `url-dump`). Sin
  Obsidian se leen como texto. Una excepción menor: la comprobación "internal links
  valid" de `url-dump` no tiene contra qué validar. Reportado por agentes.

**Qué funciona sin shell**
- Con solo un conector de archivos (más búsqueda web donde haga falta) son viables:
  `url-dump`, `scout`, `weekly-checkin` (si se le da la fecha) y el núcleo de
  `meeting-transcript`. Reportado por agentes.
- Piden shell: `knowledge-consolidation` (fecha, mover archivos a `vault/inbox/archive/`),
  `update-brainia`, `brainia-update.sh` e `install.py`. `install.py` copia la instancia
  con una copia de archivos que se podría hacer a mano, pero el hook, la edición de
  `~/.claude/settings.json` y `git init` no. Comprobado en la cabecera de `install.py`.
- Registrar el hook `guard-vault-writes.py` no forma parte del instalador. Comprobado
  (`install.py`, cabecera).

**Incoherencias dentro de brainia** (higiene previa a cualquier rediseño)
- `SETUP.md` ("Method 3") añade como `upstream` el repo `huytieu/COG-second-brain`; el
  script de actualización apunta por defecto a buistack. Comprobado.
- La skill `update-brainia` dice que `06-templates/` es contenido del usuario que nunca se
  toca, pero `brainia-update.sh` sobrescribe `06-templates/people-profile-template.md` y
  `vault/fronts/people/README.md`. Comprobado.
- La lista de archivos de framework de esa skill no incluye `.claude/agents/`, los packs
  de `fronts/` ni `hooks/`. Comprobado en el extracto leído; `AGENTS.md` dice que se
  actualizan.
- El modo equipo de varias skills escribe en el scratchpad, que el hook de frontera de
  escritura deniega en una sesión del cerebro. `AGENTS.md` lo reconoce ("a skill runs
  solo"), pero las skills no lo dicen. Reportado por agentes, coherente con lo que leí
  en `AGENTS.md`.
- `daily-brief` no lee `MY-INTEGRATIONS.md` aunque `AGENTS.md` pide consultarlo antes de
  usar integraciones. Reportado por un agente, no comprobado.
- `SETUP.md` usa `Brain/` y `brainia-<tunombre>` para nombrar lo mismo. Reportado.

**Residuo del autor y de COG** (afecta a que lo use otra persona)
- `comprehensive-analysis` trae marcadores `[CUSTOMIZE: your-org/your-repo]` y consultas
  de PostHog y Linear. Comprobado en la lectura parcial.
- El onboarding usa `Flotti.md` como ejemplo de nota de proyecto. Comprobado.
- `auto-research` dice "5-7 hilos" y lista 8, incluye un hilo fijo "porque el usuario lo
  quiere" y ejemplos con productos concretos. Reportado por un agente, no comprobado.

## Restricciones que no se negocian

- **Sugerir, nunca requerir.** Ningún módulo falla porque otro esté ausente.
- **El repo es público.** Los casos entran anonimizados y genéricos. Nada de un usuario
  concreto en ningún blob, mensaje o tag.
- **El contexto tiene presupuesto.** Cada descripción de skill nueva gasta el tope
  compartido que aplica el gate. Se empieza por plantillas y documentos, que no cargan
  nada, y se limita a una skill nueva.
- **Versiones por módulo.** Un cambio en brainia no sube la versión de otro módulo.
- **Datos de terceros.** El árbol guarda contexto del negocio, nunca datos de personas
  atendidas. La plantilla de raíz lo dice. Las fuentes (hojas de cálculo, archivos) se
  referencian desde el árbol y viven fuera de él. Si el trabajo toca datos sensibles de
  terceros, hay que acotar el acceso del asistente a la carpeta del árbol y nada más.

## Orden de trabajo propuesto

1. Raíz como catálogo con router para agentes (D1, D5).
2. Especificación de niveles aterrizada como documento de brainia (la tabla de arriba,
   con P1 decidida).
3. Decidir la forma del vault (P8), los enlaces (P9) y las entidades que cruzan frentes (P12), porque el modo ligero se apoya en las tres.
4. Modo ligero de brainia con el grill como onboarding (D3, D4, D7, P7).
5. Reescribir la presentación de Obsidian como visor opcional (D6, P11).
6. Decidir la fuente de las plantillas (P2).
7. Plantilla de skill de tarea recurrente (P4) y lugar de pendientes (P3).
8. Revisar el tamaño de brainia (P6).

## Lo que no se sabe

- **Quién usa brainia hoy.** No hay datos de uso en el repo. El historial muestra
  actividad de su autor, no adopción.
- **Cómo organiza gstack, la referencia que se citó.** No se verificó. La idea que sirve
  es la de escaparate y producto, no su estructura literal.
- **Lo que se leyó de brainia y lo que no.**
  - Leído por mí: `front-sync` entero; `onboarding` hasta la integración de servicios;
    `braindump` (clasificación, destino y vigilancia); `brief-people-updater`; las
    secciones de personas, vault y frontera de escritura de `AGENTS.md`; las cabeceras de
    `install.py` y de `brainia-update.sh`.
  - Leído entero por agentes (reportes, con las citas contrastadas solo en parte, ver
    "Hallazgos"): `knowledge-consolidation`, `weekly-checkin`, `daily-brief`, `url-dump`,
    `scout`, `auto-research`, `meeting-transcript`, `update-brainia`, `install.py`,
    `SETUP.md`, `brainia-update.sh`, `guard-vault-writes.py`, el instalador global, los
    README de vault y de personas, la plantilla de frente y de persona.
  - Sin leer: el resto del `onboarding` (desde la integración de servicios) y del
    `braindump`; `comprehensive-analysis`; `guard-bulk-extraction.py`; los tests de hooks;
    las adaptaciones de Gemini, Kiro y Cursor; las skills de harnessing y de devaing.
- **Qué hizo exactamente el usuario del caso con la entrevista.** La skill
  `office-hours` evalúa ideas y no está pensada para diagnosticar un negocio que ya
  existe. Falta ver el contenido de lo que produjo para saber qué replicar.

## Registro de sesiones

### Sesión 1

- Se analizaron dos reels sobre "carpetas en vez de agentes" frente a buistack. Coinciden
  en lo esencial con el modelo de capas, pero omiten que una carpeta es instrucción y no
  cumplimiento. Buistack lo resuelve con hooks y un gate.
- Se estudió el caso del autónomo. Condujo a D1 a D5.
- Se descartó mover la doctrina a brainia (D2) y se descartó que la ruta sin shell viva
  en la raíz. Vive dentro de brainia, como modo ligero.
- Se definió la especificación de niveles y las preguntas abiertas.
- Se aclaró que el árbol del caso ya es un vault: `.md` que apuntan a fuentes externas,
  como en brainia. Eso eliminó una tensión que se había planteado de más (D7) y dejó
  como diferencia real la forma de agrupar (P8).
- Se acordó que Obsidian es un visor opcional y el vault es el mismo con o sin él (D6).
  Se revisó el código: ninguna skill depende del programa, pero la presentación en
  `AGENTS.md` y `SETUP.md`, los `[[...]]` y el formato de tareas sí lo asumen (P9, P11).
- Se identificó el límite del árbol: una jerarquía no representa entidades que
  pertenecen a varios frentes. Quedó como P12 (con cuatro piezas de inclinación) y P13
  (fichas de personas opcionales en el modo ligero).
- **Corrección tras leer el código de brainia.** Varias afirmaciones previas eran más
  optimistas de lo que el código dice: el árbol del caso no es todavía "el vault" de
  brainia, porque brainia separa instrucciones y conocimiento (D7 pasó a meta, P8 se
  reescribió); la creación automática de fichas de personas ya existe (P13); la
  organización solo tiene notas de vigilancia por proyecto, y la resolución de personas
  es por nombre de archivo sin alias (P12); el grill choca con el diseño mínimo del
  onboarding (P7); Obsidian aparece en más sitios (P11); y el puntero de la raíz del
  contenedor no lo escribe el onboarding (P14).
- Lectura completa de las skills y de la instalación de brainia, repartida en tres
  agentes con preguntas abiertas. Se añadió la sección "Hallazgos", con cada punto
  marcado como comprobado o reportado. Lo más relevante para el rediseño: ninguna skill
  resuelve entidades, Obsidian es solo sintaxis, el modo ligero es viable para captura y
  revisión pero no para actualizar, y brainia arrastra incoherencias y residuo de su
  origen (COG) que un usuario nuevo notaría.
- Sin implementar nada en brainia. Este archivo es lo único creado.

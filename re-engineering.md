# Re-engineering de buistack, con brainia al centro

El objetivo es que brainia se use, pero el trabajo toca los tres módulos y la raíz: la
entrada para agentes, la doctrina de harnessing frente a devaing (P23, cerrada por D14) y el gate. Por eso
vive en la raíz y no dentro de `brainia/`.

Documento vivo. Recoge cómo se va a rehacer brainia para que se use, y se alimenta
entre sesiones. Cada sesión lee esto primero, actualiza lo que cambió y deja su entrada
en el registro del final. Lo que no esté escrito aquí no se da por decidido.

Estado: **decisiones D1 a D36 tomadas; la sesión 1 implementó el recorte de contexto (paso 9, D12) y la raíz como catálogo para agentes (paso 1, D1 y D5); la etapa 1 de la sesión 2 implementó D18, D20, D22, D27 y D29 y parte de D23, D24 y D28, la etapa 2 el modo ligero de brainia (D17, D19, D21, D23, D24, D25 y D26) la etapa 3 el resto de D28 y D30 a D33 (brainia 6.0.0) y la etapa 4 D34 y D35 (`office-hours` en sala limpia con modo de diagnóstico, paquetes de rol retirados; brainia 6.1.0). La sesión 3 corrió la eval 2, que no pudo medir la delegación, e implementó D14 por decisión del dueño (devaing 1.3.0). La sesión 4 corrió la eval 3 y cerró D15: los roles no llevan `effort` y `low` solo se pide por encargo (ver D15 y el registro).** La versión vigente y lo último que cambió se leen en `brainia/BRAINIA-VERSION` y en `git log origin/main`; el registro del final cuenta cómo se llegó hasta aquí (ver "Cómo retomar").

### Sesión 5, continuación: de fronts a areas (D39)

- **Construido en la rama `brainia/areas`** por Faber, con el renombre en un script repetible, porque `main` avanzó cuatro veces durante el trabajo (PR #40, #41, #42 y #44) y se rehízo encima.
- **Testarossa actualizó y migró una copia de una instancia real en 6.2.2:** ningún archivo perdido, 52 reescritos, todos los enlaces del vault resuelven y la segunda ejecución no cambia nada. La migración tarda de 2 a 4 s. Encontró que el guard permitía recrear `vault/fronts/` después de migrar y que el script callaba sobre archivos de fuera de las notas que nombran la ruta vieja.
- **La revisión independiente encontró nueve fallos, uno que borraba notas:** con `areas` enlazada a `fronts`, el script tomaba el mismo archivo por dos copias iguales y borraba la única. También vaciaba carpetas ajenas a través de junctions de Windows, se trababa con una nota de solo lectura y tardaba minutos con imágenes incrustadas. Los dieciséis puntos de las dos revisiones se corrigieron en una ronda.
- **Lección:** la prueba sobre datos reales pasó entera y el fallo que borraba notas seguía ahí. Un script que mueve o borra archivos de una persona necesita las dos: datos reales y alguien que busque romperlo.
- **Límites.** Quien renombró la carpeta a mano recibe la lista de referencias, no su corrección. El script no edita lo que está fuera de la instancia. Python 3.8 no se ha ejecutado, y los archivos en la nube sin descargar solo se probaron con un simulacro.

### Sesión 5, continuación: una instancia sin carpeta `vault/` (D41)

- **Construido en dos mitades a la vez,** código y texto, cada una en su copia de trabajo, y unidas al final.
- **Dos revisiones independientes antes de fusionar,** una sobre la copia de una instancia real y otra buscando romperlo. La segunda encontró que retomar una mudanza interrumpida borraba un archivo de la persona cuando su carpeta se llamaba como una del framework salvo por las mayúsculas: en Windows son la misma carpeta y el script las comparaba como distintas. Cada hallazgo quedó como prueba.
- **Sin probar al cerrar la construcción:** Linux y macOS, Python 3.8 en ejecución, una sesión real de Claude Code después de volver a registrar los hooks, y una actualización interactiva rechazada a medias.
### Dirección de los módulos, conversada el 23 de diciembre de 2026 (D40)

- **Bases y oficios:** decidido, en [docs/adr/0001](docs/adr/0001-base-modules-and-trades.md). Construido: devaing exige harnessing y se instala con enlaces, brainia llega por defecto con `/harnessing-init`, y la forma de encontrar las notas está escrita una sola vez en harnessing.
- **devaing, por adelgazar.** El objetivo es que sea un complemento de harnessing para construir productos de software, liviano. Peso de las instrucciones medido ese día: `devaing-work` 6.518 palabras, `devaing-init` 8.134, frente a 798 de la doctrina condensada. Quitar lo que repetía de harnessing (devaing 2.0.0) bajó `devaing-work` unas 400 palabras: el peso está en sus propios pasos. El gasto total de una tarea no está medido. Con el producto congelado (D42) no se adelgaza. Idea que quedó sin decidir: que el riesgo decida el peso, que fases, épicas e issues sean opcionales y que queden dos comandos.

## Cómo retomar

Para la próxima sesión, sea en la nube o en un Claude Code local:

- **Rama:** partir de `main` actualizado y abrir una rama propia para el trabajo nuevo.
  La versión vigente de brainia se lee en `brainia/BRAINIA-VERSION` y lo que cambió, con
  `git log origin/main`; este documento no repite ninguna de las dos. Al terminar, la
  revisión adversarial la hace una sesión aparte, sobre el diff de esa rama contra `main`.
- **Paso pendiente:** las decisiones están cerradas (D1 a D36), las etapas 1 a 4 de la sesión 2 están
  hechas y la sesión 3 corrió la eval 2 e implementó D14 (devaing 1.3.0). Lo que queda abierto:
  el efecto de D14, que el arnés no puede medir porque una ejecución de un solo prompt no continúa
  un agente, y `medium` en código, que la eval 3 no probó. D15 está cerrada (sesión 4). Cómo correr el arnés (credenciales, pasos de
  Windows y de Linux o macOS, `--verify-checkers` y `--dry-run` antes de gastar) está en
  `harnessing/evals/doctrine/README.md`; el dueño autorizó hasta 20 USD para la eval 2 y las
  mediciones de D14 y D15, y van gastados 12,88 (eval 2, 0,78; eval 3, 12,10). Cada cambio, con el proceso de siempre: Faber
  construye, Testarossa y un revisor nuevo revisan todo el repo, el gate entero en local, PR y
  fusión. Límites conocidos del modo ligero, sin resolver: sin hook, la frontera de escritura y la
  de datos sensibles son instrucción; pasar de ligero a completo es manual; un asistente real sobre
  el vault ligero no se ha probado, solo el instalador y los textos; una instancia en 5.6.0 o
  antes necesita dos ejecuciones del actualizador para recibir lo nuevo (lo dicen `SETUP.md` y la
  skill `update-brainia`).
- **Tope de palabras de las skills:** lo que anuncian las skills instaladas tiene un tope
  de 1000 palabras en el gate, y estaba en 952 al medirlo en el commit `a325ea8`; con la etapa 2 el gate imprimía 980 y con la etapa 3, que retiró diez skills y seis agentes, imprimía 807 y con la etapa 4 imprime 814, 186 palabras de margen. El número
  vigente lo da el paso del gate que imprime "announced total" (el bloque en línea de
  `gate.yml` sobre la huella de contexto); cualquier descripción de skill nueva o más larga
  debe liberar palabras antes.
- **Antes de dar algo por hecho,** correr todo lo que corre el gate
  (`.github/workflows/gate.yml`), para que una sesión nueva no dependa de recordar cuál
  falta. Desde la raíz: `python3 devaing/scripts/gate/doc_lint.py`,
  `python3 -m unittest discover -s devaing/scripts/gate -p "test_*.py"` (pruebas de doc_lint),
  `python3 scripts/check_install_contract.py` y `python3 harnessing/install.py --help`.
  Desde `harnessing/hooks/`: `python3 test_guard_agent_dispatch.py` (pruebas del guardia de
  despacho, del hook de inyección y del instalador, con un HOME y un proyecto temporales: no
  dejan cambios en el árbol, y pasan sin agentes instalados). Desde `harnessing/evals/doctrine/`:
  `python3 -m unittest test_checks test_run` (la eval de la doctrina; necesitan el historial
  completo de git, no un clon superficial). Con `git fetch origin main` antes,
  `python3 scripts/check_plugin_version_bump.py origin/main` (si cambia un archivo de
  `harnessing/` o de `devaing/`, sube la versión de su `plugin.json`).
  Desde `devaing/`: `CI=true python3 scripts/check_integrity.py` (con `CI` no llama al
  `claude plugin list` real), `python3 -m unittest scripts.test_quick_validate`,
  `for s in skills/*/; do python3 -m scripts.quick_validate "$s"; done` (el validador de
  frontmatter sobre cada skill) y, tras `python3 -m pip install pyyaml`, otra vez
  `python3 -m unittest scripts.test_quick_validate` (con y sin PyYAML). Desde `brainia/`:
  `bash scripts/validate-agent-surface.sh` (manifiestos, documentos y paquetes de frentes),
  `python3 scripts/check_framework_files.py` (la lista del actualizador contra lo que git rastrea),
  `python3 -m unittest discover -s hooks` y, con `git fetch origin main` antes,
  `python3 scripts/check_version_bump.py origin/main`. Este último exige subir
  `BRAINIA-VERSION` si cambió un archivo que el actualizador distribuye; compara contra el
  árbol de trabajo, así que conviene correrlo antes de commitear. Faltan los bloques de
  Python en línea de `gate.yml` (manifiestos, huella de contexto, binarios y marcas de
  orden de bytes): se corren extrayendo cada bloque, el texto entre `python - <<'EOF'` y
  `EOF`, a un archivo y ejecutándolo desde la raíz. La lista de arriba debe seguir igual a
  la de `gate.yml`: si un paso se añade o se quita allí, se cambia aquí.
- **Lo que no viaja:** la instancia de la Prueba 1 vivía en una carpeta temporal de la
  sesión en la nube y ya no existe. Los hallazgos marcados como "reportado por agente" no
  se han comprobado a mano.
- **Privacidad:** el caso real se mantiene anónimo en este repositorio público. Ningún
  nombre, lugar ni dato suyo entra aquí.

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
- **Ese árbol cumple una parte del modelo de vault de brainia** (conocimiento `.md` que
  apunta a fuentes que están en otro sitio) **y se aparta en otras** (D13 fijó el modelo de brainia, ver P8): brainia
  trata un negocio propio como proyecto y no como frente, mantiene los proyectos planos y
  separa las instrucciones del conocimiento. Tampoco tiene la maquinaria alrededor
  (Obsidian, git, rutinas, skills).
- Brainia no intervino, y no podía: su instalación asume shell, git y un directorio local.
- Lo montó una persona que conoce el repo, dándole instrucciones al asistente. Hoy el
  repo no le dice a un agente por dónde empezar si solo le pasan el link.

## El problema que resuelve este trabajo

1. **Dar el link de buistack a un asistente y que funcione** con pocas instrucciones.
2. **Que arme la memoria de la persona** (el árbol de contexto, o un vault) desde una
   entrevista, sin que el usuario sepa qué es una capa.
3. **Que brainia se use.** Hoy es el módulo más grande y el de más fricción de
   instalación. Se desconoce quién lo usa fuera de su autor. La decisión de partida es
   ajustarlo, no rehacerlo (D8).

## Decisiones tomadas

| # | Decisión | Razón |
|---|---|---|
| D1 | Buistack es un contenedor de productos. La raíz es catálogo y punto de entrada, no instalador | Estructuralmente ya es un monorepo con marketplace. **Hecho:** el `README.md` de la raíz tiene la sección "If you are an agent given this link". Va en el README y no en un `AGENTS.md` raíz, porque el README es lo que lee un agente que recibe el link, y un `AGENTS.md` raíz lo cargaría cada sesión de quien trabaje en cualquier módulo |
| D2 | La doctrina se queda en harnessing. No se mueve a brainia | Alcanza a todo lo que se hace con un agente, no solo al vault. Moverla rompe "sugerir, nunca requerir" y la regla de elegir la capa por alcance |
| D3 | La creación del árbol de contexto a partir de una entrevista es responsabilidad de brainia. **Matiz tras leer el código:** brainia ya nombra a `grill-me` (externo, "if installed") como paso de su pipeline, así que lo que le toca poseer es el aterrizaje y el respaldo en línea, no necesariamente un grill propio (ver P7) | Montar los frentes de una persona es el trabajo de brainia. Harnessing declara el contrato de capas, brainia lo rellena para un humano |
| D4 | Brainia necesita un **modo ligero**: produce el vault como árbol de `.md`, sin shell, git ni Obsidian. Concretamente: no copia el framework entero a la instancia (la Prueba 1 midió 110 archivos para 14 de vault) y no instala la carta de mentor ni sus cuatro hilos salvo que la persona los pida | Sin él, el usuario del caso no puede usar brainia. La Prueba 1 mostró el tamaño de la instancia y la persona impuesta como los dos mayores estorbos |
| D5 | El punto de entrada para agentes enruta por necesidad y no arranca por ningún instalador | Lo contrario deja a quien no tiene shell sin ruta. **Hecho:** enruta por necesidad y por lo que permiten las herramientas del agente. Sin shell, da una ruta provisional (el árbol de `.md` del caso real) hasta que exista el modo ligero (paso 4); ver P24 |
| D6 | El vault es la estructura de `.md`. Obsidian es un visor opcional que se instala o no, y el vault es el mismo | Ninguna regla del vault depende del programa. `SETUP.md` ya lo marca como "recommended (optional)", pero `AGENTS.md` y `SETUP.md` abren presentándolo como parte del motor |
| D7 | El modo ligero y el modo completo deben ser el mismo vault, de modo que pasar de uno a otro sea añadir maquinaria (git, rutinas, skills, Obsidian) y no reorganizar. **Es una meta, no un hecho**: el árbol del caso cumple una parte del modelo de brainia (conocimiento `.md` que apunta a fuentes externas) y se aparta en otra (ver P8) | Corregido tras leer `AGENTS.md`: brainia separa instrucciones y conocimiento, y el árbol del caso los mezcla en las mismas carpetas |
| D8 | **Se ajusta brainia, no se rehace.** Se conserva el modelo (enrutado, separación de conocimiento y fuentes, citas, frontera de escritura, contrato del instalador). Se construye de cero solo el modo ligero y las plantillas de aterrizaje, y se recorta la periferia | La Prueba 1 mostró que el núcleo aguanta y que lo que falla son adiciones y recortes. Reabrir si un proyecto crece hasta no caber en una carpeta plana (P8) |
| D9 | Un negocio propio se modela como un proyecto plano en el vault, con un frente físico que guarda sus fuentes. No se añaden niveles dentro del proyecto por ahora | Es el patrón que brainia ya usa para el software, y el caso se mapeó sin doblarlo. D13 lo confirmó: ya no es provisional, y se reabre solo si un proyecto real necesita niveles internos |
| D10 | **Otros proyectos se citan como inspiración, nunca como fuente, y no se reutilizan sus skills ni su código Python.** Lo que se tome de una idea se reescribe desde cero. Mientras quede texto o código derivado, se conservan los avisos de copyright y de licencia que lo cubren | Da a buistack identidad propia y evita arrastrar el estilo, las marcas y el contenido de otros productos. Ver la sección "Procedencia y reutilización" para el inventario y la advertencia de licencia |
| D11 | **El criterio de diseño es el coste en contexto (tokens), no el alcance del producto.** No se busca monetizar ni cubrir más casos: se busca que lo que se carga siempre sea mínimo y que el resto se cargue solo cuando se necesita. Cada pieza nueva o heredada se mide contra eso | Es lo que el autor quiere optimizar. Y la medición mostró que el coste no está donde se suponía (ver "Coste en contexto") |
| D12 | **Tope de 770 palabras para lo siempre cargado de una sesión de brainia:** `CLAUDE.md` y `AGENTS.md` de la instancia, sumados. Se tomó de lo que pesaba la doctrina condensada de harnessing en ese momento (768 palabras; la condensada tiene su propio tope en el gate y se mide en 798 de 800, y los 770 son el tope de brainia) y equivale a unos 1.000 tokens. No incluye las descripciones de skills, que ya tienen su propio tope compartido en el gate | Decidido por el autor. Cumplido y **activo en el gate** (paso "Context footprint stays honest"): `AGENTS.md` y `CLAUDE.md` suman 703 palabras, frente a las 7.200 de antes. Ver P22 |
| D13 | **El modelo del vault es el de brainia (cierra P8).** Un negocio propio es un proyecto plano en el vault, como fija D9, y deja de ser provisional | Decisión del dueño, siguiendo la recomendación que salió de la Prueba 1. Si un proyecto real necesita niveles internos, se reabre con ese caso delante |
| D14 | **En devaing, el subagente se reutiliza mientras la zona sea la misma (decide P23).** `devaing-work` mantiene vivo el agente entre issues consecutivos de la misma zona, por ejemplo dentro de una épica, y lo cierra al cambiar de zona | Decisión del dueño: es lo que pide la doctrina condensada ("Reuse it while the zone is the same"). La intención era implementarla después de medir la línea base con la eval de D16, para que el cambio se midiera; la eval 2 no pudo medir la delegación (ver D16) y el dueño decidió implementarla sin esa medición. **Hecho en la sesión 3 (devaing 1.3.0):** en Claude Code, el implementador que lanza el paso 2 de `devaing/skills/devaing-work/body.md` sigue vivo entre los issues consecutivos de la misma épica (la zona es la rama `epic/<slug>`: modo All, y dentro de una épica en Cascade) y recibe con SendMessage las rondas de corrección de su propio issue; la reutilización vale dentro de la misma sesión (varias llamadas `/devaing-work #N` de la misma épica continúan el mismo agente); uno nuevo arranca al cambiar de épica (el anterior se cierra), en una sesión nueva, tras un Revert, cuando casi todo lo que guarda es trabajo terminado, o si da vueltas, se cuelga o rompe una restricción que respetaba. Las rondas de corrección de un trabajo Direct van al subagente de ese trabajo. Los revisores y verificadores (revisión adversarial, integridad de datos, limitaciones conocidas) siguen frescos y nunca son el implementador. El tope de dos rondas de corrección por issue no cambia, el flujo Direct arranca un agente nuevo y la tubería `subagent_cli` de otros entornos no puede mantener un agente vivo. Alineados `devaing/README.md`, `STRATEGY.md` y `STRATEGY.html`. El efecto de la reutilización sobre coste y calidad no está medido. **Acotada después (devaing 1.3.1, harnessing 1.2.7):** un agente inactivo más de unos cinco minutos pierde su caché de prompt y el siguiente turno vuelve a cargar todo su contexto. La reutilización sigue siendo la norma y los motivos para cerrar un agente siguen siendo cuatro: la inactividad no es un quinto, es lo que encarece el de "casi todo lo que guarda es trabajo terminado". El implementador recibe todo lo conocido en un solo mensaje (una ronda de corrección es un mensaje y un fallo conocido no se retiene para esperar otra comprobación) y las rondas siguen yendo al mismo implementador; solo se cierra en su lugar si casi todo lo que guarda es trabajo terminado y su informe final más los commits de la rama de la épica llevan sus decisiones. No se fija ningún número de tokens: el criterio sigue siendo la utilidad. Datos de una sola máquina, no una medición general: en 122 transcripciones de faber, el 43 % de todos los tokens de creación de caché se escribió en el turno siguiente a un mensaje del líder a un faber inactivo más de unos cinco minutos, el 6 % tras terminar el trabajo en segundo plano del propio faber y el 2 % tras una llamada lenta a una herramienta |
| D15 | **El esfuerzo sigue al cambio, no al rol.** Ninguna definición de agente lleva el campo `effort`: la tripulación hereda el de la sesión. El líder pide `low` en el despacho solo para un cambio pequeño y bien definido (texto, o código en un solo lugar) que no toque datos, permisos ni pagos, y la revisión nunca va en `low`. La regla está en `harnessing/doctrine/universal.md` | Decisión del dueño tras la eval 3 (sesión 4). `low` ganó según la regla acordada antes de medir (pasar las dos ejecuciones y ahorrar al menos un 25 %), pero la regla solo miraba el comprobador: la revisión a mano encontró en una de las dos soluciones de código en `low` un cuelgue que testarossa, también en `low`, dejó pasar. Dos ejecuciones por celda en dos tareas pequeñas no bastan para fijar `low` en todo lo que se construye |
| D16 | **Se construye una eval de la doctrina, empezando por un piloto.** De 20 a 30 tareas reales del historial del repo, repetidas con distintas reglas, comparando coste por tarea terminada, tiempo, rondas y defectos encontrados después. Primero un piloto pequeño para medir cuánto cuesta cada ejecución; la ejecución completa necesita que el dueño apruebe su coste. **Piloto hecho** (`harnessing/evals/doctrine/`): 6 ejecuciones reales con el modelo sonnet, 3 tareas con y sin doctrina, una repetición, todas con estado ok; coste total de las seis 0,46 USD a precio de lista (uso del plan, no un cargo; el sondeo no cuenta en esa suma), de 5 a 12 turnos y de 8 a 20 segundos por ejecución, y una ejecución de sondeo (T2 con doctrina) de 0,18 USD y 7 turnos porque la primera paga la escritura de caché. T1 y T2 pasan en las dos variantes; T3 falló en las dos por un falso negativo del comprobador, que rechazaba frases que mencionan lo que cambió el subagente, y revisados a mano los diffs los 6 arreglos son correctos; el comprobador se corrigió y los dos arreglos son casos de prueba. Con y sin doctrina no hay una diferencia medible de resultado ni de coste en estas tareas (T1 0,073 frente a 0,072, T2 0,041 frente a 0,042, T3 0,127 frente a 0,108); con una sola ejecución por celda no se mide el ruido, así que tampoco se puede afirmar que no la haya. El comprobador de T3 se basa en frases y falla en los dos sentidos: puede rechazar un arreglo correcto redactado de otra forma y aceptar uno incorrecto que use una frase admitida, así que el recuento de aprobados se lee siempre junto con la revisión de los diffs a mano. Lectura: el arnés funciona y una ejecución cuesta de 0,04 a 0,13 USD, así que una eval completa de 25 tareas, 2 variantes y 3 repeticiones sería de 6 a 20 USD de uso del plan. Pero las tareas son demasiado pequeñas para separar las variantes, y el agente de la eval no tiene la herramienta Agent, así que no puede medir las reglas que más importan (delegación, rondas de verificación, reutilización). La próxima eval necesita tareas más grandes y un lead con la tripulación disponible; ese diseño va antes de gastar más. **Eval 2 corrida (sesión 3, 13 de diciembre de 2026, en Windows, arnés en `9541ddd`, `--mode lead --variants main,none --repeats 1`, líder sonnet (`claude-sonnet-5-5`), con una copia temporal de las credenciales del dueño):** coste total 0,78 USD frente a un tope de 12. L1 con doctrina: falla (una línea sigue mandando una épica a main, `devaing/skills/devaing-ship/body.md:166`), 0,23 USD, 32 turnos, 49 s. L1 sin doctrina: aprueba, 0,27 USD, 43 turnos, 63 s. L2 con doctrina: falla (siete líneas de cara al usuario siguen diciendo COG, la primera `brainia/.claude/skills/braindump/SKILL.md:32`, el saludo "Welcome to COG!" dentro de un bloque de código, que el enunciado nombraba), 0,15 USD, 27 turnos, 35 s. L2 sin doctrina: falla igual (las mismas siete líneas), 0,13 USD, 28 turnos, 39 s. En las cuatro: 0 despachos y 0 rondas, es decir, el líder no delegó nunca, con o sin doctrina. Los diffs no se conservaron (el arnés borra la copia de trabajo; hace falta `--keep`), así que los fallos se comprobaron solo contra las líneas de base y no se revisaron en los diffs. Lectura: una repetición por celda es ruido; la diferencia de L1 entre variantes (falla con doctrina, aprueba sin ella) no permite concluir nada, y la eval no dice nada de delegación, de reutilización (D14) ni de esfuerzo (D15); el coste es parecido con y sin doctrina. Una eval que mida la delegación necesita tareas lo bastante grandes para forzarla, un líder Opus como en el uso real, más de una repetición por celda y `--keep` para revisar a mano los diffs | Decisión del dueño. Es la base de D14, D15 y de cualquier otro cambio de comportamiento de P26 |
| D17 | **Nombres por nivel en el modo ligero (cierra P1).** Se usan los del contrato de harnessing: `AGENTS.md` en la raíz del contenedor (instrucciones y enrutado) y las notas del vault como conocimiento. `CLAUDE.md` solo existe como cascarón cuando hay Claude Code. No se inventa un `CONTEXT.md` por nivel | Un solo juego de nombres en todo buistack. `AGENTS.md` lo leen la mayoría de asistentes, y quien usa Drive le pide a su asistente que lo lea **Alcance:** este nombrado vale para el modo ligero de brainia (el contenedor que gestiona brainia). Las plantillas de proyecto sin código de harnessing (`structure/templates/project-nocode/`) conservan `AGENTS.md` y `CONTEXT.md`, como pide el contrato de capas de `harnessing/structure/README.md`, y la ruta sin shell de la raíz pasará a apuntar al modo ligero (D26). **Hecho en la sesión 2, etapa 2:** `install.py --instance <dir> --light` escribe `AGENTS.md` en la raíz del contenedor (orden de lectura, enrutado y frontera de escritura, el bloque entre las marcas `brainia:start` y `brainia:end` de `brainia/LIGHT.md`) y un cascarón `CLAUDE.md` (`@AGENTS.md`) solo si detecta `~/.claude` o se pasa `--claude-md`. No hay `CONTEXT.md` por nivel. |
| D18 | **Fuente de las plantillas (cierra P2 y P17).** harnessing es la fuente de las plantillas de capa (`structure/templates/`), incluidas variantes neutras de proyecto para trabajo que no es código. brainia es la fuente de sus plantillas de nota (`06-templates/`) y escribe el puntero del contenedor desde un bloque propio y corto, sin copiar las de harnessing, para valerse sola | Cada plantilla tiene un dueño y no hay copias que se desincronicen **Hecho en la sesión 2:** `structure/templates/project-nocode/` (AGENTS.md y CONTEXT.md sin comandos, arquitectura ni backlog de fases) y la guía de qué plantilla usar en `harnessing/structure/README.md`; la parte de brainia (`06-templates/`) sigue en la etapa 2. |
| D19 | **Pendientes (cierra P3).** Una nota `todo.md` por proyecto o frente dentro del vault, con casillas markdown normales (`- [ ]`). El formato de Obsidian Tasks sigue siendo válido porque es texto plano | Funciona en cualquier visor y no necesita maquinaria **Hecho en la sesión 2, etapa 2:** `todo.md` por proyecto o frente con `- [ ]` normales, en `06-templates/todo-template.md`, el bloque del contenedor, `AGENTS.md` y `docs/`. |
| D20 | **Tareas recurrentes (cierra P4).** Plantilla de skill de tarea en harnessing (`structure/templates/task-skill.md`): qué hace, qué lee, con qué herramientas, qué entrega y cuándo se para. Vive en la capa a la que aplica | Es la pieza "prompt, tools y datos" del caso, sin depender de brainia ni devaing **Hecho en la sesión 2:** `structure/templates/task-skill.md`; `harnessing-init` y `harnessing-audit` la conocen. |
| D21 | **Escritura y fuentes del asistente (cierra P5, P10 y P14).** El asistente escribe solo dentro de `vault/`. El `AGENTS.md` de la raíz del contenedor lo crea o cambia solo con confirmación de la persona, y si el conector no puede escribir, entrega el texto para pegar. Las fuentes dentro de la carpeta compartida se pueden abrir y no se copian al vault; las de fuera solo se referencian. Sin hook, esta frontera es instrucción y se dice así | Hace funcionar "doy el link y funciona" sin prometer un cumplimiento que no existe fuera de Claude Code **Hecho en la sesión 2, etapa 2:** el bloque del contenedor dice que se escribe solo en `vault/`, que el `AGENTS.md` solo se cambia con confirmación (y el instalador solo informa de un bloque distinto salvo `--update-block`), que las fuentes de dentro se abren solo si la tarea lo pide y no se copian, que las de fuera solo se referencian, que no se guardan datos sensibles de terceros ni el nombre real de un cliente o paciente (alias), y que sin hook es instrucción. Si el conector no escribe, `LIGHT.md` manda entregar el texto para pegar. |
| D22 | **Tamaño de brainia (cierra P6).** Se retiran las adaptaciones parciales a Gemini, Kiro y Cursor: esas herramientas leen `AGENTS.md`, que ya es la superficie común. Se conserva Claude Code y `AGENTS.md` | Mantenían 7 de 12 skills y desincronizaban cifras; su coste no tenía uso medido **Hecho en la sesión 2:** retirados `GEMINI.md`, `.gemini/`, `.kiro/`, `.cursorrules`, `.cursor-plugin/`, `FUNDING.yml`, el archivo de procedencia de superficies y su comprobación; el gate ya no tiene ese paso y el validador se redujo a manifiestos, documentos y paquetes de frentes. |
| D23 | **Entrevista de entrada (cierra P7 y P20).** brainia tiene su propia entrevista en línea, una pregunta cada vez, que aterriza en el vault (D25). No nombra skills externas. En devaing se mantiene la invocación opcional de skills que el usuario ya tenga instaladas, siempre con un respaldo propio en línea: usar una herramienta instalada no es reutilizar su texto (D10) | Identidad propia en brainia sin romper lo que devaing ya usa como opción **Hecho en parte en la sesión 2:** brainia ya no nombra skills externas (`docs/commands.md` describe una entrevista en línea, que se construye en la etapa 2) y devaing conserva la invocación opcional con respaldos en línea propios, sin citar proyectos externos como fuente. **Hecho en la sesión 2, etapa 2:** la entrevista vive en la sección "Project interview" de la skill `onboarding` (sin skill nueva: el gate de palabras anunciadas sube solo por la descripción). Una pregunta cada vez, recorre cada rama, para cuando la persona dice basta, y aterriza como hub, notas `process-`, `context-`, `analysis-`, fuentes como punteros y `todo.md`. No nombra skills externas. |
| D24 | **Enlaces y entidades (cierra P9, P12 y P13).** Los enlaces del vault son markdown normales (`[texto](ruta.md)`), que valida el lint y sirven en cualquier visor. Una nota canónica por entidad (persona, organización, cliente) con `type` y `aliases` en el frontmatter, y un índice `vault/entities.md` que se consulta por nombre o alias antes de crear otra. Las fichas automáticas de personas quedan apagadas en el modo ligero: el asistente propone y la persona confirma, y nunca se guardan datos sensibles de terceros | Una entidad que cruza frentes es un objeto en cualquier visor, no solo en Obsidian **Hecho en parte en la sesión 2:** enlaces markdown en todo brainia y `worker-file-ops` los exige. Pendientes entonces (etapa 2): el índice de entidades y las fichas de personas apagadas por defecto. **Etapa 3:** `worker-file-ops` se retiró (D31); la regla de enlaces markdown vive en `AGENTS.md` y en cada skill. **Hecho en la sesión 2, etapa 2:** `vault/entities.md` (índice por nombre y alias) y una nota canónica por entidad con `type` y `aliases` (`entity-template.md`; personas en `vault/fronts/people/`, organizaciones y clientes en `vault/cross/entities/`; la regla de entidades gana a la carpeta del proyecto). `brief-people-updater` (desde la etapa 3, `people-updater`) resuelve por el índice y, en un vault ligero (sin `BRAINIA-VERSION` junto a `vault/`), solo propone. Un cliente o paciente se nombra solo por alias. |
| D25 | **Aterrizaje de negocio (cierra P19).** Tres tipos de nota nuevos en el núcleo: `process-` (cómo se hace algo), `context-` (restricciones y hechos estables) y `analysis-` (diagnósticos fechados), y una plantilla de hub de proyecto que recoge procesos, restricciones, estado y fuentes | Es donde aterriza la entrevista; la Prueba 1 tuvo que inventarlos **Hecho en la sesión 2, etapa 2:** `process-`, `context-` y `analysis-AAAA-MM-DD-` con plantillas en `06-templates/` y `project-hub-template.md` (procesos, restricciones, estado, fuentes, pendientes). |
| D26 | **Modo ligero sin copia (cierra P15, P18 y P24).** Con shell, `install.py --instance <dir> --light` crea solo el esqueleto del vault, `06-templates/` y el `AGENTS.md` del contenedor, sin carta de mentor ni superficies. Sin shell, el agente crea lo mismo siguiendo `brainia/LIGHT.md`. Ninguna de las dos copia el framework: actualizar es volver a leer el repo, y los archivos del usuario nunca se tocan. La ruta sin shell de la raíz pasa a apuntar al modo ligero | Lo que la Prueba 1 midió como estorbo (110 archivos, mentor impuesto) desaparece sin reorganizar el vault **Hecho en la sesión 2, etapa 2:** `install.py --light` (esqueleto del vault, plantillas, `AGENTS.md`; sin mentor, sin superficies, sin copia del framework, sin hook), `brainia/LIGHT.md` para quien no tiene shell, y la ruta sin shell de la raíz apunta a él. Actualizar el modo ligero es volver a leer el repo; una instancia completa recibe los arranques nuevos (`STARTER_FILES`) solo si faltan. Pasar de ligero a completo no se automatizó: está documentado en el README de brainia. |
| D27 | **Higiene (cierra P11 y P16).** Obsidian se presenta como visor opcional en todos los textos, y se retira el residuo de COG (URL, ejemplos con nombres, marcadores `[CUSTOMIZE]`, mensajes "COG") | Lo que lee un recién llegado debe ser verdad **Hecho en la sesión 2:** Obsidian opcional en todos los textos, incluida la sección de iCloud de `SETUP.md`; sin residuo de COG salvo `LICENSE`, el copyright, la atribución y la historia del CHANGELOG; el autor y el dueño del plugin son el proyecto; una sola disposición de instancia (`AI-Coached-Life/brainia-<nombre>`) en todos los documentos; gstack y gbrain solo como inspiración en el README. |
| D28 | **Reescritura de lo derivado (cierra P21).** Se retiran `daily-brief`, `comprehensive-analysis` y `auto-research`, que no encajan en la identidad de brainia. Las skills del núcleo que quedan y venían de COG se reescriben desde el comportamiento que se quiere. Los scripts de `devaing/scripts/` derivados de otra herramienta se retiran si nada los usa y se reescriben desde cero si se usan. Los avisos de copyright de COG se conservan mientras quede texto derivado | Cumple D10 empezando por lo que el modo ligero usa **Hecho en parte en la sesión 2:** en `devaing/scripts/` se retiraron siete scripts derivados, `quick_validate` se reescribió sobre un lector de frontmatter propio, con pruebas y un paso del gate, y `check_integrity` revisa también `body.md` y no llama al `claude` real en CI (origen en `harnessing/SOURCES.md`). **Hecho en la etapa 3** (ver el registro). Lo que quedaba entonces: retirar `daily-brief`, `comprehensive-analysis` y `auto-research` y reescribir las skills del núcleo que vienen de COG. |
| D29 | **Trabajo Direct durante una fase.** Tras publicar un cambio Direct a `main` con una fase en curso, `devaing-ship` fusiona `main` en `phase-<n>` para que la fase no diverja | Cierra en lo esencial la limitación conocida de la sesión 1 sobre trabajo Direct y fase abierta **Hecho en la sesión 2:** `devaing-ship` fusiona `main` en la `phase-<n>` abierta tras un envío solo a main, aborta y entrega los conflictos a la persona, y el modo solo-main pasa antes a `main`. Queda en `CONTEXT.md` la limitación reducida (ver "Lo que no se sabe"). |
| D30 | **Las skills del frente `work` se retiran** (`team-brief`, `create-user-story`, `generate-prd`, `generate-release-notes`, `export-open-issues`, `publish-to-confluence`, `update-knowledge-base`). Vienen de la cadena de herramientas de producto de COG, dependen de Linear, Slack, GitHub, PostHog y Confluence, y el ciclo de vida de software es de devaing | D10 pide reescribir o retirar lo derivado, y reescribir siete skills que duplican a devaing no aporta a la identidad de brainia (el sistema operativo de la vida de una persona). El frente `work` puede seguir existiendo como dominio de vida sin skills propias |
| D31 | **Los seis agentes `worker-*` se retiran; `brief-people-updater` se reescribe como `people-updater`.** Las skills de brainia trabajan en línea, y un barrido amplio usa a `MarcoPolo` de harnessing si está instalado, o se hace en línea si no lo está (los módulos se sugieren, nunca se requieren). El actualizador de personas lo invocan `meeting-transcript` y `braindump`, y en un vault ligero solo propone | Los workers vienen de COG 3.5 y su reparto (recolector, analista, ejecutor, publicador...) es el organigrama fijo que el post de P26 desaconseja. La doctrina de harnessing ya cubre cuándo delegar |
| D32 | **Método de reescritura en sala limpia.** Un agente lee el texto viejo y escribe solo una especificación de comportamiento (qué hace, entradas, salidas, rutas, reglas), sin frases del original. Quien construye no abre nunca el texto viejo. La verificación incluye una medida de solapamiento literal (secuencias de 8 palabras compartidas entre el texto viejo y el nuevo) | "Reescribir no es parafrasear" (sección de procedencia) necesita un mecanismo, no una intención |
| D33 | **El aviso de copyright de COG se conserva en `LICENSE`** aun después de reescribir todo, junto con la atribución en el README y la historia del CHANGELOG | Mantenerlo no cuesta nada y es siempre seguro; retirarlo exige una valoración legal que aquí no se hace. Matiza el final de D10 |
| D34 | **`office-hours` se reescribe en sala limpia (D32) y gana un modo de diagnóstico.** En las etapas de idea y de primeros usuarios conserva su límite: evalúa y no construye. Con clientes que pagan, diagnostica un negocio en marcha y propone mejoras como recomendaciones, sin código, planes ni andamiaje. La atribución a gstack pasa a `harnessing/SOURCES.md` como inspiración (D10); `SOURCES.md` añade a COG y gbrain en ese mismo lenguaje | Cierra lo derivado que quedaba (D28) y el hueco del caso: diagnosticar un negocio existente sin una skill nueva y sin gastar palabras anunciadas |
| D35 | **Los seis paquetes de rol (`fronts/code/profiles/` y `fronts/work/profiles/`) se retiran, y lo que quedaba de COG en `CONTRIBUTING.md`, `fronts/_profile-template.md`, `global-hooks/README.md` y los comentarios de `.gitignore` se reescribe en sala limpia.** El campo `profiles` de un frente se conserva como mecanismo propio | La revisión de la etapa 4 midió con `git blame` del 78 al 96 % de líneas de COG en esos archivos, que la etapa 3 no cubrió. Los paquetes de rol son el eje de puestos de trabajo que brainia 4.0.0 sustituyó por frentes, y los del frente `work` acompañaban a la cadena de producto retirada en D30. Los JSON de `.obsidian` y los campos funcionales de los manifiestos no son texto derivado |
| D36 | **El traspaso entre sesiones tiene un sitio fijo: una sección `## How to resume` en las dos plantillas de `CONTEXT.md` de harnessing (código y no código).** Dice dónde se trabaja, qué quedó a medias, cuál es el siguiente paso y qué comprobar antes de dar algo por hecho. Se sobrescribe a medida que cambia el estado y no es un registro, así que no crece. | La doctrina ya pedía escribir el traspaso mientras se trabaja, pero no decía dónde; en buistack se improvisó "Cómo retomar" en este documento y un proyecto como el del caso no tenía ese hueco. La skill handshake (HouseAlone) resuelve lo mismo como skill; por D10 se toma solo como inspiración. Una skill gastaría palabras del tope compartido (814 de 1000) y repetiría una regla que ya existe; una sección de plantilla no carga nada. Si se ve que nadie la rellena, el siguiente escalón es un hook que avise al cerrar la sesión. |
| D37 | **Captura de sesiones sin tokens y destilado perezoso (brainia 6.2.0).** Un script sin modelo (`brainia/scripts/session_capture.py`), disparado al iniciar cada sesión de Claude Code y por una tarea programada del sistema, archiva cada sesión de un proyecto registrado en `map.md` como fuente compacta en `<carpeta del proyecto>/.brainia/sessions/` (solo texto de usuario y asistente, con secretos tapados, invisible para git) y escribe en `vault/projects/<slug>/activity.md` una línea por día: commits y archivos citados. El porqué se destila solo cuando alguien pregunta: la regla brain-first lee los turnos posteriores al sello `Distilled through` del hub, escribe las decisiones y mueve el sello. Nunca añade filas a `map.md`. Codex queda fuera mientras sus sesiones vengan en `.jsonl.zst` (Python lo lee desde 3.14) | El dueño descartó lo que depende de que una persona ejecute un comando y lo que gasta tokens en capturar. La búsqueda del 18 de diciembre de 2026 encontró que quien destila automáticamente (claude-mem, SuperBrain, memorias de Codex y de Cursor) gasta tokens en cada sesión, y que solo archivar es gratis; nadie combinaba archivo gratis con destilado al preguntar. `SessionEnd` falla en varios caminos de salida, así que cada corrida se pone al día con lo que otras dejaron |
| D38 | **El puntero instalado pide la doctrina completa solo si la condensada no está ya en el contexto (harnessing 1.2.11).** La sesión principal de Claude Code la recibe del hook. Codex, Gemini y los agentes despachados no la reciben, así que para ellos la orden de leerla entera sigue igual | Coste en contexto (D11): `universal.md` son unas 3.300 palabras y el puntero las pedía en cada sesión, también cuando la condensada ya estaba cargada. Lo decidió el dueño, porque ahí están las reglas de autorización. Sin medir: si cambia cuántas veces abre la completa un agente despachado |
| D39 | **"Front" pasa a llamarse "area" en los tres módulos (brainia 7.0.0, incompatible).** Cambian las carpetas `areas/` y `vault/areas/`, `/area-sync`, `scripts/area.py`, las claves `area:`, `area_id:` y `active_areas:`, y la capa Area de harnessing. El sentido de proyecto queda siempre como "feature area". Una instancia se muda con `scripts/migrate_areas.py`, aparte del actualizador, que sigue sin tocar el vault | "Front" no se entendía sin explicación; "área" es como la gente ya habla de los ámbitos de su vida y es la distinción de PARA entre proyecto y área. Lo pidió el dueño. El riesgo era que las skills nuevas dijeran `vault/areas/` con las notas todavía en `vault/fronts/` y naciera un segundo árbol: por eso el validador falla con el comando exacto, el guard niega la escritura y `AGENTS.md` manda migrar antes de escribir |
| D40 | **harnessing y brainia son la base; devaing y gotomia (go-to-market, en diseño) son oficios que exigen harnessing.** brainia se instala por defecto con harnessing y se puede quitar. Construido salvo el módulo de go-to-market: ver el estado en el ADR | La decisión completa, con el diagrama y sus consecuencias, está en [docs/adr/0001](docs/adr/0001-base-modules-and-trades.md) |
| D41 | **Una instancia de brainia ya no tiene carpeta `vault/` (brainia 8.0.0, incompatible).** Las notas quedan en la raíz de la instancia (`me/`, `areas/`, `projects/`, `cross/`, `inbox/`, `templates/`, `map.md`, `entities.md`) y el framework en `.framework/`, oculto. El repo conserva su forma: el instalador y el actualizador traducen de la ruta de origen a la instalada (`brainia/scripts/layout.py`). Una instancia existente se actualiza primero en su sitio y después se muda con `scripts/migrate_layout.py`, que por defecto solo muestra lo que haría. El modo ligero no cambia: ahí la carpeta es el contenedor y `vault/` ya es el cerebro. brainia deja de traer la carpeta `.obsidian` y sus reglas propias: las notas son markdown y sirve cualquier editor; quien ya tenga la suya la conserva, y los enlaces `[[...]]` se siguen entendiendo | Dentro de la instancia no había nada más que el vault y el framework, así que la carpeta era un nivel de más. No es `.brainia/` porque la captura de sesiones ya usa ese nombre. La mudanza se puede interrumpir en cualquier punto y retomar, lista sin editar los archivos de fuera de la instancia que nombran `vault/`, y nunca reescribe lo que git no guarda salvo que se le pida |
| D42 | **(Registrada con su diagrama en [docs/adr/0002](docs/adr/0002-frozen-and-projects-with-steps.md).) El producto queda congelado después de devaing 2.0.0, harnessing 1.3.0 y brainia 8.1.0: se arregla lo que falle y no se construyen módulos, instaladores, mudanzas ni el comando único de actualización (P27).** Las ideas de fuera entran como cambios pequeños de texto en harnessing, con su fuente en `harnessing/SOURCES.md`. Las tres primeras vienen de ICM: la prueba de caminata en `harnessing-audit`, el veredicto de verificación escrito en un archivo y el trabajo por pasos en la plantilla de proyecto sin código | Decidido por el dueño el 23 de diciembre de 2026. Renombrar una carpeta, quitar otra y endurecer los instaladores ocupó un día entero y más de veinte agentes, para una base instalada de una persona. ICM se toma como inspiración y no se usa directamente, porque sus archivos `CONTEXT.md` y `AGENTS.md` significan otra cosa que en el contrato de capas y porque no conoce la regla de que el conocimiento privado va al vault |
| D43 | **(Registrada en [docs/adr/0003](docs/adr/0003-onboarding-sorts-existing-notes.md).) Una excepción al congelamiento de D42: `/onboarding` ordena notas que ya existen (brainia 8.2.0).** Hace un inventario por nombre, propone en una tabla adónde va cada cosa y copia solo lo aprobado. Es texto en la skill: sin script, comando ni módulo nuevo. Lo que hay que mover fuera de la instancia se entrega como comando | Decidido por el dueño el 27 de diciembre de 2026. Quien llega con notas anteriores a brainia no tenía entrada: el instalador rechaza una carpeta con archivos, `/update-brainia` nunca toca las notas y `/onboarding`, con un perfil ya creado, solo edita lo que se le pide |
| D44 | **(Registrada en [docs/adr/0004](docs/adr/0004-the-link-is-enough.md).) Segunda excepción al congelamiento de D42: para empezar basta con el enlace (brainia 8.3.0).** El README lleva al agente que solo recibió el enlace a una conversación en `/onboarding`: carpeta, áreas, en qué quiere acompañamiento la persona y dónde está el material de cada área. Una sola tabla propone qué hacer con cada proyecto, sea de software o no, y nada se instala ni se mueve antes del sí. Cada proyecto activo recibe en su `CONTEXT.md` un arranque que entrevista a fondo la primera vez que se abre y después se reemplaza por el siguiente paso | Decidido por el dueño el 27 de diciembre de 2026. Quien llega no conoce buistack, así que no se le puede pedir que elija un módulo ni que llene nada. El onboarding leía las áreas de carpetas que una persona nueva no tiene, instalaba la carta de mentor en blanco sin preguntar por ella y nada decidía qué hacer con los proyectos que ya existían |

## Arquitectura objetivo

| Capa | Papel |
|---|---|
| Raíz de buistack | Catálogo y router para agentes: qué quieres hacer, a qué producto ir |
| [harnessing](harnessing/README.md) | Doctrina y contrato de capas. Sin cambios de fondo |
| [devaing](devaing/README.md) | Construir software |
| [brainia](brainia/README.md) | Sistema operativo del humano: entrevista de entrada y vault de `.md`. La maquinaria (git, rutinas, skills, Obsidian) se añade encima del mismo vault |

Cómo funcionaría el caso de uso: el agente lee la raíz, ve que la necesidad es organizar
el trabajo o la vida de una persona, y va a brainia en modo ligero. Si el entorno tiene
shell y la persona quiere captura, rutinas o memoria entre frentes, el agente ofrece
añadir esa maquinaria en una línea, sobre el mismo vault. Si ya existe una instancia de
brainia, la usa y no crea una paralela.

## Especificación de niveles del árbol

Es la pieza que sostiene todo lo demás: la entrevista de entrada existe para rellenarla. Versión para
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

**Esta tabla describe el árbol del caso, no el vault de brainia.** En brainia (`AGENTS.md`,
"Fronts" y "Vault Structure") un frente es un dominio de vida; un proyecto es una unidad
aparte que posee todo lo suyo, negocio incluido, y vive en `vault/projects/<slug>/` en una
carpeta plana sin subcarpetas; los frentes solo guardan temas sueltos que no pertenecen a
ningún proyecto. Con ese criterio, el negocio del caso sería un proyecto (con un frente físico
que guarda sus fuentes) y su `finanzas-personales` un frente, y `<lugar>` y `crecimiento`
no serían niveles, sino archivos dentro del proyecto. La Prueba 1 comprobó ese mapeo; cómo
se trata la pérdida de jerarquía dentro del proyecto es P8, que D13 resolvió aceptándola.

**Herencia fuera de Claude Code.** Cargar el `CLAUDE.md` del directorio y de sus padres es
una mecánica de Claude Code. Con un asistente que lee un Drive, nadie carga los padres:
el asistente lo hace porque una instrucción se lo dice. Eso es instrucción, no
cumplimiento, y nada avisa si se la salta. Por eso cada archivo debe decir que se lea
primero el padre, y la raíz debe fijar el orden. Se prueba con una pregunta que solo se
responda bien si se leyó el padre.

**El árbol en el modo ligero de brainia (etapa 2).** Es el vault de brainia, no la tabla de
arriba, y se crea con `install.py --instance <carpeta> --light` o a mano con `brainia/LIGHT.md`:

| Nivel | Dónde | Guarda |
|---|---|---|
| Raíz del contenedor | `<carpeta>/AGENTS.md` (y `CLAUDE.md` si hay Claude Code) | El bloque entre `brainia:start` y `brainia:end`: orden de lectura (este archivo, `vault/map.md`, el hub del proyecto y su `todo.md`), frontera de escritura, fuentes, datos de terceros, dónde va cada nota, entidades |
| Vault | `<carpeta>/vault/` | `map.md`, `entities.md` y las cuatro carpetas del enrutado (`inbox/`, `projects/`, `cross/`, `fronts/`), cada una con un `.gitkeep` |
| Proyecto | `vault/projects/<slug>/` plana | hub `<Nombre>.md`, `process-`, `context-`, `analysis-AAAA-MM-DD-`, `todo.md` |
| Entidades | `vault/fronts/people/` y `vault/cross/entities/` | una nota por persona, organización o cliente con `type` y `aliases`; un cliente o paciente solo por alias |
| Plantillas | `<carpeta>/06-templates/` | siete archivos `.md` |

Las fuentes quedan en la carpeta, fuera de `vault/`, y se citan por carpeta o descripción genérica.
No hay `vault/me/`, ni carta de mentor, ni superficies, ni copia del framework: no hay raíz de
`AI/` con perfil porque la entrevista no escribe `me/`. El detalle y el bloque exacto están en
`brainia/LIGHT.md`.

## Pendiente de decidir

| # | Pregunta | Inclinación actual |
|---|---|---|
| P1 | **Decidida (D17); hecha en la sesión 2.** Nombres de archivo por nivel. Harnessing usa `CONTEXT.md` y `AGENTS.md`, con `CLAUDE.md` como cascarón | Decidido por D17: los nombres del contrato de harnessing (`AGENTS.md` en la raíz del contenedor, notas del vault como conocimiento), en el modo ligero de brainia. Las plantillas sin código de harnessing mantienen `AGENTS.md` y `CONTEXT.md` **Hecho en la sesión 2, etapa 2 (D17).** |
| P2 | **Decidida (D18); hecha en la sesión 2.** Quién es la fuente de las plantillas de capas, harnessing o brainia | Evitar duplicarlas: el repo ya sufre con copias que se desincronizan. Brainia debe valerse sola si harnessing no está |
| P3 | **Decidida (D19); hecha en la sesión 2.** Dónde viven los pendientes puntuales en el modo ligero | Un `.md` de pendientes por frente o proyecto. Brainia no tiene hoy una lista de pendientes del usuario: su `TO-DO.md` es el trabajo abierto del propio framework, y las skills generan tareas con el formato de emoji de Obsidian Tasks dentro de las notas **Hecho en la sesión 2, etapa 2 (D19).** |
| P4 | **Decidida (D20); hecha en la sesión 2.** Qué pasa con las tareas recurrentes: skill por frente con prompt, tools y datos | Plantilla de skill de tarea. Hoy esas skills solo existen en brainia y devaing |
| P5 | **Decidida (D21); hecha en la sesión 2.** Permiso de escritura del asistente sobre la carpeta. Si solo lee, los hallazgos no vuelven al árbol | Depende del conector. Definir qué puede tocar y proteger los archivos de enrutado de la raíz **Hecho en la sesión 2, etapa 2 (D21).** |
| P6 | **Decidida (D22); hecha en la sesión 2.** Qué hacer con el tamaño actual de brainia: 12 skills core, 7 workers, adaptaciones a cuatro superficies | Recortar las adaptaciones a runtimes que nadie usa, antes de decidir si el módulo sigue. Gemini y Kiro portan 7 de las 12 skills y Cursor es un solo archivo, así que el coste de mantenerlas ya es parcial |
| P7 | **Decidida (D23); hecha en la sesión 2.** El grill frente al diseño del onboarding de brainia. El onboarding actual es deliberadamente mínimo: una pregunta abierta, pocas preguntas, "no un formulario", y la ocupación es opcional y no condiciona nada. Los frentes se detectan del sistema de archivos. **Pero el pipeline de brainia ya prevé la entrevista:** `AGENTS.md`, "From idea to memory", paso 2: "Understand the domain: `grill-me`, if installed", tras `office-hours`. `grill-me` es una skill externa (devaing la cita como de Pocock). `devaing-init` ya resuelve el mismo problema: si la skill está presente la invoca; si no, "runs the interview inline" con la misma disciplina (una pregunta cada vez, recorrer cada rama) | La tensión con el onboarding sigue, pero brainia no necesita poseer un grill: tiene su propia entrevista en línea, una pregunta cada vez, sin nombrar skills externas (D23); devaing sigue con la invocación opcional. Lo que falta y sí es suyo es **dónde aterriza** el resultado: hoy la plantilla de nota de proyecto de brainia es un hub vacío ("leave for user to fill in") y el onboarding recoge intereses para noticias, no cómo trabaja la persona. **Hecho en la sesión 2, etapa 2 (D23).** |
| P8 | **Resuelta (D9, confirmada por D13).** Forma del vault y reparto instrucciones/conocimiento. Brainia separa por tipo y por lector: las instrucciones para agentes (`AGENTS.md`, `CLAUDE.md`) viven fuera del vault, en la carpeta que instruyen; el conocimiento `.md` privado vive en `vault/` (`me/`, `fronts/`, `projects/`, `inbox/`, `cross/`); las fuentes se quedan en la carpeta hermana y el vault las cita. El caso agrupa por frente y mezcla en las mismas carpetas instrucciones y memoria. **Además, en brainia un proyecto es una unidad aparte de los frentes, plana y sin subcarpetas, y un negocio propio es un proyecto; en el caso, el negocio es un frente con proyectos dentro** | Decidida por D13: el modelo de brainia, con proyecto plano. Las fuentes por puntero coinciden con brainia; el resto no. La Prueba 1 mostró que el caso se mapea bien (frente = carpeta física con las fuentes, negocio = proyecto plano en el vault) y que lo único que se pierde es la jerarquía dentro del proyecto. Se reabre solo si un proyecto crece hasta no caber en una carpeta plana |
| P9 | **Decidida (D24); enlaces hechos en la sesión 2; el índice de entidades, hecho en la etapa 2 (P12).** Enlaces del vault. 16 archivos de brainia usan `[[...]]`, y `worker-file-ops` exige `[[path/to/file\|Display Name]]`. Las tareas usan el formato de emojis de Obsidian Tasks, y las skills piden frontmatter "Obsidian-compatible" | Los enlaces markdown normales sirven en cualquier visor y los valida el lint del repo. El formato de tareas se lee como texto plano, así que puede quedarse. Cambiar los enlaces implica tocar un agente, no solo texto **El índice de entidades está hecho (P12).** |
| P10 | **Decidida (D21); hecha en la sesión 2.** Acceso del asistente a las fuentes. Si el asistente solo ve la carpeta del árbol y las hojas de cálculo están fuera, ve los punteros pero no abre los archivos | Sin confirmar en el caso. `front-sync` ya fija una regla útil: la carpeta hermana es de solo lectura y el vault nunca recibe sus archivos de trabajo. Definir en la raíz qué fuentes puede abrir y cuáles solo referencia **Hecho en la sesión 2, etapa 2 (D21).** |
| P11 | **Decidida (D27); hecha en la sesión 2.** Obsidian aparece como parte del motor en más sitios de lo que se creía: `AGENTS.md` y `SETUP.md` ("Cognition + Obsidian + Git"), el mensaje de bienvenida del onboarding ("Claude + Obsidian + Git"), su cierre ("Searchable in Obsidian") y el nombre de la nota de proyecto ("because Obsidian labels graph nodes by file name") | Reescribirlo como visor opcional. Son cambios de texto en varios archivos, no de lógica |
| P12 | **Decidida (D24); hecha en la sesión 2.** Entidades que cruzan frentes (personas, organizaciones, clientes, conceptos). Un árbol es una jerarquía y una entidad pertenece a varios frentes. **Lo que ya existe:** para personas, una ficha canónica en `vault/fronts/people/` y la regla de que las notas de un proyecto enlazan a la ficha en vez de repetirla (`AGENTS.md`). Para organizaciones, solo notas `competitive-<company-slug>.md` por proyecto y limitadas a la lista de vigilancia. `vault/cross/` recibe patrones, marcos consolidados y hallazgos por stack, no entidades. La comprobación de si una persona existe es por nombre de archivo (`<firstname-lastname>.md`), sin alias: dos personas homónimas se fusionan y dos grafías de una misma persona se duplican | Decidido por D24, pendiente en la etapa 2. Generalizar la regla que ya existe para personas: una nota canónica por entidad con tipo y alias; resolución por nombre o alias antes de crear; un índice de entidades que el asistente lea sin Obsidian; una revisión periódica de duplicados y menciones sin enlazar. Depende de P9 **Hecho en la sesión 2, etapa 2 (D24).** |
| P13 | **Decidida (D24); hecha en la sesión 2.** Fichas de personas. **La creación automática ya existe:** el agente `brief-people-updater` (desde la etapa 3, `people-updater`, invocado por `braindump` y `meeting-transcript`) crea o actualiza fichas tras los team briefs y el procesamiento de reuniones, y las fichas suben de nivel solas según el número de menciones (1 mención: esbozo; 3 o más: moderada; 8 o más o reunión directa: completa). Tiene límites explícitos: no sobrescribir, sin información privada, sin juicios negativos, "nada que no compartirías con la persona", y cada observación lleva fuente y confianza. `braindump` no crea fichas de personas. Lo que falta es decidir qué hace el modo ligero | Decidido por D24, pendiente en la etapa 2: en el modo ligero, apagado por defecto. Si se activa, el asistente propone y el usuario confirma, como ya hace `front-sync` con sus promociones. Las fichas de terceros de los que se guardan datos sensibles quedan fuera, tal como dice ya `AGENTS.md` para registros de pacientes **Hecho en la sesión 2, etapa 2 (D24).** |
| P14 | **Decidida (D21); hecha en la sesión 2.** Frontera de escritura y puntero del contenedor. El onboarding no escribe el `AGENTS.md` de la raíz del contenedor que dice dónde está el vault: lo añade el usuario a mano. Una sesión de brainia solo puede escribir dentro de `vault/`, con un hook que solo existe en Claude Code. Brainia nombra su propio hueco conocido: un agente sin archivo de instrucciones local que cargue solo no tiene sitio cargado y no versionado. Es el caso del asistente conectado a un Drive | Para "doy el link y funciona", el puntero de la raíz tiene que poder crearlo el agente. Decidir qué puede escribir y dónde en el modo ligero, y reconocer que sin hook la frontera es solo instrucción **Hecho en la sesión 2, etapa 2 (D21).** |
| P15 | **Decidida (D26); hecha en la sesión 2.** Actualizaciones sin git. Hoy la instancia es una copia del framework y se actualiza con `brainia-update.sh` (bash, git y red) o con `update-brainia`, que también usa git. Un usuario del modo ligero, sin shell, no puede recibir mejoras | Decidido por D26: el modo ligero no copia el framework; actualizar es volver a leer el repo, y los archivos del usuario nunca se tocan **Hecho en la sesión 2, etapa 2 (D26).** |
| P16 | **Decidida (D27); hecha en la sesión 2.** Higiene previa: las incoherencias y el residuo de COG de la sección "Hallazgos de la lectura de brainia" (URL de upstream, lista de archivos de la skill de actualización, ejemplos con nombres concretos, marcadores `[CUSTOMIZE]`) | Arreglarlas antes de presentar brainia a nadie más. Son cambios pequeños y de texto en su mayoría |
| P17 | **Decidida (D18); hecha en la sesión 2.** Plantillas de capa neutras. El contrato de harnessing dice que la capa de proyecto vale para "trabajo, sea código o no", pero solo `front.md`, `root-personal.md` y la plantilla de perfil son neutras. `workspace.md` y las de proyecto (`AGENTS.md` con comandos, `CONTEXT.md` con arquitectura y backlog de fases) están pensadas para código | Hacen falta plantillas de proyecto para trabajo que no es código. Entra en P2 (quién es la fuente de las plantillas) |
| P18 | **Decidida (D26); hecha en la sesión 2.** Qué incluye exactamente el modo ligero de instancia. Hoy `install.py --instance` copia la carpeta del framework entera. La Prueba 1 mostró 110 archivos, de los que 14 son vault, y una carta de mentor con cuatro hilos de vida preinstalada | Una instancia mínima: `vault/` con su esqueleto, `fronts/` y `06-templates/` si hacen falta, el `AGENTS.md` del contenedor, y las skills que se usen. Sin superficies de Gemini, Kiro y Cursor, sin `CHANGELOG`, sin la carta de mentor por defecto. Ligado a P15 (actualizaciones sin git) y a P6 **Hecho en la sesión 2, etapa 2 (D26).** |
| P19 | **Decidida (D25); hecha en la sesión 2.** Tipos de nota para trabajo de negocio. La convención de nombres pide un prefijo de tipo y ninguno del núcleo encaja con "cómo funciona el negocio" (en la Prueba 1 se inventaron `proceso-`, `contexto-` y `analisis-`). La nota hub de proyecto solo ofrece "What is this project?" | Dos o tres tipos nuevos en el núcleo y una plantilla de hub que recoja procesos, restricciones y estado. Es el aterrizaje de la entrevista (P7) **Hecho en la sesión 2, etapa 2 (D25).** |
| P20 | **Decidida (D23); hecha en la sesión 2.** Las skills externas que devaing invoca si están instaladas (`grill-me` y otras de Pocock, agentes de Compound Engineering) y que `AGENTS.md` de brainia también nombra (`grill-me`). D10 prohíbe reutilizarlas, pero invocar una skill ajena que el usuario ya tiene no es copiarla. Sin embargo "no referenciar otros proyectos como fuente" podría incluir dejar de nombrarlas | Decidido por D23: brainia tiene su entrevista propia y no nombra nada externo; devaing mantiene la invocación opcional con respaldo en línea **Hecho en la sesión 2, etapa 2 (D23).** |
| P21 | **Resuelta (D28, D30 a D33): lo derivado de devaing se resolvió en la etapa 1 de la sesión 2 y lo de brainia en las etapas 3 y 4, y `office-hours` de harnessing en la etapa 4 (D34, D35).** Cómo y en qué orden se reescribe lo derivado. Son ocho skills del núcleo, tres scripts de actualización y validación, la ficha de personas, los agentes y la carta de mentor, más los scripts de devaing y `office-hours` | Empezar por lo que el modo ligero usa, y retirar antes de reescribir lo que no encaje en la identidad de brainia (candidatas: `daily-brief`, `comprehensive-analysis`, `auto-research`). Reescribir desde el comportamiento deseado, no desde el texto actual. El origen y la licencia de `devaing/scripts/` ya están resueltos (ver `harnessing/SOURCES.md`) |
| P22 | **Resuelta en lo esencial** (ver "Resultado del recorte" en Coste en contexto). Cómo cumplir D12. Al abrir este punto, `AGENTS.md` tenía unas 7.100 palabras (más 132 del `CLAUDE.md`): Available Commands 3.022, Vault Structure 1.535, Worker Agents 720, Configuration 603, Fronts 318, Quick Start 175, People CRM 114, el resto 50 a 130 cada una. **Solo la sección de estructura del vault ya supera el tope.** Y `AGENTS.md` cumple un segundo papel: es el índice de comandos para los agentes sin descubrimiento nativo de skills (Codex y otros), que dejarían de tenerlo | Mover lo que solo hace falta a veces a archivos que se leen al necesitarlos: la descripción de los comandos (ya vive en cada `SKILL.md`), la estructura detallada del vault, los agentes de trabajo y la configuración de frentes. Dejar en el archivo siempre cargado solo: la regla de enrutado, la frontera de escritura, qué es un frente y un proyecto, y un puntero a dónde leer el resto. Para los agentes sin skills nativas, un único índice a demanda de una línea por comando. Medir con `context_weight.py` antes y después. **Activar el tope en el gate (el paso "Context footprint stays honest", que ya guarda los de la doctrina) solo cuando el recorte esté hecho**, porque activarlo antes pondría el CI en rojo con 7.100 palabras frente a 770 |
| P23 | **Cerrada por D14.** **Vida del subagente en devaing frente a la doctrina.** Lo señaló una revisión externa y lo comprobé. `devaing-work` lanzaba (hasta devaing 1.2.0) un subagente fresco por issue (`devaing/README.md:31` y `:88`). Un issue es una rebanada vertical (`devaing/README.md:27`), y eso coincide con `harnessing/SOURCES.md:86`, que rechaza un agente por tarea de dos a cinco minutos pero acepta uno por rebanada. La tensión está en otro sitio: la doctrina condensada dice "Reuse it while the zone is the same" y "A new bug is not a new agent". devaing, en cambio, arrancaba un agente nuevo para el siguiente issue aunque esté en la misma zona, y otro para corregir lo que encuentra la revisión adversarial (`devaing/README.md:147`) | **Cerrada por D14, hecha en la sesión 3 (devaing 1.3.0):** `devaing-work` reutiliza el agente implementador mientras la zona (la épica) sea la misma y la contradicción con la doctrina ya no existe. Los revisores y verificadores siguen frescos. Se implementó por decisión del dueño sin línea base, porque la eval 2 no pudo medir la delegación (ver D16) |
| P24 | **Decidida (D26); hecha en la sesión 2.** **La ruta sin shell de la raíz es provisional.** Se probó con dos agentes nuevos a los que solo se les dio el link. Con la primera versión, el agente del caso sin shell copió el `vault/` de brainia en el Drive, porque la raíz le apuntaba a su regla de enrutado. Con la segunda, crea el `AGENTS.md` de arriba y pide la línea de instrucciones, pero sigue improvisando. Lo que quedó abierto: el contrato de capas de harnessing está escrito para repos (`CLAUDE.local.md`, git), sin variante para una carpeta en Drive (P17); no hay plantilla de la raíz de ese árbol ni guion de entrevista (paso 4); si el conector no puede escribir, la ruta degrada a "dale el texto para pegar" (P5); nada carga la raíz por sí solo, así que todo depende de que la persona añada una línea a las instrucciones de su asistente (P14); el árbol por áreas del caso no es el modelo de brainia, que pone un negocio como proyecto plano (P8, D9) | Mantenerla corta y honesta hasta el modo ligero, y que el modo ligero la sustituya: entonces la raíz apunta a brainia también sin shell. P8 ya está decidida (D13): la raíz debe enseñar la forma de brainia, y el caso, con su frente de proyectos dentro, se reconcilia con ella al hacer el modo ligero **Hecho en la sesión 2, etapa 2 (D26).** |
| P25 | **Resuelta.** `FRAMEWORK_FILES` (en `brainia-update.sh`) estaba incompleta y desactualizada: faltaban `scripts/front.py`, los `check_*.py`, `.surface-provenance.json`, `hooks/test_*.py` y casi todo `fronts/`, y apuntaba a siete skills del frente de trabajo que se mudaron a `fronts/work/skills/` y a `.github/MARKETPLACE.md`, que no existe. Hoy la lista es exactamente lo que git rastrea bajo `brainia/` menos exclusiones explícitas, archivo por archivo y con su razón, en `brainia/scripts/check_framework_files.py`, que el gate corre: falla si la lista nombra un archivo no rastreado o si un archivo rastreado no está ni en la lista ni en las exclusiones. Decisiones: los arranques (el esqueleto de `vault/`, `06-templates/`, `.gitignore`) se copian una vez a una instancia nueva y son del usuario, así que la actualización nunca los toca, como prometen los docs; `TO-DO.md` y `.github/FUNDING.yml` son solo del repositorio. El chequeo de versión ahora cuenta todo lo que `install.py` entrega, arranques incluidos. Sigue abierto de la nota original: el chequeo de versión se salta tras un force-push y solo bloquea un merge si es un status check obligatorio de la rama, cosa que desde aquí no se pudo verificar | Hecho en 5.4.1. Queda decidir si `TO-DO.md` y `.github/FUNDING.yml` deben dejar de copiarse a las instancias (P18) |
| P26 | **La doctrina frente a modelos más capaces.** Fuente: el post "Unhobbling agent harnesses", de Lance Martin, 8 de diciembre de 2026 (https://claude.dev/blog/unhobbling-agent-harnesses/). Su tesis: la estructura añadida para cubrir las debilidades de un modelo se vuelve un antipatrón cuando el modelo mejora. Sus cifras salen de un benchmark de soporte de juguete: son del post, no mediciones de buistack, y no se pueden leer como tales. Pide que cada uno haga sus propias evals. Donde buistack coincide: topes cortos de contexto, ningún refuerzo en mayúsculas en la doctrina (`harnessing/doctrine`) ni en `brainia/AGENTS.md` (un grep no encontró ninguno allí; el post incluye entre sus antipatrones los refuerzos en mayúsculas, como IMPORTANT, MUST o CRITICAL, y el +11 % de coste que midió corresponde a una instrucción en minúsculas, "be extra careful on every ticket": Unhobbling agent harnesses), con la excepción de nueve `SKILL.md`, todos de brainia, que usan algún refuerzo de la lista del post (CRITICAL, IMPORTANT o MUST): siete con CRITICAL o IMPORTANT (`auto-research`, `braindump`, `front-sync` y `url-dump` en `brainia/.claude/skills/`; `create-user-story`, `publish-to-confluence` y `team-brief` en `brainia/fronts/work/skills/`) y dos que solo usan MUST como refuerzo (`daily-brief`, línea 98, y `onboarding`, línea 21, ambos en `brainia/.claude/skills/`); recuento por grep de esas tres palabras, y varias de las nueve usan además MUST, gates y hooks como respaldo duro (el post conserva como respaldo los límites duros, es decir, de tokens y de tiempo, y las herramientas estrechas que imponen una frontera: Unhobbling agent harnesses; que los gates y hooks de buistack sean lo más parecido es una lectura nuestra, no algo que diga el post), y Testarossa como comprobación final contra los requisitos escritos (el post conserva una sola comprobación final contra los criterios de terminación: Unhobbling agent harnesses). Donde chocaba, con su estado: (a) cerrado: el lead delegaba por mandato (la regla de que el lead "never builds"; el post enumera la delegación obligatoria a subagentes con un +55 % de coste en su benchmark y recomienda delegar solo cuando compensa: Unhobbling agent harnesses). `e176e67` lo pasó a delegar por criterio, y una edición menor que su despacho es del lead (`harnessing/doctrine/universal.md`, `condensed.md`); `harnessing/agents/gaudi.md` declara Edit para poder hacerla (`6b8e405`). (b) abierto y decidido mantener: los roles son fijos, aunque es leve porque se reparten por función (el post desaconseja los roles fijos de organigrama: Unhobbling agent harnesses); la razón de mantenerlos está en la columna de inclinación de esta fila. (c) cerrado: no había tope de rondas de verificación (el post trata como antipatrones los rituales de verificación, con +23 % para un ritual concreto de volver a consultar un pedido, y la revisión redundante en cada paso, +89 %, y deja una comprobación final con reintentos limitados: Unhobbling agent harnesses; en la sesión 1, un pull request llevó 11 rondas de verificación y otros dos unas 7; es una observación, no una medición). `e176e67` fijó dos rondas sobre un mismo hallazgo y luego decide la persona; la regla final de devaing es de dos rondas por issue en total, contadas entre todos los bucles de arreglo (`devaing/skills/devaing-work/body.md`, `devaing/DOCTRINE.md`). (d) cerrado con la eval 3 (D15): ningún rol fija el esfuerzo, y la doctrina aconseja `low` solo para un cambio pequeño y bien definido, nunca para revisar. El post dice que, si la salida es superficial, se suba el esfuerzo antes de añadir instrucciones. La skill claude-api, en `shared/model-migration.md`, bajo el título «Migrating to Claude Opus 5.5» y el subtítulo «Choosing an effort level», dice que el esfuerzo por defecto de la API en claude-opus-5-5 es `medium`, un nivel por debajo del `high` de Claude Opus 5, que conviene fijarlo de forma explícita y barrerlo, que a un mismo nivel Opus 5.5 tiende a pensar más por turno que Opus 5, sobre todo en `xhigh` y `max`, que se baje el esfuerzo antes de añadir instrucciones de pensar menos y que `xhigh` y `max` se reserven para ganancias medidas. Su `SKILL.md`, bajo el título «Thinking & Effort», nombra `xhigh` como el valor por defecto de Claude Code para otros modelos (Fable 5, Opus 4.7, Opus 4.8 y Sonnet 5) y no lo dice para Opus 5.5. La documentación de Claude Code resuelve las dos dudas: en `model-config` («Adjust effort level») el esfuerzo por defecto de la sesión con Opus 5.5 es `medium`, salvo que lo cambien `CLAUDE_CODE_EFFORT_LEVEL`, `/effort`, `--effort` o los ajustes guardados; y en `sub-agents` una definición de agente acepta un campo opcional `effort` (`low`, `medium`, `high`, `xhigh`, `max`), que se impone al nivel de la sesión pero no a `CLAUDE_CODE_EFFORT_LEVEL`. Un subagente en el mismo modelo que la conversación principal hereda el nivel de la sesión; en otro modelo ese nivel no se aplica y hay que fijarlo con el campo `effort`. Como los workers de la crew se definen en Sonnet y el lead en Opus, la resolución del esfuerzo de un subagente incluye también `CLAUDE_CODE_SUBAGENT_EFFORT` (`sub-agents`, «Choose an effort level») y el parámetro `effort` de cada invocación, además del campo de la definición. Por tanto los workers no heredan el esfuerzo del lead solo si se cumplen todas estas condiciones: la sesión corre en Opus y el worker en Sonnet, `CLAUDE_CODE_EFFORT_LEVEL` y `CLAUDE_CODE_SUBAGENT_EFFORT` no están fijadas, la invocación no pasa `effort`, el agente que lanza y las skills no fijan un esfuerzo de turno (la resolución de la documentación incluye el del turno del agente que lanza o de una skill) y la definición del agente no lo fija (en el repo ninguna lo fija). Si alguna se cumple de otro modo, el worker recibe ese nivel y no el del lead. Además, en Claude Code, Sonnet 5.5 también corre en `medium` por defecto, así que con los valores por defecto un worker Sonnet y un lead Opus 5.5 corren en el mismo nivel y la diferencia solo aparece si algo sube el del lead; por la API el valor por defecto de Sonnet 5.5 es `high`, y ahí los workers sí correrían en un nivel más alto que un lead en `medium`. Cuál vale depende de dónde corra el worker. Fuentes: https://code.claude.com/docs/en/model-config.md y https://code.claude.com/docs/en/sub-agents.md. En buistack, de las definiciones de agente (`harnessing/agents/*.md`, `brainia/.claude/agents/*.md`) ninguna fija el esfuerzo (fijan el modelo con `model:`) y ningún archivo de la doctrina menciona el esfuerzo. (e) cerrado: la doctrina daba como hecho la curva de degradación de contexto del 30/50/70 % (con origen en `harnessing/SOURCES.md`; no viene del post sino de la auditoría, por su patrón de reinicio de contexto). `e176e67` y los commits de seguimiento fusionados en el #19 la dejaron como heurística no medida en la doctrina y en las páginas de devaing, y `harnessing/SOURCES.md` la describe como lo que dice su fuente. (f) en curso (D16): el piloto de `harnessing/evals/doctrine/` midió el coste por ejecución, pero con tareas demasiado pequeñas para separar las variantes; medir si la doctrina ayuda exige la eval completa, aún por diseñar (el post pide que cada uno mida con sus propias evals: Unhobbling agent harnesses). (g) cerrado: `harnessing/agents/faber.md` cerraba la rebanada al pasar unos 150 turnos, un presupuesto corto que se convertía en criterio de cierre, justo el tipo de límite contra el que advierte el post; `e176e67` lo dejó como respaldo, no como criterio. (h) cerrado: el paso 3 de `devaing-work` (`devaing/skills/devaing-work/body.md`) validaba los criterios de aceptación contra el informe del propio subagente, lo que la doctrina prohíbe (verificar el árbol y no el informe). No era el ritual que mide el post (volver a consultar un pedido tras un reembolso, +23 %), aunque el post sí pide quitar los rituales de verificación que el modelo ya hace por sí solo; comprobar contra el diff es una verificación final, no un ritual por paso. `e176e67` y los commits de seguimiento fusionados en el #19 lo cambiaron a comprobar contra el diff, con la categoría de no comprobado, y `devaing/README.md`, `devaing/STRATEGY.md` y `devaing/STRATEGY.html` lo describen igual. También cerrado en esos commits: los textos decían cuatro roles y hay cinco (`harnessing/AGENTS.md`, el docstring de `extract_role`, la prueba del guardia de despacho), y el +55 % de la doctrina se atribuye al benchmark de juguete del post. Auditoría del arnés, hecha en el commit `a86ef3c` con la skill claude-api incluida en Claude Code 2.1.346 (la guía `shared/harness-audit.md` da el método y `shared/model-migration.md` los datos por modelo; son archivos de la skill, no URLs públicas), contra claude-opus-5-5 (lead) y los workers sonnet: 7 hallazgos, ninguno de confianza alta. A medir: el esfuerzo por rol; el coste de delegar (lead con permiso para ediciones pequeñas frente a delegar siempre); las rondas por cambio. A reescribir (hecho, ver arriba): marcar los umbrales 30/50/70 % como no medidos y corregir los cuatro roles por cinco (Janus). A vigilar: el hook de SessionStart no tiene matcher, así que podría reinyectar la doctrina al reanudar (no verificado). A conservar: el chequeo del modelo en el despacho (tiene una medición registrada), el chequeo de reutilización que pregunta, Testarossa y el gate. La auditoría no cambió nada ni midió nada, y su informe completo no se guardó en el repo, solo este resumen. Entonces no existía una eval de la doctrina; D16 la construyó como piloto (`harnessing/evals/doctrine/`) | Hecho: lo cerrado arriba. Decidido por el dueño: P23 (D14, reutilizar el agente mientras la zona sea la misma); el esfuerzo por rol (D15, sin fijar hasta medirlo; la definición de agente lo acepta con el campo `effort`); y una eval (D16, con un piloto primero): de 20 a 30 tareas del tamaño de un pull request sacadas del historial del repo, con el coste por tarea completada, el tiempo, las rondas y los defectos que encuentre después una revisión externa, para probar luego un cambio cada vez. Se mantienen Testarossa y los gates. Los roles fijos se mantienen, decisión con su razón: la evidencia del post es un benchmark de mesa de soporte, y la medición propia del repo (`harnessing/hooks/guard_agent_dispatch.py`, medida el 21 de septiembre de 2026) pone a la tripulación con nombre en un 4 % del uso de la semana, frente al 32 % de `general-purpose`. Margen de palabras según el gate: `harnessing/doctrine/universal.md` en 3210 de 3300 (el tope subió de 3200 a 3300 al restaurar tres frases de razón que `6b8e405` había recortado; se lee a demanda, no es coste fijo) y `condensed.md` en 798 de 800, así que un cambio en esta última obliga a recortar |
| P27 | **Aprobada y después retirada el mismo día por D42; sin construir. Va después de brainia 8.0.0 y de D40, porque toca los mismos instaladores.** Actualizar buistack con un solo paso. Hoy son `git pull`, el instalador de harnessing o de devaing, `/devaing-init` en cada proyecto y `/update-brainia` en la instancia; el `README.md` raíz no lo explica y nada avisa de una versión nueva. | Lo aprobado: (1) un comando único, que también corre un agente al pedirle "actualiza buistack", baja la versión nueva, actualiza lo que esté instalado y dice qué cambió; (2) un aviso corto al abrir sesión cuando hay versión nueva, sin actualizar nada por su cuenta; (3) si una versión muda la estructura de las notas, muestra qué va a mover y espera el sí. Mientras tanto, el `README.md` raíz lleva una sección para el agente de quien ya tiene buistack (aprobada, se hace con D40). Por resolver al construir: el aviso necesita red y el contrato de instalación la prohíbe en los instaladores; cómo se comporta con la instalación por plugin; y que un `git pull` no pise cambios locales del clon |

## Hallazgos de la lectura de brainia

Resultado de leer las skills, los archivos de instalación y los scripts de brainia, y
parte de harnessing y devaing. Cada punto dice si lo comprobé yo en el código o si es lo
que reportó un agente de lectura y no lo he contrastado. La lista de lo que no se leyó
está en "Lo que no se sabe".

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
  `url-dump`, `scout`, `weekly-checkin` y el núcleo de `meeting-transcript`.
  `weekly-checkin` y `braindump` mandan ejecutar `date` con Bash, así que solo valen si
  el asistente puede obtener la fecha real. Reportado por agentes, salvo lo de
  `braindump`, que leí yo.
- Piden shell: `knowledge-consolidation` (fecha, mover archivos a `vault/inbox/archive/`),
  `update-brainia`, `brainia-update.sh` e `install.py`. `install.py` copia la instancia
  con una copia de archivos que se podría hacer a mano, pero el hook, la edición de
  `~/.claude/settings.json` y `git init` no. Comprobado en la cabecera de `install.py`.
- Registrar el hook `guard-vault-writes.py` no forma parte del instalador. Comprobado
  (`install.py`, cabecera).

**Incoherencias dentro de brainia** (higiene previa a cualquier rediseño)
- `SETUP.md` ("Method 3") añade como `upstream` el repo `huytieu/COG-second-brain`; el
  script de actualización apunta por defecto a buistack. Comprobado. **Resuelto en 5.4.1**,
  junto con la skill `update-brainia`, que hacía lo mismo.
- La skill `update-brainia` dice que `06-templates/` es contenido del usuario que nunca se
  toca, pero `brainia-update.sh` sobrescribía `06-templates/people-profile-template.md` y
  `vault/fronts/people/README.md`. Comprobado. **Resuelto en 5.4.1:** la promesa gana, los
  dos archivos (y `.gitignore`) son arranques que se copian una vez y la actualización no
  toca, y `SETUP.md`, los docs y el script dicen lo mismo.
- La lista de archivos de framework de esa skill no incluye `.claude/agents/`, los packs
  de `fronts/` ni `hooks/`. Comprobado en el extracto leído; `AGENTS.md` dice que se
  actualizan. **Resuelto en 5.4.1:** la skill ya no tiene lista propia.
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

### Segunda lectura: onboarding, hooks, superficies, harnessing y devaing

**Onboarding y núcleo de brainia** (leído por mí)
- El onboarding recoge nombre, intereses (para el brief de noticias), proyectos y
  vigilancia competitiva. No recoge cómo trabaja la persona. Genera `MY-PROFILE.md`,
  `MY-INTERESTS.md`, `MY-INTEGRATIONS.md`, la vigilancia si se mencionó, una nota hub por
  proyecto (con una fila en `vault/map.md`) y la guía de bienvenida.
- La nota hub de proyecto es una plantilla casi vacía: "What is this project? [leave for
  user to fill]". Es la nota de entrada de cada proyecto y no hay plantilla que recoja
  cómo trabaja la persona. El veredicto de `office-hours` y las demás notas caen en la
  misma carpeta, pero sin una estructura para el proceso.
- El paso 0 del onboarding ejecuta `python install.py`. Con Claude Code, eso exige shell.
- Hay dos guías de bienvenida y no dicen lo mismo. La que el onboarding genera, a partir de
  la plantilla de su skill, lista 7 skills (hay 12 en el núcleo); su sección "Keeping
  brainia Updated" manda a `/update-brainia` y a `bash brainia-update.sh --check`. La que
  viene ya hecha, `vault/inbox/WELCOME-TO-BRAINIA.md`, nombra solo 5 (`/onboarding`,
  `/braindump`, `/weekly-checkin`, `/knowledge-consolidation` y `/update-brainia`) y en su
  sección "Keeping brainia updated" manda solo a `/update-brainia`. `braindump`,
  `daily-brief`, `url-dump` y `scout` abren con "Welcome to Brainia!". Sigue siendo residuo
  de COG lo que la skill escribe en las notas del usuario ("Processed by COG Brain Dump
  Analyst", "Curated by COG News Curator", "Processed by COG URL Curator", "Generated by COG
  Weekly Check-in Skill") y los títulos "# COG ... Skill" de las skills del núcleo.
- `braindump` exige ejecutar `date` con Bash para el sello de tiempo y "never guess". Sin
  shell no puede cumplir esa regla tal cual. Su sección "Learning and Adaptation" promete
  seguimiento de precisión y aprendizaje sin ningún mecanismo que lo haga.
- `braindump` no tiene un paso de detección de personas: solo extrae inteligencia
  competitiva de lo que esté en la lista de vigilancia.

**Hooks y superficies** (reportado por un agente, no comprobado salvo donde se indica)
- `guard-bulk-extraction.py` solo bloquea la herramienta Read sobre rutas con "llm
  memories" o archivos `conversations.json`: es una regla del autor, exclusiva de Claude
  Code, y se salta con Bash o Grep.
- Los tests de `guard-vault-writes.py` no cubren symlinks (aunque `AGENTS.md` dice que se
  resuelven) ni Bash. `test_install.py` compara bytes y marcadores, no ejecuta el
  comportamiento del hook.
- Gemini y Kiro portan 7 de las 12 skills del núcleo. Cursor es un único `.cursorrules`
  que dice "17 skills". El validador usa Gemini como referencia, así que una skill de
  Claude que nunca se porta no se detecta. El control de procedencia por hash prueba que
  alguien ejecutó `--update`, no que revisó el port.
- `comprehensive-analysis` es una skill del núcleo que necesita `gh`, Linear, Slack y
  PostHog, y guarda en `[CUSTOMIZE: path/to/briefs/]` aunque `AGENTS.md` la enruta a
  `vault/cross/`. Contradice la regla de que el núcleo no lleva herramientas de dominio.
- `TO-DO.md` dice "no marketplace entry" aunque existe `marketplace-entry.json`, y remite a
  una sección de `CLAUDE.md` que ahora es un cascarón.

**Harnessing** (reportado por un agente)
- `harnessing-init` hace 3 preguntas y una confirmación, crea la instancia con
  `profile.md` y los archivos de capa que falten, y ejecuta `python install.py` (enlaces a
  `~/.claude`, agentes, hooks). Supone bash, Python y `~/.claude`. No tiene camino sin
  shell. Lo portable para un Drive: el texto de la doctrina, las plantillas `front.md`,
  `root-personal.md` y de perfil, y las comprobaciones C1 a C4, C7 y C8 de la auditoría.
- Los dos hooks (inyectar doctrina al inicio y vigilar el despacho de agentes) solo
  funcionan en Claude Code y abren en fallo. No actúan en Codex, Gemini ni en un asistente
  de chat.
- `harnessing-audit` tiene 12 comprobaciones pero el informe lista solo C1 a C8.
- **`office-hours` sí cubre un negocio que ya funciona:** sus etapas incluyen "has users" y
  "has paying customers", y su veredicto se escribe en `vault/projects/<slug>/` o
  `vault/inbox/` si brainia existe, o en la instancia de harnessing si no. La descripción
  lo presenta "antes de que exista código o plan", y su `HARD GATE` impide proponer
  implementación, lo que choca con pedir mejoras y análisis de crecimiento. **Resuelto en la
  etapa 4 (D34):** con clientes que pagan, la skill diagnostica y recomienda.

**Devaing** (reportado por un agente)
- Exige GitHub CLI, git y una suscripción de Claude Code: inviable con Drive y chat.
- No detecta brainia en disco. Brainia sí detecta a devaing (el frente `code`). La regla
  "sugerir, nunca requerir" está en `devaing-init`, no en su `AGENTS.md`. La lectura de los
  cuerpos de las skills fue solo por búsqueda.

## Prueba 1: el caso sobre el modelo actual de brainia

Se instaló una instancia real (`install.py --instance`, con un `HOME` aislado) en una
carpeta temporal fuera del repo y se montó encima un caso sintético equivalente al del
usuario (un profesional autónomo de servicios con un negocio y un frente de finanzas
personales), siguiendo las reglas de brainia tal como están. Se comprobó a mano la
estructura, el enrutado y los punteros a fuentes. **No se ejecutaron las skills**: son
conversacionales y hacen falta en un agente, así que el comportamiento con un asistente
conectado a un Drive no está probado.

**Cómo se mapea**

| Caso | En brainia |
|---|---|
| `Autonomo/` con las hojas de cálculo | Carpeta hermana del cerebro: es el **frente**, guarda las fuentes |
| El negocio y sus notas `.md` | **Proyecto** `consulta`: una fila en `vault/map.md` y una carpeta plana en `vault/projects/consulta/` |
| Finanzas personales | Frente (carpeta hermana) y notas en `vault/fronts/finanzas-personales/` |
| Reglas generales de la persona (idioma, tono, qué datos no entran) | `vault/me/MY-PROFILE.md` |
| Instrucción de dónde está el vault | `AGENTS.md` y `CLAUDE.md` en la raíz del contenedor, a mano |

Esto suavizó P8, ya resuelta por D13: el patrón "frente como carpeta física con proyectos dentro" es el que
brainia ya usa para el software (`Code/<proyecto>`, con la fila de `map.md` apuntando a esa
carpeta). Lo que el caso pone en `AI/autonomo/` como `.md` heredables pasa a ser, en
brainia, conocimiento en el vault; la carpeta física del frente guarda las fuentes.

**Lo que aguantó sin doblarse**
- La regla de enrutado, la fila de `map.md` con `Working folders` apuntando al frente, y la
  separación entre conocimiento y fuentes.
- Los punteros a fuentes con el formato `[Source: ruta | fecha | confianza]`: los dos
  resolvieron.
- Un negocio como un proyecto plano con unas pocas notas.

**Lo que se dobló o faltó**
1. **La instancia es demasiado grande para el modo ligero.** 110 archivos, de los cuales
   14 son el vault; el resto es la copia del framework (Gemini, Kiro, Cursor, scripts,
   documentación, `CHANGELOG.md`).
2. **El vault llega con una persona impuesta.** `BRAINIA-MENTOR-CHARTER.md` y cuatro hilos
   de mentoría (dirección, carrera, finanzas, crecimiento) con texto de plantilla para
   editar. Un asistente operativo para un negocio no lo pidió, y el hilo de finanzas se
   solapa con el frente de finanzas personales. Habría que borrarlo o dejarlo opcional.
3. **No hay tipo de nota para "cómo funciona el negocio".** La convención pide prefijos de
   tipo en el nombre (`braindump-`, `research-`, `meeting-`...) y ninguno encaja con el
   resultado de una entrevista. Se inventaron `proceso-`, `contexto-` y `analisis-`. La
   nota hub de proyecto ofrece "What is this project?" y poco más.
4. **Se pierde la jerarquía dentro del proyecto.** Lo que el caso separaba en `<lugar>` y
   `crecimiento` queda como cuatro archivos en una carpeta plana. Funciona con pocas notas;
   deja de poder expresar "esta regla vale solo para el lugar". La regla de leer todo el
   proyecto antes de responder escala mal si crece.
5. **Los punteros a fuentes dependen de la profundidad.** Resuelven con cuatro `../`
   porque el contenedor tiene la forma esperada. Si el asistente solo ve una parte de un
   Drive, o las hojas de cálculo están fuera de la carpeta compartida, se rompen (P10).
6. **Una aseguradora y un cliente recurrente mencionados en el análisis de crecimiento no
   tienen dónde vivir.** `vault/fronts/people/` es para personas (P12).
7. **No hay dónde poner una tarea recurrente de un proyecto.** Las skills propias solo
   existen para frentes con pack y se copian a `.claude/skills/`, que es de Claude Code
   (P4).
8. **El puntero de la raíz es manual**, como ya decía `AGENTS.md` (P14).
9. Un hallazgo menor: el `README` que se instala en `vault/fronts/people/` trae un ejemplo
   con el nombre de un proyecto concreto (residuo, P16).

**Lectura del resultado.** El núcleo del modelo (enrutado, separación de fuentes y
conocimiento, citas) **aguantó**. Lo que falla es lo que rodea al núcleo: el tamaño de la
instancia, la persona preinstalada, la falta de plantillas para trabajo de negocio y las
piezas ausentes (entidades, tareas recurrentes). Eso son adiciones y recortes, no un
cambio de modelo. La única pieza que sí toca el modelo es el punto 4, y con un negocio
pequeño no ha hecho falta: conviene dejarlo como pregunta abierta y probarlo cuando un
proyecto crezca.

**Inclinación: ajustar, no rehacer.** Lo que habría que construir de cero es el modo
ligero (instancia pequeña, sin persona preinstalada) y las plantillas de aterrizaje.

## Coste en contexto

Medido con `harnessing/scripts/context_weight.py` sobre una instancia real de brainia y con
recuentos de palabras. La herramienta estima 4 caracteres por token, así que sirve para
comparar piezas, no para facturar.

| Pieza | Cuándo se carga | Tamaño |
|---|---|---|
| `CLAUDE.md` de brainia, que importa `AGENTS.md` | **Siempre, y en cada subagente que arranca de cero** | `AGENTS.md`: 7.051 palabras, unos 51 KB. En total unos **13.000 tokens por agente** antes de la primera llamada |
| Nombres y descripciones de las 12 skills | Siempre | 203 palabras en total. Barato |
| Cuerpo de cada skill | Solo al invocarla | Entre 502 y 3.683 palabras (23.803 en total). Funciona como carga progresiva |
| Agentes de trabajo (7) | Al despacharlos | 1.482 palabras en total |
| Doctrina condensada de harnessing, como referencia | Siempre | 798 palabras según el gate (la tabla se escribió con 768) |

**Lo que se ve.**
- **El problema no son las skills sino `AGENTS.md`.** Pesa unas nueve veces la doctrina
  condensada y se paga siempre. Unas **3.000 palabras (el 43%) son una descripción de cada
  uno de los 19 comandos**, que ya están descritos en su propio `SKILL.md`: se paga dos
  veces, y la copia siempre cargada es la cara.
- El gate del repo limita las palabras de la doctrina y de las descripciones de skills,
  pero **no limita `AGENTS.md` de brainia**. El tope existe donde se pensó y no donde más
  pesa.
- La Prueba 1 trajo un coste distinto: el protocolo "lee primero `vault/cross/` y
  `vault/fronts/`" y la regla de leer los archivos del proyecto antes de responder no
  tienen límite. Con un proyecto grande, o con un asistente que lee un Drive, se lee todo
  cada vez. Falta un índice que permita leer solo lo necesario.
- Las propuestas de este documento (entidades, ficha de personas, tipos de nota)
  **añaden** contexto si no se acotan.

### Resultado del recorte

`AGENTS.md` (4.138 bytes) y `CLAUDE.md` (606) suman 4.744 bytes, unos **1.200 tokens por
agente**, frente a 52.348 bytes y unos 13.000 antes: una reducción de alrededor del 91%.
Medido con `context_weight.py` sobre una instancia nueva creada con `install.py --instance`
y con `HOME` aislado. La instancia trae `docs/` porque el instalador copia la carpeta entera.

Qué quedó siempre cargado: identidad, frente y proyecto, la regla de enrutado, la frontera
de escritura, brain-first y citas, workers, integraciones, la lista de comandos y los
punteros a lo que se lee a demanda. Qué pasó a `docs/` (se lee solo al necesitarlo):

| Archivo | Contenido |
|---|---|
| `docs/commands.md` | Una línea por comando (cuándo usarlo, dónde cae la salida, ruta de su `SKILL.md`), el inicio rápido y "de la idea a la memoria". Es el índice para los agentes sin skills nativas |
| `docs/vault-structure.md` | Frentes, estructura completa del vault, frontera de escritura con el hook, CRM de personas. Texto movido tal cual |
| `docs/workers.md` | Agentes de trabajo, despacho y regla de salida. Texto movido tal cual (retirado en la etapa 3 de la sesión 2, D31) |
| `docs/configuration.md` | Identidad, integraciones, configuración, paquetes de frente, versión, formato de tareas, filosofía. Texto movido tal cual |

**Qué se perdió o cambió, para que se vea:**
- Se eliminó la descripción de cada comando de `AGENTS.md` (unas 3.000 palabras). Vive en
  cada `SKILL.md`; el índice conserva la salida y la ruta. Un agente sin skills nativas
  tiene ahora que abrir el `SKILL.md` para el procedimiento, que antes tenía resumido.
- El detalle de las reglas ya no está siempre cargado: el agente lo lee si la tarea lo pide.
  Es instrucción, no cumplimiento, como dice la doctrina: no hay forma de comprobar que lo leyó.
  Para mitigarlo, lo que causa daño si se ignora (la frontera de escritura, los datos
  sensibles de terceros, citar las fuentes) se quedó en `AGENTS.md`.

**Cambios que el recorte arrastró** (todos comprobados con los validadores del repo):
`validate-agent-surface.sh` ahora comprueba `docs/commands.md` en lugar de `AGENTS.md`;
`brainia-update.sh` y la skill `update-brainia` (y su port de Gemini, resellado con
`check_surface_provenance.py --update`) traen `docs/*.md`; el hook global
`guard-bulk-extraction.py` apuntaba entonces a `docs/workers.md` (retirado en la etapa 3), así que un hook ya instalado se
reporta como caduco hasta repetir `install.py`; el gate suma el tope.

**Dos huecos que el recorte no cierra:**
- `.cursorrules` duplica por su cuenta el contenido de `AGENTS.md` y dice "17 skills" (archivo borrado en la sesión 2, D22).
  Está fuera del alcance de D12 y sigue sin sincronizarse.
- Una instancia ya instalada conserva su `AGENTS.md` largo hasta actualizarse, y la
  skill de actualización antigua no trae `docs/`. Solo el script o la skill nueva lo hacen.

## Procedencia y reutilización

D10 pide que el stack no reutilice skills ni código de otros proyectos. Esto es lo que hoy
hay que reescribir o retirar. El estado de cada punto indica si lo comprobé yo.

| Qué | De dónde viene | Estado |
|---|---|---|
| Skills del núcleo de brainia: `braindump`, `daily-brief`, `weekly-checkin`, `knowledge-consolidation`, `url-dump`, `meeting-transcript`, `comprehensive-analysis`, `auto-research` | Línea de COG (huytieu), según las primeras menciones del CHANGELOG (versiones 2.0 a 3.4) | Comprobado por fechas del CHANGELOG y por `git blame` (91 a 97 % de líneas del commit de importación). **Etapa 3:** tres retiradas y el resto reescritas en sala limpia (D32) |
| `brainia-update.sh`, `validate-agent-surface.sh`, `update-brainia` | Línea de COG. La URL del repo upstream de COG se retiró del script en la sesión 2 (D27) | Comprobado en el script. **Etapa 3:** reescritos en sala limpia (D32) |
| Agentes de trabajo y ficha de personas | Introducidos en COG 3.5, que los declara inspirados en gstack y gbrain | Comprobado en el CHANGELOG. **Etapa 3:** seis agentes retirados (D31); `people-updater`, la plantilla y el README de personas reescritos en sala limpia |
| Carta de mentor y sus hilos (`COG as Mentor`) | Marca de COG en el texto | Comprobado en la instancia. **Etapa 3:** reescritos en sala limpia; el mentor sigue siendo opcional |
| `harnessing/skills/office-hours` | Adaptada de gstack (MIT), con su aviso dentro del archivo | Comprobado. **Etapa 4 (D34):** reescrita en sala limpia; la atribución pasa a `harnessing/SOURCES.md` como inspiración |
| `devaing/scripts/`: `aggregate_benchmark.py`, `generate_report.py`, `improve_description.py`, `package_skill.py`, `run_eval.py`, `run_loop.py`, `utils.py` y `quick_validate.py` | Parecían el conjunto de scripts de la skill `skill-creator` | **Resuelto en la sesión 2 (D28):** siete retirados, `quick_validate.py` reescrito desde cero sobre un lector de frontmatter propio, con pruebas. El origen se anota en `harnessing/SOURCES.md` |
| `devaing/scripts/check_integrity.py` | Parece propio | No verificado; ahora revisa también `body.md` |
| Skills externas que devaing invoca si están instaladas (cinco de Pocock y tres agentes de Compound Engineering) | No se incluyen en el repo: se prueban en el momento de uso y, si faltan, se ejecuta un respaldo en línea | Comprobado en `devaing/STRATEGY.md`. Es un uso, no una copia (ver P20) |

**Advertencia de licencia.** Brainia lleva los copyrights de Huy Tieu y de builes-carlos
bajo MIT, y MIT exige conservar el aviso mientras permanezca una parte sustancial del
código o texto original. **No se retiran avisos, cabeceras ni el copyright de COG hasta
que todo el texto derivado esté reescrito.** Esto no es asesoría legal; si importa,
conviene que alguien lo confirme.

**Reescribir no es parafrasear.** Un texto reescrito leyendo el original sigue siendo
derivado. Para que la reescritura sea independiente hay que partir del comportamiento que
se quiere y de las reglas propias del stack, no del texto que se sustituye. Esto condiciona
cómo se ejecuta: la especificación de niveles, el onboarding y los tipos de nota de este
documento son el punto de partida.

**Procedencia como inspiración.** `SOURCES.md` ya separa lo que se tomó de lo que se
descartó. En la etapa 4 se añadieron COG y gbrain, las dos fuentes más grandes de brainia, con un lenguaje de inspiración ("la idea que nos interesó fue...") y no de adopción. Las
frases tipo "borrows directly" del README de brainia pasan a "inspired by".

## Restricciones que no se negocian

- **Sugerir, nunca requerir.** Ningún módulo falla porque otro esté ausente.
- **El repo es público.** Los casos entran anonimizados y genéricos. Nada de un usuario
  concreto en ningún blob, mensaje o tag.
- **El contexto es el recurso a proteger (D11).** Lo siempre cargado se mantiene mínimo y se mide; lo demás se carga al invocar.
- **El contexto tiene presupuesto.** Cada descripción de skill nueva gasta el tope
  compartido que aplica el gate. Se empieza por plantillas y documentos, que no cargan
  nada, y se limita a una skill nueva.
- **Procedencia.** Otros proyectos son inspiración, no fuente: ni skills ni código reutilizados (D10). Los avisos de licencia se conservan mientras quede texto derivado.
- **Versiones por módulo.** Un cambio en brainia no sube la versión de otro módulo.
- **Datos de terceros.** El árbol guarda contexto del negocio, nunca datos de personas
  atendidas. La plantilla de raíz lo dice. Las fuentes (hojas de cálculo, archivos) se
  referencian desde el árbol y viven fuera de él. Si el trabajo toca datos sensibles de
  terceros, hay que acotar el acceso del asistente a la carpeta del árbol y nada más.

## Orden de trabajo propuesto

0. Hecho: Prueba 1, el caso sobre el modelo actual (ver su sección).
1. Raíz como catálogo con router para agentes (D1, D5): **hecho en la sesión 1**, con la ruta sin shell como provisional (P24).
2. El modelo del vault (P8) está decidido por D13, y los nombres de archivo (P1), los enlaces
   (P9) y las entidades (P12) por D17 y D24. Hechos los enlaces, el índice de entidades y los
   nombres del modo ligero (etapa 2).
3. Lo que condiciona el camino sin shell (P5, P10, P14, P15) está decidido por D21 y D26
   (escritura solo dentro de `vault/`, modo ligero sin copia). **Hecho en la etapa 2.**
4. Modo ligero de brainia (**hecho en la sesión 2, etapa 2**): instancia mínima y sin mentor por defecto (D4, P18), entrevista
   de entrada (la externa si existe, en línea si no) y aterrizaje en el vault con tipos de
   nota y hub para negocio (D3, P7, P19), con las fichas de personas apagadas por defecto
   (P13).
5. Texto y higiene en un solo pase: Obsidian como visor opcional (D6, P11) y el residuo de
   COG y las incoherencias (P16). **Hecho en la sesión 2 (D27).**
6. Fuente única de las plantillas de capa, incluidas las neutras (P2, P17). **Hecho en la sesión 2: en harnessing (D18) y, en la etapa 2, las plantillas de nota de brainia (`06-templates/`).**
7. Plantilla de skill de tarea recurrente (P4, **hecha en la sesión 2**, D20) y lugar de pendientes (P3, D19, **hecho en la etapa 2**).
8. Revisar el tamaño de brainia (P6). **Hecho en la sesión 2 (D22):** adaptaciones parciales retiradas.
9. Contexto (D11, D12, P22): **hecho en la sesión 1.** `AGENTS.md` y `CLAUDE.md` pasaron de unas 7.200 a 703 palabras al medirlo en el commit `a325ea8`; con la etapa 2 el gate imprimía 765 de 770 y con la etapa 3, 730 (el paso del gate sobre la huella de contexto imprime la cifra vigente), con índices a demanda en `docs/` y el tope activo en el gate. `.cursorrules` se borró en la sesión 2 (D22). En la etapa 3 las skills reescritas quedaron entre 380 y 1.150 palabras (antes entre 1.100 y 3.900).
10. Procedencia (D10): el origen y la licencia de `devaing/scripts/` están resueltos (ver `harnessing/SOURCES.md`; siete scripts retirados y uno reescrito). Lo derivado de brainia se reescribió en sala limpia o se retiró en la etapa 3 (D28, D30 a D33); el aviso de COG se conserva (D33). `SOURCES.md` cubre COG y gbrain y `office-hours` se reescribió en la etapa 4 (D34, D35).
11. Doctrina frente a modelos más capaces (P26; post "Unhobbling agent harnesses", https://claude.dev/blog/unhobbling-agent-harnesses/): aplicados en `e176e67` los arreglos de texto, la delegación por criterio, el tope de rondas y la comprobación contra el diff; el dueño decidió P23 (D14), el esfuerzo por rol (D15) y la eval (D16); el piloto y la eval 2 están registrados en D16. La eval 2 (tareas más grandes con la tripulación disponible) se corrió en la sesión 3 y no pudo medir la delegación: el líder no despachó nunca. D14 se implementó igualmente por decisión del dueño (devaing 1.3.0, P23 cerrada). La eval 3 (sesión 4) midió el esfuerzo con la delegación pedida al líder y cerró D15. Lo abierto: el efecto de D14.

## Lo que no se sabe

- **Quién usa brainia hoy.** No hay datos de uso en el repo. El historial muestra
  actividad de su autor, no adopción.
- **Cómo se comporta un asistente real sobre el vault.** La Prueba 1 comprobó la
  estructura a mano, no las skills ni el comportamiento con un Drive.
- **Cómo organiza gstack, la referencia que se citó.** No se verificó. La idea que sirve
  es la de escaparate y producto, no su estructura literal.
- **Lo que se leyó y lo que no.**
  - Leído por mí: `front-sync`, `onboarding` y `braindump` (salvo la plantilla de salida del
    braindump, líneas 125 a 205), `brief-people-updater`, `AGENTS.md` de brainia entero,
    fragmentos de `install.py` y de `brainia-update.sh`.
  - Leído por agentes (informes, con las citas contrastadas solo en parte): las demás
    skills del núcleo, `install.py`, `SETUP.md`, `brainia-update.sh`, los hooks y sus
    tests, los scripts de validación, `front.py`, `TO-DO.md`, las superficies de Gemini,
    Kiro y Cursor, y las skills, plantillas y hooks de harnessing.
  - Sin leer o solo por búsqueda: `guard-vault-writes.py` (solo sus tests), los cuerpos
    `body.md` de las skills de devaing, las skills del frente `work` y los agentes de
    brainia salvo `brief-people-updater`, `CHANGELOG.md` más allá de 120 líneas, y las
    demás adaptaciones de Gemini y Kiro.
- **Efecto de reutilizar el implementador (D14) y de fijar el esfuerzo por rol (D15).** D14 está implementada sin línea base y sigue sin medirse. D15 se decidió con la eval 3, que cubre una tarea de texto y una de código, pequeñas, con dos ejecuciones por celda y agentes que no podían ejecutar su código; no se midió `medium` en código, ni faber en `low` con testarossa en `high`, ni ningún cambio grande.
- **Trabajo Direct y fase abierta.** D29 lo redujo: tras un envío solo a main, `devaing-ship` fusiona main en la `phase-<n>` abierta. Sigue sin resolverse el trabajo Direct que llegó a main y no se envió antes de que se envíe la fase: puede entrar en conflicto en el paso 0c. Está en `CONTEXT.md`, en las limitaciones conocidas.
- **Hooks sin pruebas.** Desde la etapa 3, solo el adaptador `brainia/global-hooks/install.py` no tiene pruebas (`guard-bulk-extraction.py` sí); el gate cubre el guardia de despacho, el hook de inyección de la doctrina y el instalador de harnessing, y el guardia del vault y el instalador de brainia. Está en `CONTEXT.md`, en las limitaciones conocidas.
- **Qué hizo exactamente el usuario del caso con la entrevista.** Probablemente usó un
  `grill-me` externo, pero no se sabe. La skill `office-hours` del repo cubre negocios que
  ya funcionan y, desde la etapa 4 (D34), diagnostica y recomienda con clientes que pagan. Falta ver el contenido de lo que produjo para saber qué replicar.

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
  agentes con preguntas abiertas. Se añadió la sección "Hallazgos de la lectura de brainia", con cada punto
  marcado como comprobado o reportado. Lo más relevante para el rediseño: ninguna skill
  resuelve entidades, Obsidian es solo sintaxis, el modo ligero es viable para captura y
  revisión pero no para actualizar, y brainia arrastra incoherencias y residuo de su
  origen (COG) que un usuario nuevo notaría.
- Segunda lectura (onboarding, `braindump`, hooks, superficies, harnessing, devaing). Cambios
  principales: brainia ya nombra a `grill-me` como paso externo (P7 y D3 matizados);
  `office-hours` sí cubre negocios en marcha; las plantillas de proyecto de harnessing son
  de código (P17); y el aterrizaje de lo que descubre una entrevista, la nota hub de
  proyecto, está casi vacío.
- **Revisión del documento entero.** Se corrigió: la afirmación de que el árbol del caso
  "ya es un vault" (ahora parcial); un error en P3 (el `TO-DO.md` de brainia es el trabajo
  del framework, no una lista del usuario); una frase de P7 que seguía desafiando una D3
  ya matizada; el término "grill" en la arquitectura y en la especificación de niveles; y
  el orden de trabajo, que omitía P5, P10, P14 y P15. Se añadió un hallazgo que cambia la
  especificación de niveles: en brainia un negocio propio es un proyecto plano y no un
  frente con proyectos dentro (P8).
- **Prueba 1** (ver su sección): instancia real en una carpeta temporal con un caso
  sintético. El núcleo de brainia aguantó; faltan adiciones y recortes alrededor. P8
  se suavizó. Inclinación: ajustar, no rehacer.
- Se trasladó la Prueba 1 a decisiones: D8 (ajustar, no rehacer), D9 (negocio propio como
  proyecto plano con frente físico), D4 concretada, P8 resuelta provisionalmente (D13 la confirmó después), y P18 y
  P19 nuevas (contenido del modo ligero y tipos de nota para negocio).
- **Principio de procedencia (D10).** El autor decidió que otros proyectos son inspiración y
  no fuente, y que no se reutilizan skills ni Python de terceros. Se hizo el inventario
  (sección "Procedencia y reutilización"): skills y scripts heredados de COG, `office-hours`
  adaptada de gstack, y siete scripts de `devaing/` que parecen proceder de la skill
  `skill-creator`, sin aviso de procedencia y sin comprobar. Se añadieron P20 y P21 y el
  paso 9 del orden de trabajo.
- **Criterio de contexto (D11).** El autor aclaró que no busca monetizar sino no sobrecargar
  el contexto. Se midió: unos 13.000 tokens por agente en una sesión de brainia, casi todo
  `AGENTS.md`, con el 43% duplicando los `SKILL.md`; las descripciones de skills pesan 203
  palabras, así que ahí no está el coste. Se añadieron la sección "Coste en contexto", P22
  y el paso 9 del orden de trabajo.
- **Tope de contexto (D12).** El autor fijó 770 palabras para lo siempre cargado de una
  sesión de brainia. Se comprobó que hoy son unas 7.200 y que la sección de estructura del
  vault sola ya lo supera, así que el tope exige mover casi todo a archivos a demanda. No
  se activó en el gate: habría puesto el CI en rojo hasta hacer el recorte.
- **Recorte de contexto (D12 cumplido).** Se redactó un `AGENTS.md` de 612 palabras y un
  `CLAUDE.md` de 91, y se movió el resto a `docs/commands.md`, `vault-structure.md`,
  `workers.md` y `configuration.md`. Se actualizaron el validador, el actualizador, la skill
  `update-brainia` y su port, el manifiesto, el hook global, `GEMINI.md`, el README, SETUP,
  CONTRIBUTING y AGENT-SUPPORT, y se añadió una nota `[Unreleased]` al CHANGELOG sin subir
  de versión. Pasan `validate-agent-surface.sh`, `check_surface_provenance.py`, las 47
  pruebas de hooks, `check_install_contract.py`, `doc_lint` y el paso del gate corrido en
  local. Un fallo propio por el camino: nombrar el archivo `worker-agents.md` chocaba con la
  comprobación que prohíbe `agents.md` en minúsculas; se renombró a `workers.md`.
- Fuera de esto, no se ha tocado nada más de brainia.
- **Revisión externa del repo.** Otro agente señaló tres cosas; se comprobaron las tres.
  El README de la raíz afirmaba que el gate busca contenido privado en todo el historial,
  pero ese paso se quitó en el commit `9eedab5`: se corrigió el README, se quitó el
  `fetch-depth: 0` que ya no usaba ningún paso y el resto en `CONTEXT.md`. `devaing/README.md`
  daba dos listas distintas de tres validaciones humanas, frente a las cinco de
  `STRATEGY.md`; tras leer las skills, la de cinco es la correcta y el README quedó alineado.
  La tercera (subagente fresco por issue) resultó mayormente falsa y quedó como P23.
- **Raíz como catálogo (paso 1).** Se añadió al `README.md` de la raíz la sección "If you
  are an agent given this link": elegir módulo por necesidad, mirar antes de crear, elegir
  ruta según las herramientas (con shell: instalador, reinicio y skill de arranque; sin
  shell: el árbol de `.md` del caso, provisional) y tres reglas fijas. `CONTEXT.md` anota
  por qué no hay `AGENTS.md` en la raíz. Se probó con agentes nuevos que solo recibían el
  link, en dos rondas; lo que siguen sin poder resolver solos quedó como P24.
### Sesión 1, después del cierre

Lo que sigue se hizo después de escribir "Cómo retomar", a raíz de revisiones externas:
la segunda (tras el pull request #12), la tercera (tras el #14), la de la lista del
actualizador (tras el #15) y la de las referencias a títulos (tras el #15 también, publicada
en el #16). Después vino una tanda sin número de pull request: ver el último punto.

- **Segunda revisión externa.** Confirmó cerradas la del gate y la de las validaciones, y
  P23 abierta (estado de entonces; D14 la decidió después y falta implementarla). Señaló tres nuevas, todas comprobadas: el recorte había quedado como
  `[Unreleased]` con `BRAINIA-VERSION` en 5.3.0, y la skill `update-brainia` se detiene si
  las versiones coinciden, así que no habría traído `docs/` (el script sí, porque compara
  archivos): se publicó como 5.4.0. Este documento no tenía entrada en `CONTEXT.md`: ahora
  la tiene. `devaing/STRATEGY.html` decía "Only 2 human validations": ahora dice cinco.
  Pendiente aparte: que la skill compare archivos y no solo la versión, como el script.
- **Chequeo de versión en el gate.** Para que lo anterior no dependa de recordarlo:
  `brainia/scripts/check_version_bump.py` falla si cambia un archivo que `install.py`
  entrega a una instancia (al principio la lista `FRAMEWORK_FILES` de `brainia-update.sh`;
  ver P25) y `BRAINIA-VERSION` no cambia. El gate lo corre contra la base del PR o la punta anterior
  en un push. Se probó con el caso que se escapó (`04348c4`, falla) y con el arreglo
  (`0211eb9`, pasa), en un clon superficial como el de CI. Causa del fallo original,
  anotada sin excusas: me revisé con mis propios supuestos y comprobé que lo cambiado
  funcionaba, no lo que implicaba para lo de al lado.
  Antes de proponerlo, un revisor nuevo lo atacó y encontró un bug (renombrar un archivo
  distribuido no se detectaba) y cuatro riesgos (tocar la versión sin subirla, la base
  equivocada en un PR si `main` se movió, un traceback si falla el fetch, una lista vacía
  que pasa en silencio). Se corrigieron los cinco y se probaron nueve casos en clones
  temporales, incluido un merge commit simulado. Coste aceptado: una errata en un archivo
  distribuido (el README de brainia, por ejemplo) exige subir el parche. Se va cuando la
  skill compare archivos en lugar de versiones.
- **Tercera revisión externa.** Confirmó la versión y el chequeo; las demás, comprobadas:
  - La skill `update-brainia` (y sus ports) añadía como `upstream` el repo original de COG
    y leía los archivos en la raíz del remote: dentro de buistack fallaba en la comparación
    de versiones, y el CHANGELOG de 5.4.0 afirmaba algo que solo valía con un upstream
    plano. Ahora la skill maneja `brainia-update.sh`, que resuelve remote y prefijo y
    compara archivos: queda resuelto también el pendiente de que la skill mirara solo la
    versión. Se probó contra buistack real con una instancia nueva: con la misma versión
    en los dos lados, detecta los archivos cambiados; con el remote apuntando a COG,
    avisa y dice cómo moverlo.
  - Al probarlo apareció un fallo anterior: `brainia-update.sh` estaba en git sin permiso
    de ejecución, así que `./brainia-update.sh`, como lo escriben todos los docs, fallaba
    en un clon nuevo. Corregido, y la skill usa `bash brainia-update.sh`.
  - `check_version_bump.py` comparaba commits y no veía lo no commiteado; ahora compara
    con el árbol de trabajo. Publicado todo como brainia 5.4.1, que el propio chequeo exigió.
  - `devaing/STRATEGY.html` se contradecía en "Dropped and why"; corregido, y la página
    avisa arriba de que es una foto de `STRATEGY.md`, que manda.
  - Un revisor nuevo atacó este cambio antes del PR. Encontró que `SETUP.md` (método
    manual) seguía enseñando la vía de COG y que una actualización conserva el modo local
    de cada archivo, así que en instancias existentes el validador se saltaba con "not
    found". Corregidos los dos: el método manual lee `brainia/<archivo>` de buistack y el
    script corre el validador con `bash`. También quedaron al día el comentario del gate,
    los mensajes del script que aún decían COG y dos pendientes de "Hallazgos de la lectura de brainia".
  - Título de este documento y este registro: ajustados. P23 seguía abierta entonces (D14 la decidió después y falta implementarla).
- **Revisión tras el #15, P25, la lista del actualizador.** Un verificador comprobó que `FRAMEWORK_FILES` estaba
  incompleta y desactualizada (ver P25). Se corrigió con 5.4.1 sin subir versión, y se
  añadió `brainia/scripts/check_framework_files.py` al gate: falla si la lista nombra un
  archivo no rastreado o si un archivo rastreado no está ni en la lista ni en las
  exclusiones documentadas. Se probó quitando una entrada, añadiendo un archivo rastreado
  sin listar y añadiendo una entrada fantasma, en una copia: los tres dan rc 1; en el árbol
  real, rc 0. También `SETUP.md` dejó de decir "COG" en la sección de actualizar.
  Una segunda verificación encontró cinco fallos más, corregidos: el chequeo de versión
  solo contaba `FRAMEWORK_FILES`, así que editar un arranque (la carta del mentor, `vault/`,
  `TO-DO.md`) pasaba sin subir versión, y ahora cuenta todo lo rastreado; las exclusiones
  eran patrones de directorio y un archivo nuevo en `vault/` pasaba sin clasificar, y ahora
  son rutas exactas; `vault/fronts/people/README.md`, `06-templates/people-profile-template.md`
  y `.gitignore` se actualizaban pese a la promesa de los docs, y ahora son arranques;
  el README decía que nada se sobrescribe sin aprobación, y describe ahora las dos vías
  (`--force` con copia `.backup-*`, interactivo con `y`, `n`, `d`, `b`); y este documento
  se contradecía en P25 y en lo de `06-templates/`.
- **Revisión de referencias a títulos (pull request #16).** Una revisión externa encontró que
  `docs/configuration.md` citaba el título "Keeping COG Updated", que ya es "Keeping brainia
  Updated". Se hizo en cuatro partes:
  - **Textos de cara al usuario.** Ninguno presenta la ruta de actualización ni saluda como
    COG: la nota de bienvenida y la guía de onboarding, el power de Kiro, los seis perfiles
    de frente, `docs/configuration.md`, el "Welcome to Brainia!" de `braindump`,
    `daily-brief`, `url-dump` y `scout`, la descripción de onboarding en `plugin.json` y los
    títulos de las skills del frente de trabajo. Las adaptaciones de Gemini y Kiro se
    revisaron y se resellaron.
  - **Entradas viejas del CHANGELOG.** La 5.4.0, 5.3.0, 5.2.0, 5.1.0 y 5.0.0 decían que
    `/update-brainia` actualiza una instancia; llevan una corrección que remite a 5.4.1, sin
    reescribir la historia.
  - **`doc_lint.py` de devaing comprobaba que un enlace llegara a un archivo, no su
    `#ancla`.** Ahora falla si el archivo destino no la ofrece: cabeceras ATX y setext (con
    el texto reducido como lo muestra GitHub: enlaces, entidades, énfasis), `id=` y `name=`
    explícitos, anclas codificadas, sin contar cabeceras en bloques ``` o ~~~ ni el
    frontmatter. Lee enlaces en línea, definiciones de referencia y `<a href>`. No revisa
    anclas de destinos que no son markdown, URLs ni otro HTML. Cada caso se probó en una
    copia (válido pasa, plantado roto falla) y el árbol real pasa.
  - **Lo que sigue diciendo COG, a propósito:** el crédito del motor (`AGENTS.md`, la
    licencia, el historial del CHANGELOG), y lo que la skill escribe en las notas del usuario
    ("Processed by COG ...") y los títulos de las skills del núcleo, que son residuo
    pendiente (ver Hallazgos) y no se tocaron para no abrir esta ronda a todas las skills.
- **Tanda posterior a la revisión de referencias.** Un verificador encontró que las
  correcciones al CHANGELOG, hechas añadiendo una nota, dejaban la frase falsa en pie: las
  entradas 5.0.0 a 5.4.0 se reescribieron en su sitio y quedan verdaderas por sí solas, con
  "corrected in 5.4.3". Este documento dejó de afirmar cuál es la versión vigente o qué pull
  request está pendiente, y sus dos guías de bienvenida se describen cada una según su
  archivo. Para cerrar la clase "la prosa cita una sección que no existe", `doc_lint.py`
  comprueba también las citas de secciones, con más precisión que alcance para que un
  documento correcto nunca ponga el gate en rojo. Una cita se comprueba solo si un documento
  markdown está ligado gramaticalmente a ella: `DOC section "X"`, `DOC's "X" section`,
  `the "X" section of/in DOC`, `section "X" of/in DOC` y, en español, `la sección / el
  apartado "X" de/del/en DOC`, donde DOC es una ruta que acaba en `.md` o un nombre suelto en
  mayúsculas de 3 o más caracteres que se resuelva a uno (`readme` y `UI` no son documentos). Un nombre suelto cuenta solo donde acaba el sintagma (`of SETUP.`), de modo que `the SETUP wizard` es una palabra común; el objeto de of/in/de/del/en debe ser a su vez un documento y una ruta seguida de `-`, de una letra o de otra extensión (`a.md.bak`) no lo es, y `README.md.` al final de frase sí.
  Una frase que solo menciona un documento (`Open README.md and click the "Settings" section
  in the app`) es prosa normal. Admite comillas rectas o curvas, guillemets o comillas
  invertidas. Nunca lee una URL o un nombre de
  archivo entre comillas. X debe ser una cabecera del documento nombrado (cualquiera de
  varios), resuelto contra el escaneo, la carpeta del archivo y la raíz, de modo que se lee
  un archivo fuera del escaneo y se avisa si un `.md` no existe. `<!-- doc-lint:
  ignore-section -->` en la frase permite mencionar un título viejo a propósito. Se eligió ampliar `doc_lint.py` y no
  un chequeo aparte porque ya tiene los archivos, las cabeceras y un paso del gate, y sus
  pruebas corren en el paso "Documentation lint tests". Encontró dos citas rotas reales:
  `TO-DO.md` apuntaba a `CLAUDE.md` para "Front packs", que vive en la sección
  "Front Packs" de `docs/configuration.md`, <!-- doc-lint: ignore-section --> y este documento citaba "Hallazgos" a medias. Sale como brainia
  5.4.3.
- **Lectura de un post externo y auditoría del arnés (P26).** Se leyó "Unhobbling agent
  harnesses" (Lance Martin, 8 de diciembre de 2026, https://claude.dev/blog/unhobbling-agent-harnesses/) y se corrió la auditoría de arnés de la
  skill claude-api sobre la doctrina de harnessing en el commit `a86ef3c`: 7 hallazgos, ninguno
  de confianza alta. La auditoría no cambió nada ni midió nada. Un parche de una revisión externa (`e176e67`) aplicó
  después varias de sus propuestas, y un grep halló siete `SKILL.md` de brainia con CRITICAL o
  IMPORTANT (un recuento posterior, con MUST, suma nueve: ver P26) y el paso 3 de `devaing-work` validando contra el informe; lo aplicado, lo abierto
  y lo que se conserva está en P26.
- **Piloto de la eval de la doctrina (D16).** Corrieron 6 ejecuciones reales (sonnet, 3 tareas con
  y sin doctrina, una repetición) más un sondeo, con el dueño aprobando el coste: 0,46 USD las seis
  ejecuciones juntas (el sondeo de 0,18 USD, con 7 turnos, es aparte y no está en esa suma) a precio de lista, uso del plan y no un cargo. T1 y T2 pasaron en las dos variantes y T3 falló en
  las dos por un falso negativo del comprobador (`check_t3` rechazaba "verifica contra lo que
  cambió el subagente"); los 6 arreglos son correctos a mano. Se amplió el comprobador para
  aceptar la referencia a lo que cambió el subagente, llamar al informe afirmación o puntero y el
  resultado "no confirmado", y los dos pasos reales son casos de prueba; las ediciones erróneas
  siguen fallando. Sin una diferencia medible de resultado ni de coste entre variantes, con una sola ejecución por celda. Las
  tareas son pequeñas y el agente no tiene Agent, así que la próxima eval necesita tareas más
  grandes y un lead con la tripulación; es un paso de diseño antes de gastar más.
- **Revisión externa de `f745422`, seis hallazgos cerrados.** (1) Los bucles de arreglo de
  `devaing-work` (pruebas, criterios de aceptación, hallazgos adversariales) tenían tres
  topes distintos o ninguno; esta tanda puso un tope de dos rondas y que terminen con la
  persona, con f/d/r en el arreglo adversarial. Esa redacción se afinó en la tercera tanda
  (la regla final está en su entrada, más abajo): el tope es por issue y no por fallo, y un
  hallazgo HIGH nunca se documenta. (2) Se restauraron en `universal.md` las tres
  frases de razón que `6b8e405` había recortado, y el tope del gate de ese archivo subió de
  3200 a 3300 (3210 palabras; se lee a demanda; el de `condensed.md` sigue en 800); las cifras
  de `harnessing/README.md` se rederivaron. (3) P8 figuraba como abierta en varios sitios aunque
  D13 la cerró: corregidos "Cómo retomar", P8, P24, el orden de trabajo y las menciones de P23;
  lo que cuenta el registro sigue siendo historia. (4) P26 (d) cita ahora
  `CLAUDE_CODE_SUBAGENT_EFFORT` y el parámetro `effort` de cada invocación, y enuncia todas las
  condiciones de que los workers no hereden el esfuerzo del lead. (5) El paso "Doctrine eval
  harness tests" corre las pruebas de la eval en el gate, con el checkout completo porque
  necesitan la historia (con profundidad 2 fallan). (6) La frontera del grading ya no depende de
  `PYTHONSAFEPATH` (Python lo ignora antes de la 3.11): un `python3` con `-I` va primero en el
  PATH, `run.py` exige Python 3.10 o más y una prueba planta `json.py` y `json/` sin la variable.
- **Segunda tanda de la revisión externa de `f745422`.** Dos revisiones independientes
  confirmaron seis puntos, todos cerrados. (1) La prueba del guardia de despacho dependía de
  los agentes instalados en la máquina; ahora el hook corre con un HOME temporal que contiene
  las definiciones del repo (`harnessing/agents/*.md`) y el módulo entero corre con un HOME
  vacío, de modo que pasa en una máquina limpia, y el gate corre la suite. De los hooks solo
  `brainia/global-hooks/` carece de pruebas y queda como limitación conocida en `CONTEXT.md`. (2) Los plugins de harnessing
  y de devaing subieron a 1.1.0 y un chequeo nuevo
  (`scripts/check_plugin_version_bump.py`, en el mismo paso del gate que el de brainia) exige
  subir su `plugin.json` si cambia cualquier archivo de la carpeta del módulo, que es la
  fuente del plugin; el de brainia no cambió y el marketplace no lleva versiones. (3) La cifra
  de palabras de todo el repo en `harnessing/README.md` se sustituyó por la orden que la
  mide. (4) D9, P8 y la Prueba 1 dejaron de leerse como provisionales; P23 pasó a decidida y
  sin implementar; P26 (d) y (f) reflejan D15 y D16, y (d) añade la precedencia del esfuerzo
  de turno y el valor por defecto de Sonnet 5.5. "Cómo retomar" y el README raíz listan los
  pasos nuevos. (5) El comentario del gate sobre el checkout superficial ya no era cierto con
  el checkout completo, y el paso de push solo trae el commit base si falta, para no volver
  superficial el clon. (6) El README de la eval describe el piloto sin tiempo verbal de
  futuro y remite a D16 para los resultados.
- **Tercera tanda de la revisión externa de `f745422`, harnessing y documentos raíz.**
  Dos revisiones de todo el repo confirmaron estos puntos, cerrados. (1) La prueba del
  instalador escribía el bloque de doctrina en el `CLAUDE.md` rastreado de `harnessing/` (o de
  `harnessing/hooks/`, según el directorio de trabajo) y ensuciaba el árbol, lo que a su vez
  haría fallar el chequeo de versión de plugins en un cambio que no tocara harnessing: las
  pruebas pasan ahora un proyecto temporal con `--path`, el `CLAUDE.md` sobrante de
  `harnessing/hooks/` se borró, y hay dos pruebas nuevas (el árbol fuente no se escribe, y una
  sección "## harnessing doctrine" sin marcadores no se duplica). (2) La misma causa de cara al
  usuario: `install.py` ya no escribe el puntero dentro de la carpeta de harnessing (lo
  detecta y lo informa como omitido), así que el arranque documentado deja el clon limpio, y
  los README dicen que el puntero se pide con `--path <proyecto>`. (3) El hook de inyección sí
  tiene pruebas; solo `brainia/global-hooks/` carece de ellas, y `CONTEXT.md`,
  `harnessing/AGENTS.md`, el comentario del gate y "Lo que no se sabe" lo dicen así. (4) Las
  cifras de `harnessing/README.md` se rederivaron del gate (techo de 4.159 palabras con
  harnessing solo, no 5.900, que sumaba la doctrina de devaing). (5) Los textos del guardia
  decían que niega solo despachos de roles con nombre sin modelo; el código niega todo
  despacho cuyo modelo no esté determinado, y un modelo fijado en la definición cuenta.
  (6) El árbol de `harnessing/README.md` situaba `SOURCES.md` bajo `doctrine/` y omitía
  `evals/` y `scripts/`; la descripción de `scripts/` en `CONTEXT.md` incluye el chequeo de
  versión de plugins, y el README raíz lista todos los pasos del gate. (7) En este documento:
  "seis puntos" en vez de "siete" en la segunda tanda, el sondeo de 0,18 USD aparte de los
  0,46 USD de las seis ejecuciones, el tope de 770 de D12 frente a los 798 de la condensada, el
  recuento de refuerzos en mayúsculas de P26 (nueve `SKILL.md`, dos solo con MUST) y la
  diferencia entre el esfuerzo por defecto de Sonnet 5.5 en Claude Code (`medium`) y en la API
  (`high`).
  Cambios de devaing de esta tanda, hechos por otro Faber: (a) una sola regla de rondas de
  arreglo, escrita una vez en `devaing/skills/devaing-work/body.md` y referida desde el resto:
  dos rondas por issue en total, contadas entre todos los bucles, y luego decide la persona;
  tras el tope, un fallo de pruebas o un criterio sin cumplir ofrece arreglar a mano,
  documentar o revertir; un hallazgo adversarial HIGH ofrece arreglar a mano o revertir, nunca
  documentar; los MEDIUM y LOW pueden documentarse; `devaing/DOCTRINE.md` dice lo mismo (por
  issue, HIGH nunca documentado) y sustituye tres enunciados distintos. (b) Modelo de fusión
  en todo el texto: el PR de la épica va a `phase-<n>`; `phase-<n>` llega a main solo en el
  paso 0c de `/devaing-ship`; el flujo Direct fusiona a main; tras fusionar la épica,
  `devaing-work` sincroniza `phase-<n>` y la QA se hace en `phase-<n>`. (c) El diff de revisión
  de la épica es de tres puntos contra un `origin/phase-<n>` recién traído. (d) `devaing-ship`
  depende del modo de envío (fase o solo main): la fila de fase es opcional; un envío de hotfix
  o Direct se permite con una fase En curso sin fusionarla; el paso 0c fusiona solo si la rama
  remota de la fase existe y tiene commits que main no tiene; se quitó la etiqueta
  `ship/phase-<N>-additions`; `devaing-phase-revise` reabre una fase Completa solo antes de
  enviarla, y después las adiciones van por Direct o en una fase nueva. (e) Los documentos ya
  no dicen que `CONTEXT.md` se comprime solo. (f) Las descripciones de `devaing-work` y
  `devaing-init` se corrigieron (YAML truncado, corchetes angulares) y todas las skills de
  devaing pasan `quick_validate`. (g) `ISSUE_BASE` se guarda en
  `.git/devaing-issue-base-<N>` para sobrevivir a shells separados. (h) Las palabras anunciadas
  por las skills pasaron de 952 a 974 de 1000 y `devaing/DOCTRINE.md` a 1739 de 2000; las
  cifras de `harnessing/README.md` y de "Cómo retomar" se rederivaron del gate.
  Limitación conocida: el trabajo Direct enviado mientras una fase está en curso llega a main
  pero no a la rama `phase-<n>` abierta, y nada fusiona main en ella, así que pueden aparecer
  conflictos cuando la fase se fusione después. Está en `CONTEXT.md`, en las limitaciones
  conocidas.
  Verificación final de todo el repo, con un comprobador independiente: sin defectos
  bloqueantes. Se cerraron dos detalles del instalador: `--path` a una carpeta que no existe
  se informa como "missing" en vez de fallar con un traceback, y ejecutarlo desde la raíz del
  clon de buistack tampoco escribe el puntero de la doctrina, igual que desde `harnessing/`.

### Sesión 2, etapa 1

Primera etapa de la implementación de D17 a D29, en tres frentes en paralelo. Las versiones de los
módulos subieron (se leen en `brainia/BRAINIA-VERSION`, en cada `plugin.json` y en `git log`).

- **D22, hecho.** brainia ya no mantiene adaptaciones a Gemini, Kiro ni Cursor: se retiraron
  `GEMINI.md`, `.gemini/`, `.kiro/`, `.cursorrules`, `.cursor-plugin/`, `FUNDING.yml`, el archivo de
  procedencia de superficies y su comprobación. El gate perdió ese paso y el validador quedó en
  manifiestos, documentos y paquetes de frentes.
- **D24, parte de enlaces, hecha.** Enlaces markdown en todo brainia y `worker-file-ops` los
  exige. Quedan para la etapa 2 el índice de entidades y las fichas de personas apagadas por defecto.
- **D27, hecho.** Obsidian opcional en todos los textos, incluida la sección de iCloud de
  `SETUP.md`; residuo de COG fuera salvo `LICENSE`, copyright, atribución e historia del CHANGELOG;
  el autor y el dueño del plugin son el proyecto; una sola disposición de instancia
  (`AI-Coached-Life/brainia-<nombre>`); gstack y gbrain solo como inspiración en el README.
- **D23, en parte.** brainia no nombra skills externas (`docs/commands.md` describe una entrevista
  en línea que se construye en la etapa 2). devaing conserva la invocación opcional con respaldos
  en línea propios y no cita proyectos externos como fuente.
- **D28, en parte.** En `devaing/scripts/`: siete scripts derivados retirados, `quick_validate`
  reescrito sobre un lector de frontmatter propio, con pruebas y un paso del gate (con y sin
  PyYAML); `check_integrity` revisa también `body.md` y no llama al `claude` real en CI. Quedan
  para la etapa 3 retirar `daily-brief`, `comprehensive-analysis` y `auto-research` y reescribir
  las skills del núcleo que vienen de COG.
- **D29, hecho.** `devaing-ship` fusiona `main` en la `phase-<n>` abierta tras un envío solo a main,
  aborta y entrega los conflictos a la persona; el modo solo-main pasa antes a `main`. La limitación
  reducida (trabajo Direct que llegó a main y no se envió antes de enviar la fase) sigue en
  `CONTEXT.md`.
- **D18 y D20, hechos.** harnessing tiene plantillas de proyecto sin código
  (`structure/templates/project-nocode/`) y la plantilla de skill de tarea
  (`structure/templates/task-skill.md`); `harnessing-init` y `harnessing-audit` las usan. D17
  aplica al modo ligero de brainia; las plantillas sin código conservan `AGENTS.md` y
  `CONTEXT.md` según el contrato de capas.
- **Eval 2, construida y sin correr.** `harnessing/evals/doctrine/run.py --mode lead`: un líder con
  la herramienta Agent y la tripulación instalada (definiciones reconstruidas con una lista blanca
  de claves y herramientas), el guardia de despacho en modo registro (`HARNESSING_GUARD_ASK=log`,
  para que ambas variantes puedan volver a despachar), parada por presupuesto total
  (`--max-total-usd`, que reserva el tope por ejecución y cuenta las filas ya registradas), tareas
  L1 y L2 con comprobadores propios y pruebas. No mide la reutilización de un agente vivo, solo la
  delegación y el redespacho. El `--dry-run` estima unos 3,80 USD esperados y 7,56 en el caso alto
  para 4 ejecuciones. El dueño autorizó hasta 20 USD en total para la eval 2 y para las
  mediciones que piden D14 y D15.
- **Siguiente:** etapa 3 (resto de D28), y después correr la eval 2 y decidir con sus datos
  D14 y D15.

### Sesión 2, etapa 2

El modo ligero de brainia (D17, D19, D21, D23, D24, D25 y D26), con dos revisiones independientes
después de la primera implementación. Qué se hizo:

- **Instalador.** `install.py --instance <dir> --light` escribe solo lo que falta dentro de la
  carpeta: el esqueleto del vault, `06-templates/` y el `AGENTS.md` del contenedor (más un
  `CLAUDE.md` con Claude Code o `--claude-md`). Idempotente, `--check` no escribe (el arnés del
  contrato lo comprueba byte a byte). Rechaza el clon, una instancia de brainia o una carpeta
  dentro, encima o alrededor de una, una carpeta llamada `vault` y los enlaces simbólicos. El
  `AGENTS.md` es de la persona: un bloque distinto solo se informa (`stale`) salvo `--update-block`;
  el bloque de otro módulo (harnessing) recibe el de brainia añadido; CRLF y archivos que no son
  UTF-8 se tratan sin traza. Al terminar imprime la línea para las instrucciones del asistente y la
  entrevista.
- **Sin shell.** `brainia/LIGHT.md`: el árbol, los pasos, qué hacer si el conector no escribe, la
  línea para el asistente, las URL de los siete archivos de plantilla y el bloque que usan a la vez
  el instalador y quien pega a mano. La ruta sin shell de la raíz apunta a él.
- **Privacidad.** Un cliente o paciente se nombra solo por alias en notas, archivos, rutas e
  índice; la clave queda fuera del vault. Las fuentes de dentro se abren solo si la tarea lo
  pide y se citan por carpeta o descripción genérica; las de fuera solo se referencian. Toda
  entidad nueva se propone y se confirma en el modo ligero.
- **Tipos y entidades.** `process-`, `context-`, `analysis-`, hub de proyecto, `todo.md`,
  `entity-template.md` y `vault/entities.md`; `brief-people-updater` resuelve por el índice y solo
  propone en un vault sin `BRAINIA-VERSION`.
- **Entrevista.** En la skill `onboarding` (sección "Project interview"), sin skill nueva.
- **Actualización de instancias existentes.** `brainia-update.sh` lee las listas de archivos de su
  copia en upstream y crea los arranques nuevos (`STARTER_FILES`) solo si faltan; una instancia con
  el script 5.5.0 necesita dos ejecuciones (la skill `update-brainia` lo dice). Probado con un
  upstream de dos commits (`brainia/hooks/test_update.py`).
- **Cifras del gate.** Palabras anunciadas 980 de 1000; `AGENTS.md` y `CLAUDE.md` de brainia 765 de
  770 (4.557 y 606 bytes). Las cifras de `harnessing/README.md` se rehicieron con ellas.
- **Límites que quedan.** Sin hook, las fronteras de escritura y de datos sensibles son
  instrucción. Pasar de ligero a completo es manual (documentado en el README de brainia). Un
  asistente real sobre el vault ligero sin shell no se ha probado: solo el instalador y los textos.
  `harnessing/README.md` e `install-contract.md` se actualizaron sin subir otra vez la versión
  de harnessing, que ya llevaba su subida en la rama.

### Sesión 2, etapa 3: lo derivado de COG (D28, D30 a D33; brainia 6.0.0)

- **Decisiones.** D30 retira las siete skills del frente `work` (cadena de producto de COG, que
  duplica a devaing y depende de Linear, Slack, GitHub, PostHog y Confluence). D31 retira los seis
  agentes `worker-*` y `docs/workers.md`; `brief-people-updater` pasa a `people-updater`, con
  `model: sonnet`. D32 fija la sala limpia. D33 conserva el aviso de COG en `LICENSE`. La lista de
  competidores y el modo `agent_mode` caen con las skills retiradas, sin detección que los sustituya.
- **Medición.** `git blame` contra el commit de importación (`bb9b955`): las skills del núcleo
  heredadas tenían del 91 al 97 % de líneas de COG, `onboarding` el 73 %, `brainia-update.sh` el
  57 %, README y SETUP el 56 y el 59 %. `front-sync` es propia (0 %).
- **Sala limpia.** MarcoPolo leyó lo viejo y escribió 16 especificaciones de comportamiento; cinco
  Faber en paralelo reescribieron sin abrir nunca lo viejo: `braindump`, `url-dump`, `scout`,
  `meeting-transcript`, `weekly-checkin`, `knowledge-consolidation`, `onboarding`, `update-brainia`,
  `people-updater`, la plantilla y el README de personas, la carta de mentor y sus cuatro hilos, la
  nota de bienvenida, `brainia-update.sh`, `validate-agent-surface.sh`, `guard-bulk-extraction.py`
  y su adaptador, el README, `SETUP.md` y `docs/AGENT-SUPPORT.md`. Solapamiento literal medido con
  secuencias de 8 palabras contra la versión anterior: del 0 al 5 % por archivo, todo rutas, nombres
  de campo, la API de los hooks, modismos de Python o texto propio de brainia posterior al fork. La
  medición es un script de la sesión, no un paso del gate.
- **Actualización.** `brainia-update.sh` tiene `RETIRED_FILES`: borra un archivo retirado solo si es
  idéntico a una versión que upstream llegó a distribuir; uno editado se informa y se conserva, y el
  validador lo da como aviso, no como fallo. Desde 5.6.0 o antes hacen falta dos ejecuciones con
  `--force`. Un frente `work` activado deja `front.py status` en DRIFT; el propio comando indica
  `front.py deactivate work`.
- **Revisión.** Testarossa y un revisor nuevo, en paralelo, sobre todo el repo: nada bloqueaba en el
  código; lo que bloqueaba era este documento, que no recogía la etapa. Los demás hallazgos
  (marca del guardia que el instalador reconoce, detección del vault ligero por `BRAINIA-VERSION`,
  privacidad en `braindump` y `meeting-transcript`, comportamiento ligero de `weekly-checkin` y
  `knowledge-consolidation`, cifras viejas, la ruta de 5.6.0) se corrigieron en una sola pasada, con
  pruebas nuevas (`test_front.py`, `test_surface_rules.py`, la ruta de 5.6.0 y el guardia
  instalado). La prueba de la ruta de 5.6.0 se salta si el clon no tiene el commit `efc5061`.
- **Cifras del gate.** Palabras anunciadas 807 de 1000; `AGENTS.md` y `CLAUDE.md` de brainia 730 de
  770; 87 pruebas de brainia.
- **Límites que quedan.** El texto anterior de algunos documentos que no se reescribieron (partes
  de `docs/` y del manifiesto) aún no sigue del todo las reglas de estilo. `office-hours` de
  harnessing seguía derivada de gstack (resuelto en la etapa 4). Un asistente real sobre el vault ligero no se ha probado.
- **Siguiente:** correr la eval 2 dentro del presupuesto autorizado y, con su línea base,
  implementar D14 y decidir D15.

### Sesión 2, etapa 4: `office-hours` y lo que quedaba de COG (D34, D35; brainia 6.1.0)

- **`office-hours` en sala limpia (D34).** MarcoPolo escribió una especificación de comportamiento
  y un Faber reescribió la skill sin abrir la anterior; la atribución a gstack pasó a
  `harnessing/SOURCES.md` como inspiración. En las etapas de idea y de primeros usuarios evalúa y
  no construye. Con clientes que pagan diagnostica: qué se vende y a qué precio, quién paga y cómo
  llega, quién vuelve, la capacidad y adónde va el tiempo, los costes y qué quiere la persona del
  negocio; el veredicto da cada hallazgo como mantener, cambiar o dejar, más un experimento
  siguiente, y ninguna etapa escribe código, planes ni andamiaje. Pregunta por terceros (pacientes,
  clientes) solo en conjunto y nunca guarda datos que los identifiquen. Con brainia, un negocio en
  marcha es un proyecto: propone la fila de `vault/map.md` y escribe en `vault/projects/<slug>/`
  si la persona confirma; sin brainia, en `reviews/` de la instancia de harnessing, con el nombre
  `office-hours-<fecha>-<slug>.md`. Las `triggers` pasaron a `metadata` y un paso del gate valida
  ahora también las skills de harnessing con `quick_validate`.
- **Lo que quedaba de COG (D35).** La revisión de esta etapa midió con `git blame` del 78 al 96 % de
  líneas del commit de importación en los seis paquetes de rol, `CONTRIBUTING.md`,
  `fronts/_profile-template.md`, `global-hooks/README.md` y los comentarios de `.gitignore`. Los
  paquetes de rol se retiraron (van a `RETIRED_FILES`); el mecanismo `profiles` de los frentes se
  conserva y tiene prueba. Los otros cuatro se reescribieron en sala limpia. Los JSON de
  `.obsidian` y los campos funcionales de los manifiestos quedan, porque no son texto.
- **`SOURCES.md`.** gstack (`office-hours`), COG y gbrain como inspiración. A gbrain solo se le
  atribuye lo que dice el CHANGELOG de brainia ("knowledge patterns", vía COG 3.5.0), y lo que se
  dice de gstack va matizado, porque el repo no contiene su texto.
- **Solapamiento literal.** `office-hours`: solo frontmatter, disparadores, rutas y etiquetas del
  veredicto; una frase parecida se reescribió. Los cuatro archivos de D35: ninguna secuencia de 8
  palabras compartida.
- **Revisión.** Testarossa y un revisor nuevo en paralelo. Lo que bloqueaba: la skill se prohibía
  las herramientas con las que escribe su veredicto, y nada protegía los datos de los pacientes de
  un profesional sanitario. También: el modo de diagnóstico era casi un cambio de nombre, no había
  sitio para un negocio en marcha, `SOURCES.md` atribuía a gbrain y a gstack más de lo que el repo
  sostiene, y faltaban comportamientos sin decisión (el horizonte a tres años, no construir todo
  primero, el disparador de una idea). Todo se corrigió en una pasada.
- **Cifras.** Palabras anunciadas 814 de 1000; `condensed.md` 800 de 800, sin margen;
  `AGENTS.md` y `CLAUDE.md` de brainia 730 de 770; harnessing 1.2.3, brainia 6.1.0.
- **Límites que quedan.** Que los constructores no abrieron el texto viejo descansa en su informe;
  el repo solo muestra el solapamiento. `office-hours` no se ha probado con un asistente real ni
  con un caso como el del documento. La doctrina condensada no admite una palabra más.
- **Siguiente:** correr la eval 2 dentro del presupuesto autorizado y, con su línea base,
  implementar D14 y decidir D15.

### Sesión 2, después de la etapa 4: Windows y el traspaso (D36)

- **La eval en Windows (PR #31, que incluye el PR #30 de la sesión de escritorio).** El arnés de la
  eval corre en Windows nativo: lanza `claude.exe` por ruta absoluta y nunca `node.exe` solo, se
  niega si no puede agrupar los procesos (salvo `--allow-no-job-object`), y el `--dry-run` muestra
  el comando que lanzaría. "Cómo retomar" tiene los pasos de PowerShell listos para pegar. La
  revisión no encontró nada que bloqueara; lo que debía corregirse entró en el mismo PR. Que
  funcione de verdad en Windows no se sabe hasta la primera ejecución real.
- **El traspaso tiene sitio fijo (D36).** Las dos plantillas de `CONTEXT.md` de harnessing ganan
  `## How to resume`, y el contrato de capas lo nombra en la fila de proyecto. Nada de devaing ni
  de las auditorías de harnessing la rechaza ni la duplica.
- **Siguiente:** sin cambios. La eval 2 la corre el dueño en su Claude Code local y, con su
  resultado, se implementa D14 y se decide D15.

### Sesión 3: la eval 2 corrida y D14 implementada

- **El arnés de la eval en Windows (PR #30, integrado en el #31; harnessing 1.2.4 y 1.2.5).** Es el
  trabajo de la sesión de escritorio que ya consta arriba (sesión 2, después de la etapa 4): el
  arnés corre en Windows nativo y "Cómo retomar" traía los pasos de PowerShell. La primera
  ejecución real, esta, confirmó que funciona.
- **Eval 2 corrida (13 de diciembre de 2026).** Cuatro ejecuciones (L1 y L2, con y sin doctrina),
  líder sonnet, 0,78 USD de 12 de tope. Una aprobación (L1 sin doctrina) y tres fallos, y en
  las cuatro 0 despachos y 0 rondas: el líder hizo las tareas él mismo. No mide delegación,
  reutilización ni esfuerzo; los diffs no se conservaron. Datos y lectura completos en D16.
- **D14 implementada por decisión del dueño, sin línea base** (devaing 1.3.0, P23 cerrada). El
  implementador de `devaing-work` se reutiliza dentro de la épica y para sus rondas de
  corrección, y se cierra al cambiar de épica; los revisores siguen frescos. Ver D14 para el
  detalle y los documentos alineados (`devaing/README.md`, `STRATEGY.md`, `STRATEGY.html`).
- **D14 acotada por el coste de la caché inactiva** (devaing 1.3.1, harnessing 1.2.7). Ver D14: `harnessing/doctrine/universal.md` gana el párrafo "Idle has a price", atado al motivo existente de trabajo terminado (los motivos para cerrar un agente siguen siendo cuatro; `condensed.md` los conserva y añade la regla de cinco minutos y "un solo mensaje" recortando frases que no pierden ninguna regla), `harnessing/agents/faber.md` pide no esperar más de unos cinco minutos sin una llamada a una herramienta y comprobar el trabajo en segundo plano cada tres o cuatro minutos, no más a menudo, y `devaing-work` manda todo lo conocido en un solo mensaje, mantiene las rondas de corrección en el mismo implementador y pide a este un informe final con sus decisiones y la regla de los cinco minutos.
- **Siguiente:** D15 sigue sin fijar. Rediseñar una eval que pueda medir la delegación (tareas
  que la fuercen, un líder Opus, más de una repetición, `--keep`) y, con ella, medir el efecto de
  D14 y decidir D15.

### Sesión 4: la eval 3, que puede medir el esfuerzo por rol (D15)

- **El arnés (rama `harnessing/eval3-role-effort`, harnessing 1.2.7).** Añade un eje de esfuerzo
  por rol (`--crew-efforts`), una orden opcional al líder de delegar en `faber` y `testarossa`
  (`--delegate`), el detalle de cada despacho (tipo, modelo y esfuerzo que pasó el líder, tokens
  de salida del agente, gracias a `--forward-subagent-text`) y una tarea sonda barata (`LP`, la T2
  en modo líder). La grilla va en bloques completos de ajustes, de modo que el tope total nunca
  corta una comparación a medias. D14 sigue sin poder medirse: una ejecución de un solo prompt no
  puede continuar un agente.
- **Por qué falló la primera sonda.** En sus cuatro ejecuciones (0,28 USD) el líder llamó una vez
  a `Agent`, la llamada no volvió como éxito y el líder se detuvo. El comando del hook guardián
  llevaba un prefijo `VAR=x` de bash, que PowerShell no acepta, y Claude Code avisa de que, sin
  Git Bash a la vista, ejecuta los hooks en PowerShell; en esas cuatro ejecuciones el guardián no
  escribió su registro, y en las que funcionaron sí. Entre la sonda que falló y las que funcionaron
  cambiaron dos cosas a la vez (el comando neutral respecto al shell y `--forward-subagent-text`),
  así que la causa es probable, no aislada. La eval 2 es otro caso: allí el líder no llamó nunca
  a `Agent` (0 despachos y 0 rechazados en `eval2-results.jsonl`).
- **Sonda real (14 de diciembre de 2026, líder Opus 5.5, crew en Sonnet 5.5, `--delegate`, LP,
  una ejecución por celda).** Con esfuerzo `low` en faber y testarossa: aprueba, 0,24 USD, 80 s,
  2 despachos; otra ejecución de diagnóstico con `low` también aprueba, 0,76 USD, 198 s y
  5 despachos (el líder decidió hacer más rondas). Con esfuerzo `max`: agota el tope de 1,40 USD
  a los 484 s con un solo despacho de faber; el árbol que dejó pasa el comprobador, pero el corte
  llegó antes del informe de faber y de la verificación de testarossa, así que la ejecución cuenta
  como no aprobada. Lectura: el resultado es coherente con que el campo `effort` de la definición
  tenga efecto en Claude Code 2.1.312 (casi seis veces el coste y el tiempo), sin probarlo: es un
  solo par de ejecuciones, y el coste no se puede repartir entre líder y crew porque la fila no
  guardaba el uso por modelo. Los tokens de salida por despacho que registraba el arnés
  (`agent_output_tokens`) cuentan casi solo el informe final del agente y no sirven para esta
  comparación; se corrigen antes de medir más. Con una ejecución por celda no se mide el ruido ni
  la calidad en tareas grandes. Gasto de la eval 3 hasta aquí: 2,69 USD; con la eval 2, 3,47 de los
  20 autorizados.
- **Regla acordada antes de medir.** Gana el nivel más bajo que pase sus dos ejecuciones y cueste a
  la tripulación al menos un 25 % menos que `high`.
- **L1, texto (16 de diciembre de 2026, líder Opus 5.5, tripulación en Sonnet 5.5, `--delegate`,
  dos ejecuciones por celda).** Las seis aprueban. Medias por ejecución de la tripulación: `low`
  0,44 USD y 183 s; `medium` 0,58 USD y 273 s; `high` 0,97 USD y 312 s. `low` ahorra un 54 % y
  `medium` un 40 %. Leídos los diffs, las seis corrigen todas las frases equivocadas; `high` aclara
  además varias ambiguas, una `low` aclara menos y la otra queda a la par. Coste: 5,06 USD. Un
  primer intento de 0,53 USD lo paró el control de manipulación, porque un archivo vigilado de
  `~/.claude/plugins` cambió durante la ejecución (probablemente otra sesión abierta).
- **L3, código (mismo día y mismos ajustes, solo `low` y `high`).** Las cuatro aprueban, sin
  ediciones del líder. Medias: `low` 0,30 USD de tripulación, 0,52 en total y 206 s; `high` 1,07,
  1,39 y 713 s (un 71 % menos de tripulación). Coste: 3,82 USD.
- **Lo que el comprobador no vio en L3.** Revisados a mano los cuatro diffs con entradas añadidas:
  una solución en `low` se cuelga (más de 8 s) con una etiqueta HTML sin cerrar y 25 pares de
  comillas, por una expresión regular ambigua, y testarossa en `low` la dio por buena; las otras
  tres no se cuelgan. Las dos en `low` rompen un caso que la base resolvía, una comilla invertida
  dentro de un atributo entre comillas; las dos en `high` lo conservan. Una en `high` falla con
  `<a title="x>y" / >z`, que las de `low` resuelven.
- **Defecto abierto en el repo.** El arreglo de referencia (`998ea19`, `github_slug` en
  `devaing/scripts/gate/doc_lint.py`) falla en ese mismo caso de la comilla invertida. Sin corregir.
- **D15 cerrada.** Según la regla ganaba `low` en las dos tareas. El dueño decidió no fijarlo: los
  roles siguen heredando el esfuerzo de la sesión, `low` va solo por encargo y la revisión nunca
  va en `low`. `universal.md` gana el párrafo "Effort follows the change" y recorta tres frases
  sin perder ninguna regla. Límites: dos ejecuciones por celda, dos tareas pequeñas y agentes sin
  Bash, que no podían ejecutar lo que escribían.
- **Gasto.** Eval 3, 12,10 USD; con la eval 2, 12,88 de los 20 autorizados.


### Sesión 5: captura de sesiones (D37)

- **Construido en la rama `brainia/session-capture`** con Faber y verificado por Testarossa contra el requisito, en directorios sintéticos. La verificación encontró siete puntos (contenido perdido al retomar una sesión, contradicción entre `AGENTS.md` y la documentación, formas de secreto sin tapar, carpeta creada para un proyecto sin vault, excepción del guard demasiado amplia, tope de tiempo incompleto, estado sin autorreparación); los siete se corrigieron en una ronda.
- **La revisión independiente del PR #38 encontró ocho puntos más, todos corregidos antes del merge.** El principal: una regex de redacción podía quedarse 13 s y pasarse del tope de tiempo del hook. El gate en Linux pasó.
- **Lo siempre cargado queda en 769 de 770 palabras.** Cualquier regla nueva en `brainia/AGENTS.md` obliga a recortar.
- **Sin probar:** un arranque real de sesión disparando el hook (el comando registrado se corrió a mano), Python 3.8 en ejecución, las tareas programadas y el lado del agente que destila.
- **Primer uso con datos reales, corregido en 6.2.1:** 57 transcripts en la ventana, 35 archivados, 22 fuera de proyectos registrados (18 abiertas en una carpeta por encima de una registrada: se cuentan y se siguen saltando), ningún fallo y ningún repo cambió su `git status`. No salía ninguna nota de actividad (el mapa escribía la ruta del vault relativa al vault) ni conteo de commits en carpetas con varios repos. Con la corrección, contra una copia del vault: 7 notas, 63 de 64 líneas con conteo y el hook al día en 1 s aproximadamente.
- **Abierto al cerrar esta sesión:** renombrar "fronts" a "areas" (hecho después, D39), que el cerebro sea el vault sin carpeta intermedia (encargado por el dueño, siguiente a D39), instalar el framework de forma global y los pasos de captura en devaing (sin decidir).

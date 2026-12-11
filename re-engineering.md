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
- El árbol contiene solo memoria y contexto del negocio, no datos de terceros.
- Brainia no intervino, y no podía: asume shell, git y Obsidian.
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
| D4 | Brainia necesita un **modo ligero**: produce solo el árbol de `.md`, sin vault ni shell ni git | Sin él, el usuario del caso no puede usar brainia |
| D5 | El punto de entrada para agentes enruta por necesidad y no arranca por ningún instalador | Lo contrario deja a quien no tiene shell sin ruta |

## Arquitectura objetivo

| Capa | Papel |
|---|---|
| Raíz de buistack | Catálogo y router para agentes: qué quieres hacer, a qué producto ir |
| [harnessing](harnessing/README.md) | Doctrina y contrato de capas. Sin cambios de fondo |
| [devaing](devaing/README.md) | Construir software |
| [brainia](brainia/README.md) | Sistema operativo del humano: grill, árbol de contexto, vault completo como mejora |

Cómo funcionaría el caso de uso: el agente lee la raíz, ve que la necesidad es organizar
el trabajo o la vida de una persona, y va a brainia en modo ligero. Si el entorno tiene
shell y la persona quiere captura, rutinas o memoria entre frentes, el agente ofrece el
vault completo en una línea. Si ya existe una instancia de brainia, la usa y no crea una
paralela.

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
| P7 | Compatibilidad entre el grill y la promesa de brainia de no preguntar a qué te dedicas | Compatible si el grill diagnostica cómo trabaja la persona y no su título. Redactarlo sin caer en un cuestionario de roles |

## Restricciones que no se negocian

- **Sugerir, nunca requerir.** Ningún módulo falla porque otro esté ausente.
- **El repo es público.** Los casos entran anonimizados y genéricos. Nada de un usuario
  concreto en ningún blob, mensaje o tag.
- **El contexto tiene presupuesto.** Cada descripción de skill nueva gasta el tope
  compartido que aplica el gate. Se empieza por plantillas y documentos, que no cargan
  nada, y se limita a una skill nueva.
- **Versiones por módulo.** Un cambio en brainia no sube la versión de otro módulo.
- **Datos de terceros.** El árbol guarda contexto del negocio, nunca datos de personas
  atendidas. La plantilla de raíz lo dice. Si el trabajo toca datos sensibles de
  terceros, hay que acotar el acceso del asistente a la carpeta del árbol y nada más.

## Orden de trabajo propuesto

1. Raíz como catálogo con router para agentes (D1, D5).
2. Especificación de niveles aterrizada como documento de brainia (la tabla de arriba,
   con P1 decidida).
3. Modo ligero de brainia con el grill como onboarding (D3, D4, P7).
4. Decidir la fuente de las plantillas (P2).
5. Plantilla de skill de tarea recurrente (P4) y lugar de pendientes (P3).
6. Revisar el tamaño de brainia (P6).

## Lo que no se sabe

- **Quién usa brainia hoy.** No hay datos de uso en el repo. El historial muestra
  actividad de su autor, no adopción.
- **Cómo organiza gstack, la referencia que se citó.** No se verificó. La idea que sirve
  es la de escaparate y producto, no su estructura literal.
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
- Sin implementar nada. Este archivo es lo único creado.

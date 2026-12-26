# AI Privacy Guard para Odoo

[![CI](https://github.com/Jairogelpi/odoo-ai-privacy/actions/workflows/ci.yml/badge.svg?branch=20.0)](https://github.com/Jairogelpi/odoo-ai-privacy/actions/workflows/ci.yml)
[![Security](https://github.com/Jairogelpi/odoo-ai-privacy/actions/workflows/security.yml/badge.svg?branch=20.0)](https://github.com/Jairogelpi/odoo-ai-privacy/actions/workflows/security.yml)
[![Odoo 19.0 | 20.0](https://img.shields.io/badge/Odoo-19.0%20%7C%2020.0-714B67)](https://www.odoo.com)
[![Licencia: AGPL-3](https://img.shields.io/badge/licencia-AGPL--3-blue)](LICENSE)

**Usa cualquier IA con los datos de tu ERP sin entregarle los datos personales de tus clientes.**
El proveedor de IA solo recibe etiquetas. El usuario lee la respuesta con los nombres reales.

[English version](README.md) · [Arquitectura](docs/ARCHITECTURE.md) · [Modelo de amenazas](docs/THREAT_MODEL.md) · [Benchmark](benchmark) · [Cambios](CHANGELOG.md) (documentos en inglés)

![Pregunta respondida con los nombres reales; la IA solo recibió etiquetas](docs/images/ask.png)

## El problema

Preguntar a una IA por un cliente, un pedido o un correo envía ese registro a un tercero:
nombres, NIF, salarios, importes. Ocultar algunos campos no basta, porque las personas
escriben los mismos datos en notas y correos.

Este módulo protege ambos. Se elige una sola vez qué proteger, campo a campo, y el motor
busca también esos valores dentro del texto:

| Texto en Odoo | Lo que recibe la IA |
|---|---|
| Un correo: `hola Jairo, tenemos un presupuesto de 2.000` | `hola [CLIENTE_01_B], tenemos un presupuesto de 2.000` |
| El mismo texto en las notas de un pedido de 2.000 cuyo total está protegido | `hola [CLIENTE_01_B], tenemos un presupuesto de 3748.04` |

El importe se multiplica por un factor secreto, distinto en cada sesión, para que la IA pueda
seguir comparando cifras. Cuando responde sobre `[CLIENTE_01_B]`, el usuario lee «Jairo».

## Cómo funciona

```mermaid
flowchart LR
    U([Usuario]) -->|pregunta| E
    subgraph Odoo["Tus servidores"]
        R[(Registro)] --> E["Motor de privacidad<br/>políticas · reglas · permisos"]
        E <-->|textos| N["Modelo NER<br/>sin acceso a Internet"]
        E <--> S[("Sesión cifrada<br/>etiqueta ↔ valor")]
        E --> A[(Auditoría<br/>sin valores)]
    end
    E -->|"Llama a [PERSON_01] al [PHONE_01]"| L[[Proveedor de IA]]
    L -->|"[PERSON_01] quiere un descuento"| E
    E -->|"Aitziber quiere un descuento"| U
```

1. Las **políticas** deciden qué se hace con cada campo: permitir, bloquear, ocultar,
   seudonimizar, escalar o generalizar. Las recomendadas para contactos, correos, RRHH,
   facturación, CRM y otros se cargan con un clic.
2. En el **texto libre** se buscan los valores protegidos en el registro, sus relaciones, sus
   destinatarios y el documento del que trata. Las reglas, y un modelo propio opcional,
   encuentran además a personas que no están registradas en Odoo.
3. La **respuesta** se decodifica, pero solo con lo que puede leer el usuario que pregunta.

## Decisiones técnicas

Lo que considero más interesante de revisar:

| Decisión | Por qué | Dónde |
|---|---|---|
| Primero lo determinista, después el modelo | Los valores conocidos se buscan con reglas, siempre igual. El modelo solo añade, así que una mala predicción no puede destapar un campo protegido | [`text_scrubber.py`](ai_privacy_guard/tools/text_scrubber.py) |
| Ante un fallo, bloquea | Un campo desconocido, un modelo sin política o un detector que no responde detienen la petición | [`ai_privacy_engine.py`](ai_privacy_guard/models/ai_privacy_engine.py) |
| Las reglas siguen al dato | Los campos `related`, heredados y calculados heredan la protección de su origen, y no sirven para esquivarla | [`policy_resolver.py`](ai_privacy_guard/tools/policy_resolver.py) |
| Un texto no puede falsificar etiquetas | Lo que parece una etiqueta en un correo se neutraliza antes de enviarlo | [`token_vault.py`](ai_privacy_guard/tools/token_vault.py) |
| Base de datos robada, sesiones ilegibles | Se cifran con una clave derivada de la clave de sesión, de la que solo se guarda un hash | [`ai_privacy_session.py`](ai_privacy_guard/models/ai_privacy_session.py) |
| La IA no puede buscar por campos bloqueados | Los registros encontrados revelarían el valor, aunque nunca se envíe | [`ai_privacy_guard_ai`](ai_privacy_guard_ai/models/ai_privacy_engine.py) |

## Módulos

| Módulo | Qué hace | Requiere |
|---|---|---|
| [`ai_privacy_guard`](ai_privacy_guard) | Políticas, motor, sesiones cifradas, auditoría y vista previa | Odoo Community |
| [`ai_privacy_guard_ner`](ai_privacy_guard_ner) | Encuentra a personas no registradas con un modelo propio (GLiNER, o cualquier servicio compatible con Presidio) | Unos 4 GB de memoria |
| [`ai_privacy_guard_assistant`](ai_privacy_guard_assistant) | «Preguntar a la IA» sobre cualquier registro | Un proveedor con la API de chat de OpenAI, u Ollama |
| [`ai_privacy_guard_ai`](ai_privacy_guard_ai) | Protege la IA nativa de Odoo: agentes, chatter, campos de IA, herramientas de lectura y escritura, embeddings y el servidor MCP. Añade modelos propios | Odoo Enterprise |

## Resultados

| Datos de personas que *no* están registradas en Odoo | |
|---|---|
| Ocultos, en 85 textos que el código no había visto (375 valores) | **98,4 %** |
| Palabras normales alteradas por error | 2,8 % |

Medido en la versión 1.5.0 **con el módulo NER**. Las reglas por sí solas encuentran
identificadores (NIF, teléfonos, tarjetas...), pero no la mayoría de los nombres sin
registrar. Los textos son sintéticos. El método, los scripts y los límites conocidos están en
[`benchmark`](benchmark).

## Pruébalo

Con Docker y datos de demostración:

```bash
git clone -b 20.0 https://github.com/Jairogelpi/odoo-ai-privacy.git
cd odoo-ai-privacy
docker compose -f docker-compose.dev.yml up
```

Abre <http://localhost:8069> (`admin` / `admin`) y ve a **AI Privacy → Live Preview** para ver
cualquier registro junto a lo que se enviaría:

![Vista previa: los datos reales junto a lo que se envía](docs/images/preview.png)

Desde tu propio módulo:

```python
engine = env["ai.privacy.engine"]
result = engine.sanitize_records(partners, ["name", "email", "comment"])
reply = your_llm(result["records"])
answer = engine.restore_response(reply, result["session_key"])
```

## Calidad

* **Tests**: más de 150, en Python y JavaScript (en Chrome sin interfaz), con *fuzzing*,
  entradas hostiles y límites de tiempo. Se ejecutan con
  `docker compose -f docker-compose.test.yml run --rm odoo`.
* **CI**: lint, tests del núcleo solo y con los módulos de Community, actualización desde la
  versión anterior, benchmark de detección, búsqueda de secretos, CodeQL y Trivy.
* **El puente con Enterprise** tiene sus propios tests. No forman parte del CI porque
  necesitan una copia con licencia de Odoo Enterprise.

## Límites

* Ningún detector lo encuentra todo: **bloquea** los campos donde una fuga no sea aceptable.
* Un importe solo se sustituye en los textos de un registro, si una regla lo protege en él o
  en otro relacionado. En lo que escribe el usuario al preguntar, los importes se envían tal
  cual.
* Los datos seudonimizados siguen siendo personales (RGPD, considerando 26). Es una medida
  técnica (artículos 25 y 32), no una anonimización, y no garantiza por sí sola el
  cumplimiento.
* El proyecto está en fase alfa y no ha tenido una auditoría externa.

## Versiones

| Odoo | Rama | Notas |
|---|---|---|
| 20.0 | [`20.0`](https://github.com/Jairogelpi/odoo-ai-privacy/tree/20.0) | Añade las herramientas de escritura y el servidor MCP de Odoo 20 |
| 19.0 | [`19.0`](https://github.com/Jairogelpi/odoo-ai-privacy/tree/19.0) | El mismo motor, políticas y asistente |

Las contribuciones son bienvenidas: consulta [CONTRIBUTING](CONTRIBUTING.md). Las
vulnerabilidades se comunican en privado, como explica [SECURITY](SECURITY.md).

## Autor

Diseñado y desarrollado por [Jairo Gelpi](https://github.com/Jairogelpi).
Con licencia [AGPL-3.0 o posterior](LICENSE).

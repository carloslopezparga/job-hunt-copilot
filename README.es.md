<a href="https://motionforge-gamma.vercel.app/taller/job-hunt-copilot">
<picture>
  <source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="docs/readme/banner-dark.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/banner-light.webp">
  <source type="image/avif" media="(prefers-color-scheme: dark)" srcset="docs/readme/banner-dark.avif">
  <source type="image/avif" srcset="docs/readme/banner-light.avif">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/banner-dark.webp">
  <img src="docs/readme/banner-light.webp" width="100%" alt="Las ofertas salen de un archivador de tres cajones, pasan por un raíl a través de un aro que las lee, y solo la que encaja llega a la bandeja de los borradores; las demás caen en un cubo naranja.">
</picture>
</a>

# Job Hunt Copilot

**Lee portales de empleo públicos, puntúa cada oferta según tu perfil y redacta la candidatura. Tú decides, y la envías tú.**

[![tests](https://github.com/carloslopezparga/job-hunt-copilot/actions/workflows/tests.yml/badge.svg)](https://github.com/carloslopezparga/job-hunt-copilot/actions/workflows/tests.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
[![Licencia: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[In English](README.md) &nbsp;·&nbsp; [Abre la máquina en 3D](https://motionforge-gamma.vercel.app/taller/job-hunt-copilot): gírala, párala y mira de cerca [los tres portales](https://motionforge-gamma.vercel.app/taller/job-hunt-copilot#1), [la nota](https://motionforge-gamma.vercel.app/taller/job-hunt-copilot#2), [el motivo](https://motionforge-gamma.vercel.app/taller/job-hunt-copilot#3), [las que no encajan](https://motionforge-gamma.vercel.app/taller/job-hunt-copilot#4) y [los borradores](https://motionforge-gamma.vercel.app/taller/job-hunt-copilot#5).

## Qué hace

1. **Busca.** Lee las API públicas de Greenhouse, Lever y Ashby de las empresas de `companies.yaml`.
2. **Puntúa.** Le pone a cada oferta una nota de 0 a 100 según tu `profile.yaml`, con una línea que dice por qué. Lo que tuvo que aprender para eso, lo último de 12.539 ofertas reales: [lo que dice una oferta y lo que quiere decir](docs/CASE_STUDY.es.md).
3. **Redacta.** Para las que mejor encajan, escribe un CV a medida (PDF), una carta de presentación y un mensaje de LinkedIn, solo con datos que has escrito tú.
4. **Hace el seguimiento.** Lo apunta todo en SQLite y te avisa a los 7 días.

Se maneja desde la línea de comandos (`jobhunt`) o desde un bot de Telegram.

<a href="https://motionforge-gamma.vercel.app/demo/job-hunt/report.html">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="docs/readme/report-tall-dark.webp">
  <source media="(max-width: 600px) and (prefers-reduced-motion: reduce)" srcset="docs/readme/report-tall-light.webp">
  <source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="docs/readme/report-wide-dark.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/report-wide-light.webp">
  <source type="image/avif" media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/readme/report-tall-dark.avif">
  <source type="image/avif" media="(max-width: 600px)" srcset="docs/readme/report-tall-light.avif">
  <source type="image/avif" media="(prefers-color-scheme: dark)" srcset="docs/readme/report-wide-dark.avif">
  <source type="image/avif" srcset="docs/readme/report-wide-light.avif">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/report-wide-dark.webp">
  <img src="docs/readme/report-wide-light.webp" width="100%" alt="La página de jobhunt report, en inglés: once ofertas ordenadas por nota; se abre una, sus siete criterios suman 93 y el sitio la deja en 82; se copia su carta y se marcan tres cosas que mirar antes de enviarla.">
</picture>
</a>

Eso es `jobhunt report`, una sola página para repasar las mejores: **[ábrela](https://motionforge-gamma.vercel.app/demo/job-hunt/report.html)** (está en inglés). Todo lo que tiene lo ha escrito la [demo sin red](#ponerlo-en-marcha), con empresas y candidato inventados. Los archivos también están aquí: [las cinco mejores ofertas](docs/demo), cada una con su [CV](docs/demo/0006-paylane-data-science-intern-remote/cv_en.pdf), su [carta](docs/demo/0006-paylane-data-science-intern-remote/cover_letter_en.txt), su [mensaje de LinkedIn](docs/demo/0006-paylane-data-science-intern-remote/linkedin_note_en.txt) y su [lista de comprobación](docs/demo/0006-paylane-data-science-intern-remote/job.md).

Para ver las reglas en marcha, **[puntúa una oferta tú](https://motionforge-gamma.vercel.app/taller/job-hunt-copilot#puntua)**: cambia el sitio, las fechas o los idiomas que pide, y mira cuál le baja la nota.

> [!IMPORTANT]
> **Nunca se presenta por ti.** No rellena formularios, no manda correos ni mensajes a las
> empresas y no automatiza LinkedIn de ninguna manera (ni lee sus páginas, ni pulsa, ni usa bots). Solo lee
> **API de empleo públicas y documentadas**, escribe archivos en tu disco y, si quieres, manda mensajes a
> **tu propio** chat de Telegram. **Tú** revisas cada documento, decides si te presentas y lo envías.
>
> **Nunca inventa ni adorna nada sobre ti.** Cada frase del CV, de las cartas y de los mensajes
> sale de datos que has escrito en `profile.yaml`. Si tu perfil no da para una carta de 150
> palabras, te avisa en vez de rellenar. Un modelo de lenguaje, opcional, puede pulir el
> texto, pero un filtro descarta cualquier versión que añada cifras, nombres o enlaces.

## Ponerlo en marcha

Necesita **Python 3.12 o más**. Clona el repositorio y, dentro:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

En Windows, las dos primeras líneas son `py -3.12 -m venv .venv` y `.venv\Scripts\Activate.ps1`. Para pulir los textos con un modelo de lenguaje, instala `".[dev,llm]"`.

Para ver lo que hace antes de escribir nada sobre ti:

```bash
jobhunt demo
```

Es una ejecución entera, sin red, con ofertas y candidato **inventados**, y acaba con una página en el navegador. Tiene su propia carpeta, `output/demo`, aparte de tu registro.

Con tu perfil:

```bash
# crea profile.yaml: rellénalo
jobhunt init

# busca, puntúa y redacta
jobhunt run --prepare

# repásalas en una página
jobhunt report --open
```

Git ignora `profile.yaml`, así que no acaba en ningún commit.

Todos los comandos: `demo`, `init`, `discover`, `check-boards`, `add`, `score`, `locations`, `prepare`, `run`,
`report`, `bot`, `status`, `followups`, `export` (`jobhunt --help`). Cada paso, con ejemplos:
[docs/usage.md](docs/usage.md).

Para usarlo todos los días, deja encendido el [bot de Telegram](docs/telegram-bot.md) (busca solo una vez al
día) o programa `jobhunt run` con el
[Programador de tareas de Windows](docs/windows-task-scheduler.md).

### Estilo y pruebas

```bash
pytest
ruff check .
ruff format --check .
```

Las pruebas cubren los conectores (con respuestas guardadas y un servidor HTTP local), la ubicación, la nota (también con ofertas reales), el registro, los documentos, los comandos y el bot de Telegram (con un cliente simulado).

En GitHub Actions se comprueba el estilo, se pasan todas las pruebas en Linux y en Windows, se ejecuta la demo sin red y,
en Windows, el script de la ejecución diaria.

## Arquitectura

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/readme/flow-tall-es-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/readme/flow-tall-es-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/flow-wide-es-dark.svg">
  <img src="docs/readme/flow-wide-es-light.svg" width="100%" alt="Flujo: los portales (Greenhouse, Lever, Ashby) alimentan un registro en SQLite; cada oferta recibe una nota de 0 a 100; las mejores se convierten en borradores de CV, carta y mensaje; tú revisas, decides y envías; el estado y los seguimientos vuelven al registro.">
</picture>

Las ofertas nuevas que encajan también pueden llegar a tu chat de Telegram, y `jobhunt add` apunta las que encuentras tú.

- **Fuentes**: `sources/` (`greenhouse`, `lever`, `ashby`, `check`). API públicas de portales de empleo, en JSON, con la biblioteca estándar.
- **Núcleo**: `profile.py`, `models.py`, `pipeline.py`. Perfil en YAML, ofertas en un formato común, y los pasos buscar → puntuar → preparar.
- **Nota**: `scoring.py`, `dates.py`, `location.py`, `gazetteer.py`, `languages.py`. Reglas con peso y topes, según `profile.yaml`.
- **Registro**: `tracker.py`. SQLite: `new → prepared → applied → follow_up → interview / rejected` (o `discarded`), historial y exportación a CSV. Se entera de las ofertas que se cambian o se retiran.
- **Documentos**: `generator/`. Plantillas de Jinja2 (inglés y español), PDF con reportlab y, si se quiere, `anthropic` para pulir, detrás de un filtro de datos.
- **Formas de usarlo**: `cli.py`, `bot.py`, `notify.py`, `shortlist.py`, `report.py`. Comandos con Typer, bot de Telegram (tu chat), lista en Markdown y una página HTML.

Archivo por archivo: [docs/project-layout.md](docs/project-layout.md).

## Configuración

Tus ajustes viven en `profile.yaml` y en `companies.mine.yaml`, las
[empresas que añades o quitas](docs/usage.md#2-discover-offers-and-keep-the-company-list-healthy). Git ignora los dos, así que al actualizar no se tocan.
Variables de entorno, solo por su nombre; no subas nunca sus valores:

- `JOBHUNT_PROFILE`: archivo del perfil (como `--profile`).
- `JOBHUNT_COMPANIES`: lista de empresas (como `--companies`).
- `JOBHUNT_DB`: archivo SQLite del registro (como `--db`).
- `JOBHUNT_OUTPUT`: carpeta de los documentos preparados (como `--out`).
- `JOBHUNT_TODAY`: fija la fecha de hoy, para demos y pruebas.
- `JOBHUNT_BOT_DAILY_AT`: hora de la búsqueda diaria del bot (como `jobhunt bot --daily-at`).
- `JOBHUNT_LLM_MODEL`: modelo con el que se pulen los textos.
- `ANTHROPIC_API_KEY`: secreta. Solo para `--llm anthropic`; la lee el SDK `anthropic`.
- `TELEGRAM_BOT_TOKEN`: secreto. Tu propio bot, para `jobhunt bot` y `--notify telegram`.
- `TELEGRAM_CHAT_ID`: tu chat, el único al que contesta el bot.

Pesos de la nota (`DEFAULT_WEIGHTS`, en `src/jobhunt/scoring.py`; se cambian en
`profile.yaml → scoring.weights`): puesto 20, contrato 20, sitio 20, aptitudes 15, sector 10,
fechas 10, remoto 5. Cómo se juzga cada uno, los niveles de sitio y los topes:
[docs/usage.md → Score](docs/usage.md#3-score). Reglas del perfil:
[docs/usage.md → Create your profile](docs/usage.md#1-create-your-profile). Token y chat
de Telegram: [docs/telegram-bot.md → Set it up](docs/telegram-bot.md#set-it-up).

## Documentación

Está en inglés.

| Página | Qué tiene |
| --- | --- |
| [Uso](docs/usage.md) | Perfil, búsqueda y lista de empresas, nota (pesos, niveles de sitio, topes), preparar y pulir, `jobhunt run`, seguimiento |
| [Bot de Telegram](docs/telegram-bot.md) | Comandos y botones, búsqueda diaria, cómo se monta, arranque al iniciar sesión, avisos sueltos |
| [Programador de tareas de Windows](docs/windows-task-scheduler.md) | `jobhunt run` a diario sin el bot, paso a paso y en PowerShell |
| [Estructura del proyecto](docs/project-layout.md) | Qué hace cada archivo y cada módulo |
| [Límites y ética](docs/limitations-and-ethics.md) | Lo que las reglas no saben hacer, y cómo usar la herramienta con justicia |
| [Diseño](.design/DESIGN.md) | Los colores, las letras y las reglas del informe, y por qué el CV va sin adornos |

## Licencia

[MIT](LICENSE) © 2026 Carlos López Parga. Las letras que van dentro del CV y del informe, Arimo y Chakra Petch, tienen la SIL Open Font License 1.1, que está al lado de cada una.

---

<sub>De <a href="https://github.com/carloslopezparga">Carlos López Parga</a> · <a href="https://www.linkedin.com/in/carloslopezparga">LinkedIn</a> · la imagen es una <a href="https://github.com/carloslopezparga/carloslopezparga/tree/main/scripts/blender">escena de Blender escrita en Python</a></sub>

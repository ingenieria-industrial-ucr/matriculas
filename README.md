# Matrícula

Pre-enrollment review support software / Software de soporte de revisión de pre-matrículas

**Website / Sitio web:** https://ingenieria-industrial-ucr.github.io/matriculas/

[English](#english) · [Español](#español)

---

## English

### What is Matrícula?

Matrícula helps academic advisors at the University of Costa Rica review student
pre-enrollments. It reads each student's record from eMatrícula, compares it with the
study plan, and shows on screen which courses are passed, in progress, or still pending,
so the advisor can review many students in a fraction of the time.

This software is the evolution of a tool born out of the need to reduce the time spent
reviewing pre-enrollments. The first versions were written in Java and printed the results
to the console. Later, a Python 2 script took an Excel template and literally painted the
courses. That version reviewed students one by one: the advisor copied each student's
report from the browser and then ran the script, which read the clipboard.
It helped a lot, but it was still tedious.

A new version was then written in Python 3. It generated the Excel output from scratch,
without a template, and its biggest benefit was that the advisor could type their
credentials and download every record assigned to them. That version ran in the console
and stored the information in text and Excel files.

After sharing it, it became clear that significant improvements were still possible.
They are being implemented gradually:

1. A graphical user interface, so every user can work with the mouse.
2. A database to store the data, so that changes between downloads can be detected and
   the user is told which items to review.
3. On-screen review, without having to generate Excel files.
4. Optional, on-demand Excel reports.
5. Charts to make the review easier and to compare students of the same cohort.
6. Version control through activation keys, so everyone runs the latest version.
7. Distribution through the Python Package Index (PyPI, "pip"), since many potential users
   do not know Python and the previous way of sharing the application required many
   technical steps.

### Installation

**Windows (installer):** download `Matricula-<version>-setup.exe` from the
[Releases](https://github.com/ingenieria-industrial-ucr/matriculas/releases) page and run it.

**Any operating system (pip):** requires Python 3.10 or newer.

```bash
pip install matriculas
matricula
```

On Ubuntu, install Tkinter first and prefer `pipx`:

```bash
sudo apt install python3-tk pipx
pipx install matriculas
matricula
```

The database is stored in `~/.matricula/matricula.db` (`%USERPROFILE%\.matricula\matricula.db`
on Windows). Use another file with `matricula --bd path.db` or the `MATRICULA_DB` environment
variable. If a database from the previous version (`~/.preeii/preeii.db`) exists, it is copied
automatically the first time the application opens.

### Usage

1. **Study plans → Import from eMatrícula…**: open the "Planes de Estudio" page saved as
   HTML/TXT (for example `plan viejo.html` and `plan nuevo.html`) and give it a code
   (e.g. `2015` and `2024`). You can keep as many plans as you need.
2. **Data → Download records from eMatrícula…**, **Data → Process clipboard**, or
   **File → Import students and history from Excel…**.
3. Each student is automatically assigned the plan that best matches their history
   (courses exclusive to each plan). It can be changed manually on the student's page.
4. **File → Export…**: individual curriculum map, maps by folder, consolidated report, or
   data (students + history) in Excel. Exported data and plan files can be imported again.

Generic plan codes (`EF-`, `EG-I`, `SR-II`, `OPT408`, …) are mapped to real courses through
editable rules in **Settings → Course code equivalences**.

Student IDs accept the new format with a letter in the third position (`C6C422`) as well as
the traditional one (`C05999`).

### Building from source

```powershell
git clone https://github.com/ingenieria-industrial-ucr/matriculas.git
cd matriculas
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
python -m unittest discover -s tests
```

- **Run without installing:** `python -m matricula` from the `src` folder.
- **Python package (sdist + wheel):** `pip install build` and then `python -m build`.
- **Windows executable and installer:** install
  [Inno Setup 6](https://jrsoftware.org/isdl.php) and `pip install pyinstaller`, then run
  `powershell -ExecutionPolicy Bypass -File installer\build.ps1`. The results are
  `dist\Matricula.exe` and `installer\Output\Matricula-<version>-setup.exe`.

Official binaries are built by GitHub Actions from this public repository:
[`build.yml`](.github/workflows/build.yml) builds and signs the Windows executable and
installer, and [`publicar.yml`](.github/workflows/publicar.yml) publishes the package to PyPI.

### Architecture (MVC)

```text
src/matricula/
├── app.py            entry point (wires model + controllers + view)
├── config.py         eMatrícula URLs, database path, initial equivalences
├── models/           entities, SQLite (UUIDv6 keys), repositories and curriculum evaluator
├── controllers/      PlanController, EstudianteController
├── views/            Tkinter interface (main window, tabs, curriculum map on Canvas, dialogs)
├── services/         eMatrícula HTML/text parsing, web client, Excel (openpyxl)
└── utils/            UUIDv6 (RFC 9562) and student ID validation
tests/                unit tests (python -m unittest discover -s tests)
installer/            PyInstaller version info, Inno Setup script and build script
legacy/               previous console version, for reference
```

Built with Python 3.10+, Tkinter, SQLite 3 (UUIDv6 primary keys) and openpyxl (Excel reports).

### Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io),
certificate by [SignPath Foundation](https://signpath.org).

Team roles:

- **Committers and reviewers:** [members of ingenieria-industrial-ucr](https://github.com/orgs/ingenieria-industrial-ucr/people)
- **Approvers:** [owners of ingenieria-industrial-ucr](https://github.com/orgs/ingenieria-industrial-ucr/people?query=role%3Aowner)

Only binaries built by GitHub Actions from this repository are signed, and every signing
request for a release is approved manually.

### Privacy policy

This program will not transfer any information to other networked systems unless
specifically requested by the user or the person installing or operating it.

The only network access is to eMatrícula (`ematricula.ucr.ac.cr`), and only when the user
chooses to download student records and enters their own credentials. All data is stored
locally on the user's computer.

### Roadmap

- [ ] PyPI packaging (pip)
- [ ] Graphical interface: testing and design of the overall interface
    - [ ] Tkinter tests
    - [ ] Automatic installation tests with pip
- [x] Database
    - [ ] Database design
    - [ ] Loading of basic data
    - [ ] Database trigger design
- [ ] Web scraping
- [ ] Multiple campuses
- [x] On-screen analysis
- [ ] On-screen charts
- [x] Multiple study plans
- [ ] Multiple degree programs
- [x] Excel reports (import and export)
- [ ] Multiple users

### License

[MIT](LICENSE)

---

## Español

### ¿Qué es Matrícula?

Matrícula ayuda a los docentes consejeros de la Universidad de Costa Rica a revisar las
prematrículas de sus estudiantes. Lee el expediente de cada estudiante desde eMatrícula, lo
compara con el plan de estudios y muestra en pantalla qué cursos están aprobados, en curso o
pendientes, para revisar muchos estudiantes en una fracción del tiempo.

Este software es la evolución de una herramienta que nació por la necesidad de reducir el
tiempo de revisión de las prematrículas. Las primeras versiones fueron realizadas en Java,
que imprimía los resultados en la consola. Posteriormente se hizo un script en Python 2 que
tomaba una plantilla de Excel que literalmente pintaba los cursos. En esa versión se hacía
la revisión uno por uno: se copiaba el informe de cada estudiante desde el navegador y luego
se ejecutaba el script, que leía el portapapeles. Aunque ayudaba bastante a la revisión,
resultaba tedioso.

Por eso se rediseñó una nueva versión en Python 3. También se mejoró la generación de la
salida, al crear un Excel desde cero sin necesidad de una plantilla. Pero el mayor beneficio
de esa versión fue que se digitaban las credenciales y se descargaban todos los expedientes
asignados al docente. Esa versión funcionaba en consola y guardaba la información en
archivos de texto y de Excel.

Después de compartirla, se vio que todavía se podían hacer mejoras significativas, que se
irán implementando de forma paulatina:

1. Interfaz gráfica, para que cada usuario pueda trabajar con el ratón.
2. Base de datos para almacenar la información, con el fin de detectar cambios entre cada
   descarga e indicar al usuario qué elementos debe revisar.
3. Revisión en pantalla, sin necesidad de generar archivos de Excel.
4. Generación opcional y bajo demanda de los informes en Excel.
5. Gráficos para facilitar la revisión y comparar estudiantes de la misma generación.
6. Control de versiones mediante llaves de activación, para que todos usen la última versión.
7. Distribución por medio del Python Package Index (PyPI, "pip"), ya que muchos de los
   potenciales usuarios no conocen Python y la forma anterior de compartir la aplicación
   requería muchas tareas técnicas.

### Instalación

**Windows (instalador):** descargue `Matricula-<versión>-setup.exe` desde la página de
[Releases](https://github.com/ingenieria-industrial-ucr/matriculas/releases) y ejecútelo.

**Cualquier sistema operativo (pip):** requiere Python 3.10 o superior.

```bash
pip install matriculas
matricula
```

En Ubuntu, instale primero Tkinter y use preferiblemente `pipx`:

```bash
sudo apt install python3-tk pipx
pipx install matriculas
matricula
```

La base de datos se guarda en `~/.matricula/matricula.db` (`%USERPROFILE%\.matricula\matricula.db`
en Windows). Se puede usar otro archivo con `matricula --bd ruta.db` o con la variable de
entorno `MATRICULA_DB`. Si existe una base de datos de la versión anterior
(`~/.preeii/preeii.db`), se copia automáticamente la primera vez que se abre la aplicación.

### Uso

1. **Planes de estudio → Importar de eMatrícula…**: abra la página «Planes de Estudio»
   guardada como HTML/TXT (por ejemplo `plan viejo.html` y `plan nuevo.html`) y asígnele un
   código (p. ej. `2015` y `2024`). Se pueden tener tantos planes como se necesite.
2. **Datos → Descargar expedientes de eMatrícula…**, **Datos → Procesar portapapeles**, o
   **Archivo → Importar estudiantes e historial de Excel…**.
3. A cada estudiante se le asigna automáticamente el plan cuyo historial coincide mejor
   (cursos exclusivos de cada plan). Se puede cambiar manualmente en la ficha del estudiante.
4. **Archivo → Exportar…**: malla individual, mallas por carpeta, reporte consolidado o
   datos (estudiantes + historial) en Excel. Los archivos de datos y de planes exportados
   se pueden volver a importar.

Las siglas genéricas del plan (`EF-`, `EG-I`, `SR-II`, `OPT408`, …) se relacionan con los
cursos reales mediante reglas editables en **Configuración → Equivalencias de siglas**.

El carné admite el formato nuevo con letra en el tercer carácter (`C6C422`) además del
tradicional (`C05999`).

### Compilar desde el código fuente

```powershell
git clone https://github.com/ingenieria-industrial-ucr/matriculas.git
cd matriculas
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
python -m unittest discover -s tests
```

- **Ejecutar sin instalar:** `python -m matricula` desde la carpeta `src`.
- **Paquete de Python (sdist + wheel):** `pip install build` y luego `python -m build`.
- **Ejecutable e instalador de Windows:** instale
  [Inno Setup 6](https://jrsoftware.org/isdl.php) y `pip install pyinstaller`, y ejecute
  `powershell -ExecutionPolicy Bypass -File installer\build.ps1`. Se generan
  `dist\Matricula.exe` e `installer\Output\Matricula-<versión>-setup.exe`.

Los binarios oficiales se compilan con GitHub Actions desde este repositorio público:
[`build.yml`](.github/workflows/build.yml) compila y firma el ejecutable y el instalador de
Windows, y [`publicar.yml`](.github/workflows/publicar.yml) publica el paquete en PyPI.

### Arquitectura (MVC)

```text
src/matricula/
├── app.py            punto de entrada (arma modelo + controladores + vista)
├── config.py         URLs de eMatrícula, ruta de la BD, equivalencias iniciales
├── models/           entidades, SQLite (llaves UUIDv6), repositorios y evaluador de la malla
├── controllers/      PlanController, EstudianteController
├── views/            interfaz Tkinter (ventana principal, pestañas, malla en Canvas, diálogos)
├── services/         lectura de HTML/texto de eMatrícula, cliente web, Excel (openpyxl)
└── utils/            UUIDv6 (RFC 9562) y validación de carné
tests/                pruebas unitarias (python -m unittest discover -s tests)
installer/            versión para PyInstaller, script de Inno Setup y script de compilación
legacy/               versión de consola anterior, como referencia
```

Desarrollado con Python 3.10+, Tkinter, SQLite 3 (llaves primarias UUIDv6) y openpyxl
(reportes en Excel).

### Política de firma de código (Code signing policy)

Firma de código gratuita proporcionada por [SignPath.io](https://about.signpath.io),
certificado de [SignPath Foundation](https://signpath.org).

Roles del equipo:

- **Autores y revisores (committers and reviewers):** [miembros de ingenieria-industrial-ucr](https://github.com/orgs/ingenieria-industrial-ucr/people)
- **Aprobadores (approvers):** [dueños de ingenieria-industrial-ucr](https://github.com/orgs/ingenieria-industrial-ucr/people?query=role%3Aowner)

Solo se firman los binarios compilados por GitHub Actions desde este repositorio, y cada
solicitud de firma de un Release se aprueba manualmente.

### Política de privacidad

Este programa no transfiere ninguna información a otros sistemas en red, salvo que lo
solicite expresamente el usuario o la persona que lo instala o lo opera.

El único acceso a la red es a eMatrícula (`ematricula.ucr.ac.cr`), y solo cuando el usuario
decide descargar los expedientes e ingresa sus propias credenciales. Todos los datos se
guardan localmente en la computadora del usuario.

### Hoja de ruta

- [ ] Empaquetado para PyPI (pip)
- [ ] Interfaz gráfica: pruebas y diseño de la interfaz general
    - [ ] Pruebas de Tkinter
    - [ ] Pruebas de instalación automática con pip
- [x] Base de datos
    - [ ] Diseño de la base de datos
    - [ ] Carga de datos básicos
    - [ ] Diseño de triggers de la base de datos
- [ ] Web scraping
- [ ] Multisede
- [x] Análisis en pantalla
- [ ] Gráficos en pantalla
- [x] Múltiples planes de estudio
- [ ] Multicarrera
- [x] Reportes en Excel (importar y exportar)
- [ ] Multiusuario

### Licencia

[MIT](LICENSE)

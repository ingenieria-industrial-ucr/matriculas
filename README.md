# Matrícula

Software de soporte de revisión de pre-matrículas
/
Pre-enrollment review support software

## ¿Qué es Matrícula?

Este software es la evolución de un software que nació por la necesidad
de reducir el tiempo de revisión de las prematrículas. Las primeras
versiones fueron realizadas en Java, que imprimía los resutados en la consola.
Posteriormente se hizo un script en Python 2 que tomaba una plantilla de Excel
que literalmente pintaba los cursos. En esta versión se hacía la revisión uno
por uno, a través del "copy" de los contenidos del informe de cada estudiante
en el navegador. Luego se ejecutaba el "script", que leía el "clipboard" de la
memoria de acceso aleatorio (RAM). Esto aunque ayudaba bastante a la revisión,
resultaba un tedioso.

Por lo que se rediseña una nueva versión, utilizando Python 3. También se mejoró
la generación de la salida, al crear un Excel desde cero sin necesidad de
utilizar una plantilla. Pero el mayor beneficio de esta versión, es que se
digite la credenciales y descarga todos los expedientes asigandos al docente.
Esta versión está diseñada en "consola". Esta aplicación guarda la información
en archivos de texto y archivos de Excel.

Por lo que se considerá después de compartir este software que se todavía se
pueden hacer mejoras significativas. Entre las cuales, se irán implementando
de forma paulatina. Acá se hace un resumen de las nuevas características a
implementar:

1. UI, se está diseñando una interfaz gráfica, donde cada usuario pueda interactuar
   con la aplicación a través del ratón.
2. Incorporación de una base de datos, para almacenar los datos. Este tiene como
   fin poder comparar si hay cambios en cada "descarga" de los datos. Para indicar
   al usuario que elementos debería de revisar.
3. Revisión en pantalla, sin necesidad de generar archivos de Excel.
4. Generación opcional y bajo demanda de los informes en Excel.
5. Generación de gráficos para facilitar la revisión y poder comparar entre estudiantes
   cogeneracionales.
6. Control del versionamiento a través de llaves de activación. Esto facilita que todos
   quienes usen este software tengan las últimas versiones y evitar que se ejecuten
   versiones antiguas.
7. Distribución del software a través del Python Package Index (PyPI), conocido como "pip",
   dado que muchos de los potenciales usuarios no poseen conocimiento sobre programación
   en Python. La anterior forma de "compartir la aplicación" requería ejecutar muchas
   tareas técnicas.

## Instalación y uso

```powershell
pip install matriculas
matricula
```

Para desarrollo, desde la raíz del proyecto: `pip install -e .`.
También se puede ejecutar sin instalar: `python -m matricula` desde la carpeta `src`
(requiere `pip install -r requirements.txt`). La base de datos se guarda en
`%USERPROFILE%\.matricula\matricula.db`; se puede cambiar con `matricula --bd ruta.db` o con
la variable de entorno `MATRICULA_DB`. Si existe una base de datos de la versión anterior
(`%USERPROFILE%\.preeii\preeii.db`), se copia automáticamente la primera vez que se abre.

Flujo de trabajo:

1. **Planes de estudio → Importar de eMatrícula…**: abra la página «Planes de Estudio»
   guardada como HTML/TXT (por ejemplo `plan viejo.txt` y `plan nuevo.txt`) y asígnele un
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

## Arquitectura (MVC)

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
legacy/               versión de consola anterior, como referencia
```

## Características técnicas de la aplicación

Este software está desarrollado con:

1. Python 3.10 (o superior)
2. Tkinter
3. SQLite 3 (llaves primarias UUIDv6)
4. openpyxl (reportes en Excel)

## Roadmap

Este es un resumen de las liberaciones del software.

```mermaid
gitGraph
    commit id: "Creación del proyecto"
```

## Características por implementar

- [ ] Empaquetado del PIP
- [ ] UI: Prueba y diseño de las interfaz general de la aplicación
    1.
        - [ ] Pruebas de TKinter
    1.
        - [ ] Pruebas de instalación automática en PIP
- [x] Base de datos
    1.
        - [ ] Diseño de la base de datos
    1.
        - [ ] Carga de datos básicos
    1.
        - [ ] Diseño de triggers de la base de datos
- [ ] Web scrapting
- [ ] Multisede
- [x] Análisis en pantalla
- [ ] Gráficos en pantalla
- [x] Multiplan de estudios
- [ ] Multicarrera
- [x] Reportes en excel (importar y exportar)
- [ ] Multiusuario

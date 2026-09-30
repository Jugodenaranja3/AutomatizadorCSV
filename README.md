# AutomatizadorCSV

AutomatizadorCSV es una aplicación web para **descubrir, descargar, normalizar, aplanar y exportar datasets estadísticos oficiales del Perú**.

El proyecto está construido con un backend en **FastAPI/Python** y un frontend en **React + TypeScript + Vite**. Actualmente cuenta con integración funcional para:

- **BCRP** — Banco Central de Reserva del Perú.
- **SBS** — Superintendencia de Banca, Seguros y AFP.

Las fuentes **MEF** y **SUNAT** forman parte del alcance del proyecto, pero todavía no están implementadas en esta versión.

---

## Estado actual

| Fuente | Estado | Funcionalidad disponible |
|---|---|---|
| BCRP | ✅ Funcional | Discovery, selección de series, procesamiento, aplanado, validación y Excel |
| SBS | ✅ Funcional | Discovery de reportes/periodos, descarga XLS, procesamiento por familia, aplanado, validación y Excel |
| MEF | ⏳ Pendiente | Próxima fuente a integrar |
| SUNAT | ⏳ Pendiente | Pendiente después de MEF |

### BCRP soporta

- Frecuencia diaria.
- Frecuencia mensual.
- Frecuencia trimestral.
- Frecuencia anual.
- Descubrimiento de datasets.
- Descubrimiento y selección de series.
- Selección de rango temporal.
- Procesamiento mediante API oficial.
- Exportación a Excel.
- Interfaz web completa.

### SBS soporta actualmente

Los reportes SBS se procesan a partir de los archivos XLS oficiales publicados por la institución.

| Código | Reporte | Familia interna |
|---|---|---|
| `C-1216` | Créditos Directos por Sector Económico y Caja Municipal | `matrix_entity` |
| `B-2311` | Créditos Directos y Número de Deudores de la Banca Múltiple por Tipo de Crédito y Sector Económico | `measure_table` |

> El código SBS se conserva por trazabilidad. La interfaz presenta también el nombre descriptivo del reporte.

---

# Tecnologías

## Backend

- Python 3.13+
- FastAPI
- Uvicorn
- HTTPX
- BeautifulSoup4
- lxml
- Pydantic
- OpenPyXL
- xlrd 2.0.2
- Pytest

## Frontend

- React
- TypeScript
- Vite
- ESLint
- npm

---

# Versiones probadas

El proyecto se ha probado correctamente con:

```text
Python 3.13.2
Node.js 22.18.0
npm 10.9.3
```

El archivo `pyproject.toml` requiere:

```text
Python >= 3.13
```

---

# Estructura principal

```text
AutomatizadorCSV/
│
├── src/
│   └── automatizador_csv/
│       ├── api/
│       │   ├── main.py
│       │   ├── bcrp_routes.py
│       │   ├── bcrp_dataset_routes.py
│       │   ├── bcrp_frequency_routes.py
│       │   ├── schemas.py
│       │   ├── sbs_routes.py
│       │   └── sbs_schemas.py
│       │
│       └── sources/
│           ├── bcrp/
│           └── sbs/
│
├── tests/
│   ├── test_bcrp_*.py
│   └── test_sbs_*.py
│
├── web/
│   ├── src/
│   │   ├── App.tsx
│   │   ├── App.css
│   │   └── SBSView.tsx
│   ├── package.json
│   └── ...
│
├── output/
├── pyproject.toml
├── requirements.txt
├── .gitignore
└── README.md
```

---

# Requisitos previos

Antes de clonar el proyecto, instala:

1. **Git**
2. **Python 3.13 o superior**
3. **Node.js 22 recomendado**
4. **npm**

Comprueba las versiones:

```powershell
git --version
python --version
node --version
npm --version
```

---

# Instalación desde cero

Las siguientes instrucciones fueron pensadas y probadas principalmente para **Windows PowerShell**.

## 1. Clonar el repositorio

```powershell
git clone https://github.com/Jugodenaranja3/AutomatizadorCSV.git
```

Entrar al proyecto:

```powershell
cd .\AutomatizadorCSV
```

Si necesitas trabajar específicamente con la versión SBS actual:

```powershell
git switch feature/sbs-support
```

> Si la rama ya fue integrada posteriormente a otra rama principal, utiliza la rama que corresponda al flujo de trabajo actual del repositorio.

---

# Configuración del backend

## 2. Crear el entorno virtual

Desde la raíz del proyecto:

```powershell
python -m venv .venv
```

## 3. Activar el entorno virtual

PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

El prompt debería mostrar algo similar a:

```text
(.venv) PS C:\...\AutomatizadorCSV>
```

### Si PowerShell bloquea la activación

Puedes habilitar scripts para el usuario actual:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Luego vuelve a activar:

```powershell
.\.venv\Scripts\Activate.ps1
```

---

## 4. Actualizar pip

```powershell
python -m pip install --upgrade pip
```

---

## 5. Instalar dependencias Python

```powershell
pip install -r requirements.txt
```

Las dependencias actuales son:

```text
fastapi
uvicorn[standard]
httpx
beautifulsoup4
lxml
pydantic
pytest
openpyxl
xlrd==2.0.2
```

---

## 6. Instalar el proyecto en modo editable

El proyecto utiliza una estructura `src/` y está definido mediante `pyproject.toml`.

Ejecuta:

```powershell
pip install -e .
```

Esto permite importar correctamente:

```python
automatizador_csv
```

desde el entorno virtual mientras trabajas sobre el código fuente.

---

# Configuración del frontend

## 7. Entrar a la carpeta web

```powershell
cd .\web
```

## 8. Instalar dependencias Node

```powershell
npm install
```

## 9. Volver a la raíz

```powershell
cd ..
```

Con esto el proyecto queda instalado.

---

# Levantar el sistema

Durante desarrollo se utilizan **dos terminales**.

---

## Terminal 1 — Backend FastAPI

Desde la raíz:

```powershell
.\.venv\Scripts\Activate.ps1
```

Luego:

```powershell
uvicorn automatizador_csv.api.main:app --reload --host 127.0.0.1 --port 8000
```

El backend queda disponible en:

```text
http://127.0.0.1:8000
```

### Health check

Abrir:

```text
http://127.0.0.1:8000/health
```

Respuesta esperada:

```json
{
  "status": "ok",
  "service": "AutomatizadorCSV API",
  "version": "0.4.0"
}
```

### Swagger

FastAPI genera documentación interactiva automáticamente:

```text
http://127.0.0.1:8000/docs
```

También puede consultarse:

```text
http://127.0.0.1:8000/redoc
```

---

## Terminal 2 — Frontend React/Vite

Desde la raíz:

```powershell
cd .\web
```

Ejecuta:

```powershell
npm run dev
```

El frontend queda disponible normalmente en:

```text
http://localhost:5173
```

Abre esa dirección en el navegador.

---

# Resumen rápido para levantar el proyecto

## Terminal 1

```powershell
cd .\AutomatizadorCSV
.\.venv\Scripts\Activate.ps1
uvicorn automatizador_csv.api.main:app --reload --host 127.0.0.1 --port 8000
```

## Terminal 2

```powershell
cd .\AutomatizadorCSV\web
npm run dev
```

## Navegador

```text
http://localhost:5173
```

---

# Flujo BCRP

El flujo general de BCRP es:

```text
BCRPData
   ↓
descubrimiento de frecuencia
   ↓
descubrimiento de dataset
   ↓
descubrimiento de series
   ↓
selección de series
   ↓
selección de rango
   ↓
API oficial BCRP
   ↓
normalización temporal
   ↓
aplanado
   ↓
validación
   ↓
Excel
```

La aplicación evita asumir el orden de las series devueltas por la API y conserva la trazabilidad hacia los códigos originales.

Los valores `n.d.` se preservan como valores ausentes (`None`) y **no se convierten en cero**.

---

# Flujo SBS

El flujo SBS funciona de forma diferente porque los reportes utilizados se publican como archivos XLS oficiales.

```text
Página estadística SBS
   ↓
discovery de recursos publicados
   ↓
selección de reporte
   ↓
selección de periodo inicial/final
   ↓
descarga de XLS oficiales
   ↓
family registry
   ↓
parser
   ↓
flattener
   ↓
validación
   ↓
Excel
```

La aplicación **no inventa URLs ni meses inexistentes**.

Los periodos disponibles se obtienen desde los recursos realmente publicados por SBS.

---

# Familias SBS

El sistema utiliza familias internas para procesar diferentes estructuras sin llenar el código de condiciones por cada reporte.

## `matrix_entity`

Ejemplo:

```text
C-1216
sector económico × entidad
```

Componentes:

```text
SBSXlsParser
SBSFlattener
SBSExcelExporter
```

## `measure_table`

Ejemplo:

```text
B-2311

tipo de crédito
  └── sector
      └── subsector
          ×
        medidas
```

Componentes:

```text
SBSMeasureTableParser
SBSMeasureTableFlattener
SBSMeasureTableExcelExporter
```

---

# Endpoints SBS

## Listar reportes soportados

```http
GET /api/sbs/reports
```

Ejemplo:

```text
http://127.0.0.1:8000/api/sbs/reports
```

---

## Obtener periodos publicados

```http
GET /api/sbs/reports/{report_code}/periods
```

Ejemplo:

```text
http://127.0.0.1:8000/api/sbs/reports/B-2311/periods
```

---

## Procesar datos

```http
POST /api/sbs/process
```

Ejemplo JSON:

```json
{
  "report_code": "B-2311",
  "start_period": "2026-01",
  "end_period": "2026-03"
}
```

---

## Descargar Excel generado

```http
GET /api/sbs/files/{file_id}
```

El `file_id` se devuelve después de una ejecución exitosa de `/api/sbs/process`.

---

# Archivos Excel generados

Los resultados se entregan como archivos `.xlsx`.

Dependiendo de la fuente y familia, el workbook contiene hojas como:

```text
ORIGINAL_SBS
APLANADO
METADATOS
VALIDACION
```

La hoja `APLANADO` contiene el resultado en formato largo.

La hoja `VALIDACION` incluye controles estructurales y un estado global.

---

# Ejemplos SBS validados

## B-2311 — enero a marzo de 2026

Resultado validado:

```text
Recursos XLS procesados: 3
Reportes interpretados:  3
Observaciones obtenidas: 585
Filas aplanadas:         585
Valores ausentes:        0
Periodos no publicados:  0
Estado global:            OK
```

## C-1216 — enero a marzo de 2026

Resultado validado:

```text
Recursos XLS procesados: 3
Reportes interpretados:  3
Observaciones obtenidas: 819
Filas aplanadas:         819
Valores ausentes:        0
Periodos no publicados:  0
Estado global:            OK
```

---

# Ejecutar pruebas

Desde la raíz con el entorno virtual activo:

```powershell
pytest -q
```

Estado de referencia al cierre de BCRP + SBS:

```text
153 passed
```

> Este número puede aumentar a medida que se integren MEF, SUNAT u otras mejoras.

---

# Validar el frontend

Desde `web/`:

```powershell
npm run build
```

Luego:

```powershell
npm run lint
```

En el estado de referencia BCRP + SBS ambos comandos terminan correctamente sin errores.

---

# Validación completa recomendada antes de un commit

Desde la raíz:

```powershell
pytest -q
```

Después:

```powershell
cd .\web
npm run build
npm run lint
cd ..
```

---

# Directorio `output`

El sistema puede generar archivos temporales o resultados dentro de:

```text
output/
```

Esta carpeta está ignorada por Git.

Los Excel generados **no deben considerarse almacenamiento permanente** del sistema.

---

# `.gitignore`

Actualmente se excluyen, entre otros:

```text
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.vscode/
.env
output/
*.log
*.egg-info/
build/
dist/
```

No subir manualmente:

- `.venv`
- `node_modules`
- builds
- archivos Excel generados
- outputs temporales
- archivos `.env`
- logs

---

# Ramas relevantes

Durante el desarrollo se han utilizado ramas por bloques funcionales.

Entre las ramas conocidas:

```text
feature/bcrp-series-frequency
feature/sbs-support
```

La rama SBS contiene los commits de cierre:

```text
ac761d6 feat(sbs): add multi-family processing pipeline and API support
d352a15 feat(web): add SBS discovery processing and download flow
```

Antes de empezar cambios nuevos verifica:

```powershell
git branch --show-current
git status
```

---

# Política de desarrollo del proyecto

Para mantener estable el sistema:

- BCRP está considerado funcional y congelado salvo bug comprobado.
- SBS está considerado funcional como adapter base y congelado salvo bug o ampliación explícita.
- Cada nueva fuente debe auditarse antes de crear parsers.
- No asumir que una fila del maestro equivale a un parser.
- No inventar periodos.
- No inventar unidades.
- No inventar granularidad.
- No convertir ausentes en `0`.
- Mantener trazabilidad al recurso oficial.
- Reutilizar familias existentes cuando la estructura sea equivalente.
- Crear una familia nueva solamente cuando la estructura real lo requiera.

---

# Fuentes pendientes

## MEF

Pendiente de implementación.

La estrategia será investigar primero el mecanismo oficial de publicación y después construir una vertical pequeña y comprobable.

## SUNAT

Pendiente de implementación.

Se analizarán los recursos oficiales reales antes de definir parser, pipeline o frontend.

---

# Solución de problemas

## `python` no se reconoce

Verifica la instalación:

```powershell
python --version
```

Si tienes varias versiones de Python:

```powershell
py -3.13 --version
```

También puedes crear el entorno con:

```powershell
py -3.13 -m venv .venv
```

---

## No se puede activar `.venv`

PowerShell puede bloquear scripts.

Ejecuta una vez:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Después:

```powershell
.\.venv\Scripts\Activate.ps1
```

---

## `ModuleNotFoundError: automatizador_csv`

Comprueba que estás en la raíz, que el entorno está activo y que instalaste el proyecto:

```powershell
pip install -e .
```

---

## El frontend muestra errores de conexión

Comprueba que FastAPI está ejecutándose en:

```text
http://127.0.0.1:8000
```

Health check:

```text
http://127.0.0.1:8000/health
```

Después comprueba Vite:

```text
http://localhost:5173
```

---

## Puerto 8000 ocupado

Puedes revisar qué proceso lo utiliza:

```powershell
netstat -ano | findstr :8000
```

El frontend de desarrollo actualmente espera el backend en el puerto `8000`, por lo que cambiar el puerto puede requerir ajustar la configuración del cliente.

---

## Puerto 5173 ocupado

Vite puede seleccionar otro puerto automáticamente, pero el backend actualmente permite CORS para:

```text
http://localhost:5173
http://127.0.0.1:5173
```

Para evitar problemas durante desarrollo, se recomienda utilizar el puerto `5173`.

---

## Error temporal descargando un recurso SBS

SBS es una fuente externa y una descarga puede fallar temporalmente por red o disponibilidad del servidor oficial.

Antes de modificar código:

1. vuelve a intentar el mismo rango;
2. comprueba el endpoint de periodos;
3. verifica si el recurso oficial sigue accesible.

Durante las validaciones del proyecto se observó un fallo aislado de descarga que posteriormente funcionó correctamente sin modificar código.

Si el problema se vuelve repetitivo, se deberá revisar resiliencia HTTP, reintentos y clasificación de errores externos.

---

## El Excel B-2311 contiene celdas jerárquicas vacías

Puede ser correcto.

B-2311 conserva una jerarquía:

```text
tipo de crédito
sector
subsector
total
```

Una fila de nivel `credit_type` no necesita tener `sector` o `subsector`.

Una fila de nivel `sector` puede no tener `subsector`.

El total general tampoco pertenece necesariamente a un tipo de crédito específico.

No rellenar esas celdas con datos inventados.

---

# Uso responsable de las fuentes

AutomatizadorCSV consume información publicada por organismos oficiales.

El sistema debe:

- conservar la fuente original;
- respetar los periodos publicados;
- evitar alterar semánticamente los datos;
- mantener trazabilidad hacia códigos, URLs y archivos originales.

Las condiciones de uso de cada fuente deben revisarse antes de un despliegue público o uso fuera del contexto previsto.

---

# Próximo objetivo

Después del cierre funcional de BCRP y SBS, el orden previsto es:

```text
1. Preparar despliegue/hosting
2. Integrar MEF
3. Integrar SUNAT
4. Construir posteriormente el procesamiento maestro por lote
```

El procesamiento maestro final se abordará una vez que los cuatro adapters de fuente sean estables.

---

# Comandos de referencia

## Instalar todo desde cero

```powershell
git clone https://github.com/Jugodenaranja3/AutomatizadorCSV.git
cd .\AutomatizadorCSV

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .

cd .\web
npm install
cd ..
```

## Backend

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn automatizador_csv.api.main:app --reload --host 127.0.0.1 --port 8000
```

## Frontend

```powershell
cd .\web
npm run dev
```

## Tests backend

```powershell
pytest -q
```

## Build frontend

```powershell
cd .\web
npm run build
```

## Lint frontend

```powershell
cd .\web
npm run lint
```

---

# Acceso local

| Servicio | URL |
|---|---|
| Frontend | `http://localhost:5173` |
| Backend | `http://127.0.0.1:8000` |
| Health | `http://127.0.0.1:8000/health` |
| Swagger | `http://127.0.0.1:8000/docs` |
| ReDoc | `http://127.0.0.1:8000/redoc` |

---

## Nota

Este README describe el estado funcional actual del proyecto antes de preparar su despliegue en la nube. La sección de producción/hosting deberá actualizarse una vez que se complete y valide el proceso de deployment.

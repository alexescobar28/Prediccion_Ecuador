# Guía de Despliegue — API Demográfica Ecuador en Azure Container Apps
## Desde cero hasta producción, sin experiencia previa en Docker

---

## Qué vas a tener al final

```
Tu computadora
    └─ ecuador_api/         ← carpeta del proyecto
         ├─ app/main.py     ← la API FastAPI (8 endpoints)
         ├─ data/           ← los 4 CSV con resultados del modelo
         ├─ Dockerfile      ← instrucciones para construir el contenedor
         ├─ docker-compose.yml ← para pruebas locales
         └─ tests/          ← tests automáticos

                  │
                  │  docker build + push
                  ▼
         Azure Container Registry
              (imagen guardada)
                  │
                  │  az containerapp create
                  ▼
         Azure Container Apps
              (API pública en internet)
                  │
                  ▼
    https://ecuador-api.azurecontainerapps.io/docs
```

---

## PARTE 1 — Instalaciones en tu computadora

### 1.1 Instalar Docker Desktop

Docker es el software que construye y ejecuta contenedores.

**Windows / Mac:**
1. Ve a https://www.docker.com/products/docker-desktop
2. Descarga e instala Docker Desktop
3. Reinicia tu computadora
4. Abre la aplicación Docker Desktop (debe aparecer la ballena en la barra de tareas)

**Verificar instalación:**
```bash
docker --version
# Debe mostrar: Docker version 24.x.x o superior
```

### 1.2 Instalar Azure CLI

La CLI de Azure es la herramienta de línea de comandos para gestionar servicios Azure.

**Windows:**
```powershell
winget install Microsoft.AzureCLI
```

**Mac:**
```bash
brew install azure-cli
```

**Linux (Ubuntu/Debian):**
```bash
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash
```

**Verificar instalación:**
```bash
az --version
# Debe mostrar: azure-cli 2.x.x o superior
```

### 1.3 Instalar Python (si no lo tienes)

```bash
# Verificar si ya tienes Python:
python --version
# o
python3 --version
# Necesitas Python 3.11 o superior
```

Si no lo tienes: https://www.python.org/downloads/

---

## PARTE 2 — Preparar el proyecto en tu computadora

### 2.1 Estructura de archivos

Crea la siguiente carpeta en tu computadora y copia los archivos:

```
ecuador_api/
├── app/
│   └── main.py                    ← la API (copiar del entregable)
├── data/
│   ├── pronostico.csv             ← pronostico_provincial_v2.csv
│   ├── tasas_intercensales.csv    ← tasas_intercensales_v2.csv
│   ├── features_cpv.csv           ← features_cpv_provincia.csv
│   └── resumen.csv                ← resumen_ejecutivo_provincial.csv
├── tests/
│   └── test_api.py                ← tests (copiar del entregable)
├── Dockerfile                     ← copiar del entregable
├── docker-compose.yml             ← copiar del entregable
└── requirements.txt               ← copiar del entregable
```

> **IMPORTANTE:** Renombra los CSV al copiarlos a la carpeta data/:
> - `pronostico_provincial_v2.csv` → `pronostico.csv`
> - `tasas_intercensales_v2.csv`   → `tasas_intercensales.csv`
> - `features_cpv_provincia.csv`   → `features_cpv.csv`
> - `resumen_ejecutivo_v2.csv`     → `resumen.csv`

### 2.2 Instalar dependencias de Python para pruebas locales

Abre una terminal, navega a la carpeta `ecuador_api` y ejecuta:

```bash
cd ecuador_api

# Crear entorno virtual (buena práctica — aísla las dependencias)
python -m venv venv

# Activar entorno virtual
# En Windows:
venv\Scripts\activate
# En Mac/Linux:
source venv/bin/activate

# Instalar dependencias
pip install fastapi uvicorn pandas numpy pydantic httpx pytest
```

---

## PARTE 3 — Probar la API localmente (sin Docker)

Antes de construir el contenedor, verifica que el código funciona.

### 3.1 Ejecutar la API directamente con Python

```bash
# Desde la carpeta ecuador_api/ con el venv activado:
uvicorn app.main:app --reload --port 8000
```

Debes ver:
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started reloader process
INFO:     Application startup complete.
```

### 3.2 Probar en el navegador

Abre tu navegador y ve a:
- **Documentación interactiva (Swagger):** http://localhost:8000/docs
- **Health check:** http://localhost:8000/
- **Lista de provincias:** http://localhost:8000/provincias
- **Ranking:** http://localhost:8000/ranking

En Swagger UI puedes ejecutar cualquier endpoint haciendo clic en él y luego en "Try it out".

### 3.3 Ejecutar los tests automáticos

```bash
# Desde la carpeta ecuador_api/:
pytest tests/test_api.py -v
```

Debes ver algo como:
```
tests/test_api.py::TestHealthCheck::test_health_ok PASSED
tests/test_api.py::TestProvincias::test_lista_provincias PASSED
tests/test_api.py::TestPronosticoProvincia::test_pronostico_guayas PASSED
...
========================= 24 passed in 2.31s =========================
```

Si todos los tests pasan, el código está listo para el contenedor.

Detén la API con `CTRL + C`.

---

## PARTE 4 — Construir y probar el contenedor Docker localmente

### 4.1 Entender qué hace Docker

```
Tu código Python  ──►  Dockerfile  ──►  Imagen Docker  ──►  Contenedor en ejecución
   (archivos)        (instrucciones)    (paquete portable)    (la API corriendo)
```

- **Imagen:** como una fotografía de tu aplicación con todo lo necesario para correr
- **Contenedor:** la imagen ejecutándose como proceso
- **Dockerfile:** el recetario para construir la imagen

### 4.2 Construir la imagen Docker

```bash
# Desde la carpeta ecuador_api/ (donde está el Dockerfile):
docker build -t ecuador-api:1.0 .

#   -t ecuador-api:1.0  → nombre:versión de la imagen
#   .                   → usa el Dockerfile del directorio actual
```

La primera vez tarda 2-5 minutos (descarga Python y las dependencias).
Las siguientes veces usa caché y es mucho más rápido.

Verás mensajes como:
```
[1/5] FROM docker.io/library/python:3.11-slim
[2/5] COPY requirements.txt .
[3/5] RUN pip install...
[4/5] COPY app/ ./app/
[5/5] COPY data/ ./data/
Successfully built a3f9c2b1d4e5
Successfully tagged ecuador-api:1.0
```

### 4.3 Verificar que la imagen se creó

```bash
docker images
# Debe aparecer:
# REPOSITORY      TAG    IMAGE ID       CREATED         SIZE
# ecuador-api     1.0    a3f9c2b1d4e5   2 minutes ago   312MB
```

### 4.4 Ejecutar el contenedor localmente

**Opción A — Comando directo:**
```bash
docker run -p 8000:8000 ecuador-api:1.0

#   -p 8000:8000  → mapea el puerto local 8000 al puerto 8000 del contenedor
```

**Opción B — Con Docker Compose (recomendado para desarrollo):**
```bash
docker compose up --build

# --build  → reconstruye la imagen antes de ejecutar
```

Prueba nuevamente en http://localhost:8000/docs — ahora corre dentro del contenedor.

Para detener: `CTRL + C` y luego `docker compose down`.

---

## PARTE 5 — Crear recursos en Azure

### 5.1 Iniciar sesión en Azure

```bash
az login
# Abre el navegador automáticamente para que inicies sesión
# con tu cuenta de Azure
```

### 5.2 Verificar tu suscripción

```bash
az account show
# Muestra tu suscripción activa
# Si tienes varias, selecciona la correcta:
az account set --subscription "NOMBRE_O_ID_DE_TU_SUSCRIPCION"
```

### 5.3 Crear un Resource Group

Un Resource Group es un contenedor lógico que agrupa todos tus recursos Azure.

```bash
az group create \
  --name rg-ecuador-demografica \
  --location eastus

# --name     → nombre del grupo (puedes cambiarlo)
# --location → datacenter más cercano (eastus=Virginia, westus=California,
#              brazilsouth=Brasil, este último tiene latencia menor desde Ecuador)
```

### 5.4 Crear Azure Container Registry (ACR)

El ACR es el repositorio privado donde guardas tus imágenes Docker, equivalente a GitHub pero para imágenes de contenedor.

```bash
az acr create \
  --resource-group rg-ecuador-demografica \
  --name acrdemograficaecuador \
  --sku Basic \
  --admin-enabled true

# --name   → IMPORTANTE: solo letras y números, sin guiones, entre 5-50 chars
#            debe ser único globalmente en Azure
# --sku    → Basic es suficiente para comenzar (~$0.17/día)
```

### 5.5 Obtener credenciales del ACR

```bash
az acr credential show --name acrdemograficaecuador

# Guarda el output — necesitarás el username y password en el siguiente paso
# Ejemplo de output:
# {
#   "username": "acrdemograficaecuador",
#   "passwords": [{"name": "password", "value": "AbCd1234..."}]
# }
```

---

## PARTE 6 — Subir la imagen a Azure Container Registry

### 6.1 Iniciar sesión en el ACR desde Docker

```bash
az acr login --name acrdemograficaecuador
# Mensaje: Login Succeeded
```

### 6.2 Etiquetar la imagen con la URL del ACR

Las imágenes que se suben a un registro necesitan incluir la URL del registro en su nombre.

```bash
docker tag ecuador-api:1.0 acrdemograficaecuador.azurecr.io/ecuador-api:1.0

# Formato: NOMBRE_ACR.azurecr.io/NOMBRE_IMAGEN:VERSION
```

### 6.3 Subir la imagen al ACR

```bash
docker push acrdemograficaecuador.azurecr.io/ecuador-api:1.0

# Tarda 1-3 minutos según tu conexión
# Verás las capas subiendo:
# 1.0: digest: sha256:... size: ...
```

### 6.4 Verificar que la imagen está en Azure

```bash
az acr repository list --name acrdemograficaecuador --output table
# Debe mostrar: ecuador-api

az acr repository show-tags --name acrdemograficaecuador \
  --repository ecuador-api --output table
# Debe mostrar: 1.0
```

---

## PARTE 7 — Desplegar en Azure Container Apps

Azure Container Apps es la plataforma serverless de Azure para contenedores — maneja automáticamente el escalado, los certificados TLS y el balanceo de carga.

### 7.1 Instalar la extensión de Container Apps en Azure CLI

```bash
az extension add --name containerapp --upgrade
```

### 7.2 Registrar los proveedores necesarios en Azure

```bash
az provider register --namespace Microsoft.App
az provider register --namespace Microsoft.OperationalInsights
# Tarda ~1 minuto cada uno
```

### 7.3 Crear el entorno de Container Apps

El entorno es la infraestructura compartida donde viven los contenedores (red, logs, etc.).

```bash
az containerapp env create \
  --name env-demografica-ecuador \
  --resource-group rg-ecuador-demografica \
  --location eastus

# Tarda ~2-3 minutos
```

### 7.4 Desplegar el contenedor

```bash
az containerapp create \
  --name ecuador-demografica-api \
  --resource-group rg-ecuador-demografica \
  --environment env-demografica-ecuador \
  --image acrdemograficaecuador.azurecr.io/ecuador-api:1.0 \
  --registry-server acrdemograficaecuador.azurecr.io \
  --registry-username acrdemograficaecuador \
  --registry-password "TU_PASSWORD_DEL_ACR" \
  --target-port 8000 \
  --ingress external \
  --min-replicas 1 \
  --max-replicas 3 \
  --cpu 0.5 \
  --memory 1.0Gi \
  --env-vars DATA_DIR=/app/data

# Explicación de los parámetros:
# --target-port 8000   → puerto que expone el contenedor
# --ingress external   → accesible desde internet (no solo interno)
# --min-replicas 1     → siempre al menos 1 contenedor corriendo
# --max-replicas 3     → escala hasta 3 si hay mucho tráfico
# --cpu 0.5            → medio core de CPU
# --memory 1.0Gi       → 1 GB de RAM
```

### 7.5 Obtener la URL pública de la API

```bash
az containerapp show \
  --name ecuador-demografica-api \
  --resource-group rg-ecuador-demografica \
  --query "properties.configuration.ingress.fqdn" \
  --output tsv

# Retorna algo como:
# ecuador-demografica-api.kindplant-abc123.eastus.azurecontainerapps.io
```

Tu API está ahora disponible públicamente en:
```
https://XXXXXXXXX.eastus.azurecontainerapps.io/docs
```

---

## PARTE 8 — Verificar el despliegue

### 8.1 Probar desde el navegador

Ve a: `https://TU_URL.azurecontainerapps.io/docs`

Debes ver el Swagger UI con los 8 endpoints.

### 8.2 Probar desde la terminal (curl)

```bash
# Reemplaza TU_URL con tu URL real

# Health check
curl https://TU_URL.azurecontainerapps.io/

# Lista de provincias
curl https://TU_URL.azurecontainerapps.io/provincias

# Pronóstico de Pichincha
curl "https://TU_URL.azurecontainerapps.io/pronostico/Pichincha" | python -m json.tool

# Ranking completo
curl "https://TU_URL.azurecontainerapps.io/ranking" | python -m json.tool

# Pronóstico filtrado: todas las provincias en 2030
curl "https://TU_URL.azurecontainerapps.io/pronostico?year=2030" | python -m json.tool
```

### 8.3 Ver logs en tiempo real

```bash
az containerapp logs show \
  --name ecuador-demografica-api \
  --resource-group rg-ecuador-demografica \
  --follow
```

---

## PARTE 9 — Actualizar la API (cuando hagas cambios)

Cuando modifiques el código o los datos, el proceso de actualización es:

```bash
# 1. Reconstruir la imagen con nueva versión
docker build -t ecuador-api:1.1 .

# 2. Etiquetar y subir al ACR
docker tag ecuador-api:1.1 acrdemograficaecuador.azurecr.io/ecuador-api:1.1
docker push acrdemograficaecuador.azurecr.io/ecuador-api:1.1

# 3. Actualizar el contenedor en Azure (zero-downtime: no interrumpe el servicio)
az containerapp update \
  --name ecuador-demografica-api \
  --resource-group rg-ecuador-demografica \
  --image acrdemograficaecuador.azurecr.io/ecuador-api:1.1
```

---

## Resumen de comandos — cheat sheet

```bash
# ── LOCAL ────────────────────────────────────────────────────
# Correr API sin Docker (desarrollo)
uvicorn app.main:app --reload --port 8000

# Correr tests
pytest tests/test_api.py -v

# Construir imagen
docker build -t ecuador-api:1.0 .

# Correr contenedor local
docker compose up --build

# ── AZURE — una sola vez ─────────────────────────────────────
az login
az group create --name rg-ecuador-demografica --location eastus
az acr create --resource-group rg-ecuador-demografica --name acrdemograficaecuador --sku Basic --admin-enabled true
az containerapp env create --name env-demografica-ecuador --resource-group rg-ecuador-demografica --location eastus

# ── AZURE — cada despliegue ──────────────────────────────────
az acr login --name acrdemograficaecuador
docker tag ecuador-api:VERSION acrdemograficaecuador.azurecr.io/ecuador-api:VERSION
docker push acrdemograficaecuador.azurecr.io/ecuador-api:VERSION
az containerapp update --name ecuador-demografica-api --resource-group rg-ecuador-demografica --image acrdemograficaecuador.azurecr.io/ecuador-api:VERSION

# ── MONITOREO ────────────────────────────────────────────────
az containerapp logs show --name ecuador-demografica-api --resource-group rg-ecuador-demografica --follow
az containerapp show --name ecuador-demografica-api --resource-group rg-ecuador-demografica --query "properties.configuration.ingress.fqdn" --output tsv
```

---

## Costos estimados en Azure

| Recurso | Plan | Costo estimado |
|---|---|---|
| Container Registry (Basic) | Almacenamiento imagen ~300MB | ~$0.17/día |
| Container Apps | 0.5 vCPU + 1GB RAM, 1 réplica permanente | ~$0.40/día |
| Salida de red | Primeros 5 GB/mes gratis | $0 (uso normal) |
| **Total mensual** | | **~$17/mes** |

> Para reducir costos: `--min-replicas 0` (la app hiberna cuando no hay tráfico, arranque en ~3s).

---

## Endpoints disponibles en producción

| Método | Endpoint | Descripción |
|---|---|---|
| GET | `/` | Health check — estado de la API |
| GET | `/docs` | Swagger UI — documentación interactiva |
| GET | `/provincias` | Lista de las 24 provincias |
| GET | `/pronostico/{provincia}` | Serie 2023-2035 de una provincia |
| GET | `/pronostico?year=&provincia=` | Pronóstico con filtros opcionales |
| GET | `/tasas-intercensales` | Comparativa intercensal 24 provincias |
| GET | `/perfil/{provincia}` | 18 features CPV 2022 de una provincia |
| GET | `/ranking?top=` | Ranking por tasa de crecimiento ML |
| GET | `/nacional` | Agregado nacional 2023-2035 |

# Guía de Despliegue a Producción (GitHub Pages y Vercel)

Este proyecto funciona como un **CMS Headless con generador estático**. Antes de subirlo a internet, es útil entender las 2 partes que lo componen:

1. **El sitio público (HTML estático):** Es lo que ven tus lectores (tus artículos publicados). Se genera automáticamente en `dist_static/` y **sí se puede subir gratis a GitHub Pages o Vercel**.
2. **El panel CMS y las 3 APIs (FastAPI + React):** Es donde tú escribes los posts y ves las métricas (`api_cms`, `api_build`, `api_metrics` y `frontend/`). Para usar el panel desde internet (y no solo en tu computadora), necesitas subir el backend a un servicio como **Render**, **Railway** o **Fly.io**, y el frontend a **Vercel**.

---

## Opción 1: Publicar tu blog estático en GitHub Pages (Gratis)

Sigue estos 4 pasos en orden:

### Paso 1: Crea un repositorio en GitHub
1. Entra a [github.com/new](https://github.com/new).
2. Ponle un nombre (ejemplo: `mi-blog`) y déjalo **Público**.
3. No marques README ni nada adicional; haz clic en **Create repository**.
4. Anota tu usuario y el nombre del repo con este formato: `tu-usuario/mi-blog`.

### Paso 2: Crea un Token de acceso (PAT) en GitHub
1. Ve a [github.com/settings/tokens?type=beta](https://github.com/settings/tokens?type=beta) (**Fine-grained tokens**).
2. Haz clic en **Generate new token**.
3. Dale un nombre (ej. `CMS Deploy`) y elige expiración (ej. 90 días).
4. En **Repository access**, selecciona **Only select repositories** y elige `mi-blog`.
5. En **Permissions → Repository permissions**, busca **Contents** y cámbialo a **Read and write**.
6. Haz clic en **Generate token** y **copia el token** (empieza por `github_pat_...` o `ghp_...`).

### Paso 3: Configura el CMS
1. Inicia el proyecto en tu computadora (`./start_dev.sh`) y abre `http://localhost:5173`.
2. Inicia sesión (`admin@test.com` / `Test1234!`).
3. Ve a **Integrations (APIs & Ads)** en el menú izquierdo:
   - Pega tu token en **GitHub Personal Access Token**.
   - Haz clic en **Guardar integraciones**.
4. Ve a **Hosting & Deploy** en el menú izquierdo:
   - En **Proveedor**, selecciona **GitHub Pages**.
   - En **Repositorio GitHub**, escribe `tu-usuario/mi-blog`.
   - En **Rama de despliegue**, deja `gh-pages`.
   - Haz clic en **Guardar configuración**.

### Paso 4: Despliega y activa GitHub Pages
1. Haz clic en el botón azul **Deploy Manual** arriba a la derecha (o publica un post desde el editor).
2. Esto subirá automáticamente los archivos HTML a la rama `gh-pages` de tu repositorio.
3. En GitHub, entra a tu repositorio `mi-blog` → **Settings** → **Pages**:
   - En **Build and deployment → Source**, elige **Deploy from a branch**.
   - En **Branch**, selecciona **`gh-pages`** y carpeta **`/ (root)`**, luego haz clic en **Save**.
4. Espera 1 minuto y abre: `https://tu-usuario.github.io/mi-blog/`

---

## Opción 2: Publicar en Vercel

### A. Para publicar el Sitio Estático mediante Deploy Hook
1. Crea una cuenta en [vercel.com](https://vercel.com) y crea un proyecto nuevo conectado a tu repositorio.
2. En tu proyecto de Vercel ve a **Settings → Git → Deploy Hooks**.
3. Crea un hook (ej. nombre `cms-rebuild`, rama `main`) y copia la URL que te da (empieza por `https://api.vercel.com/v1/integrations/deploy/...`).
4. (Opcional) Si quieres guardar tu API Token, créalo en [vercel.com/account/tokens](https://vercel.com/account/tokens) y pégalo en **Integrations → Vercel API Token**.
5. Ve a **Hosting & Deploy** en el CMS:
   - Selecciona proveedor **Vercel**.
   - Pega la URL en **Webhook URL de Rebuild**.
   - Haz clic en **Guardar configuración** y luego en **Deploy Manual**.

### B. Para subir el Panel CMS (Frontend React) a Vercel
1. En Vercel, importa este mismo repositorio.
2. En **Root Directory**, selecciona `frontend`.
3. En **Framework Preset**, elige **Vite**.
4. Agrega estas variables de entorno en Vercel apuntando a tus APIs desplegadas:
   - `VITE_CMS_API_URL=https://tu-api-cms.onrender.com`
   - `VITE_BUILD_API_URL=https://tu-api-build.onrender.com`
   - `VITE_METRICS_API_URL=https://tu-api-metrics.onrender.com`
5. Haz clic en **Deploy**.

---

## Cómo subir las 3 APIs del Backend (Render / Railway)

Si quieres que el panel CMS funcione desde cualquier lugar (no solo `localhost`), despliega las 3 APIs Python en [Render.com](https://render.com) o [Railway.app](https://railway.app) creando 3 servicios web con `requirements.txt`:

- **Servicio 1 (`api_cms`):** `uvicorn api_cms.main:app --host 0.0.0.0 --port $PORT`
- **Servicio 2 (`api_build`):** `uvicorn api_build.main:app --host 0.0.0.0 --port $PORT`
- **Servicio 3 (`api_metrics`):** `uvicorn api_metrics.main:app --host 0.0.0.0 --port $PORT`

Recuerda configurar en los 3 servicios la variable de entorno `CORS_ORIGINS` con la URL de tu frontend en Vercel (ej. `https://mi-cms.vercel.app`) y `SECRET_KEY` con una clave segura.

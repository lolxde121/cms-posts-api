# CMS Posts API

API REST construida con **FastAPI** para gestionar un CMS con Posts, Autores y Categorías. Diseñada para ser consumida por un generador de sitios estáticos.

---

## 1. Requisitos

- **Python 3.11 o superior** (el proyecto usa Python 3.14)
- Nada más. No necesitas Docker, bases de datos externas ni servicios adicionales.

---

## 2. Instalación y arranque

### En Mac / Linux

```bash
# 1. Entra a la carpeta del proyecto
cd cms-posts-api

# 2. Crea el entorno virtual
python3 -m venv .venv

# 3. Actívalo
source .venv/bin/activate

# 4. Instala las dependencias
pip install -r requirements.txt

# 5. Copia el archivo de configuración
cp .env.example .env

# 6. Carga datos de ejemplo (opcional pero recomendado)
python seed.py

# 7. Arranca la API
uvicorn app.main:app --reload
```

### En Windows (PowerShell)

```powershell
# 1. Entra a la carpeta del proyecto
cd cms-posts-api

# 2. Crea el entorno virtual
python -m venv .venv

# 3. Actívalo
.venv\Scripts\Activate.ps1

# 4. Instala las dependencias
pip install -r requirements.txt

# 5. Copia el archivo de configuración
copy .env.example .env

# 6. Carga datos de ejemplo (opcional pero recomendado)
python seed.py

# 7. Arranca la API
uvicorn app.main:app --reload
```

La API estará disponible en: **http://localhost:8000**

---

## 3. Usuarios de prueba

Al arrancar, la API crea automáticamente dos usuarios:

| Email | Contraseña | Rol | Permisos |
|-------|-----------|-----|---------|
| `admin@test.com` | `Test1234!` | ADMIN | Todo |
| `editor@test.com` | `Test1234!` | EDITOR | Crear/editar posts, autores y categorías (no puede eliminar autores ni categorías) |

### Cómo hacer login

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@test.com", "password": "Test1234!"}'
```

Respuesta:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer"
}
```

Guarda el `access_token` y úsalo en los endpoints protegidos con el header:
```
Authorization: Bearer TU_TOKEN_AQUI
```

---

## 4. Cómo probar la API

### Opción A: Swagger UI (interfaz visual en el navegador)

1. Arranca la API (`uvicorn app.main:app --reload`)
2. Abre **http://localhost:8000/docs** en tu navegador
3. Haz clic en el botón verde **"Authorize"** 🔒
4. Primero ejecuta `POST /api/v1/auth/login` para obtener tu token
5. Copia el token, pégalo en el campo "bearerAuth" de Authorize, y haz clic en "Authorize"
6. Ahora puedes probar cualquier endpoint directamente desde el navegador

### Opción B: Archivo api.http (VS Code con extensión REST Client)

1. Instala la extensión **REST Client** (`humao.rest-client`) en VS Code
2. Abre el archivo `tests/api.http`
3. Primero ejecuta las peticiones de **login** (haz clic en "Send Request")
4. El token se guarda automáticamente en la variable `@adminToken`
5. Ejecuta cualquier otra petición del archivo

---

## 5. Tabla de los 24 endpoints

### Autenticación
| Método | Ruta | Descripción |
|--------|------|-------------|
| POST | `/api/v1/auth/login` | Login → devuelve JWT |

### Autores
| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| POST | `/api/v1/admin/authors` | Admin/Editor | Crear autor |
| PUT | `/api/v1/admin/authors/{id}` | Admin/Editor | Actualizar autor |
| DELETE | `/api/v1/admin/authors/{id}` | **Solo Admin** | Eliminar autor |
| GET | `/api/v1/admin/authors/{id}` | Admin/Editor | Ver autor (con email) |
| GET | `/api/v1/admin/authors` | Admin/Editor | Listar autores (con email, paginado) |
| GET | `/api/v1/authors` | Público | Listar autores (sin email) |
| GET | `/api/v1/authors/{id}` | Público | Ver autor (sin email) |

### Categorías
| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| POST | `/api/v1/admin/categories` | Admin/Editor | Crear categoría |
| PUT | `/api/v1/admin/categories/{id}` | Admin/Editor | Actualizar nombre (slug inmutable) |
| DELETE | `/api/v1/admin/categories/{id}` | **Solo Admin** | Eliminar categoría |
| GET | `/api/v1/admin/categories/{id}` | Admin/Editor | Ver categoría |
| GET | `/api/v1/admin/categories` | Admin/Editor | Listar categorías (paginado) |
| GET | `/api/v1/categories` | Público | Listar categorías |
| GET | `/api/v1/categories/{slug}` | Público | Ver categoría por slug |

### Posts
| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| POST | `/api/v1/admin/posts` | Admin/Editor | Crear post (estado: BORRADOR) |
| PUT | `/api/v1/admin/posts/{id}` | Admin/Editor | Editar título, cuerpo, autor, categoría |
| POST | `/api/v1/admin/posts/{id}/publish` | Admin/Editor | BORRADOR → PUBLICADO |
| POST | `/api/v1/admin/posts/{id}/unpublish` | Admin/Editor | PUBLICADO → BORRADOR |
| POST | `/api/v1/admin/posts/{id}/archive` | Admin/Editor | PUBLICADO → ARCHIVADO (terminal) |
| DELETE | `/api/v1/admin/posts/{id}` | Admin/Editor | Eliminar (solo borradores sin historial) |
| GET | `/api/v1/admin/posts` | Admin/Editor | Listar todos los estados (paginado, filtrable) |
| GET | `/api/v1/admin/posts/{id}` | Admin/Editor | Ver post completo |
| GET | `/api/v1/posts` | Público | Listar posts PUBLICADOS |
| GET | `/api/v1/posts/{slug}` | Público | Ver post publicado por slug |

---

## 6. Cómo conectar el webhook de rebuild

Cuando publicas, despublicas o archivas un post, la API puede avisar automáticamente a tu generador de sitios estáticos para que regenere el sitio.

### Configuración

Edita tu archivo `.env`:

```env
REBUILD_WEBHOOK_URL=https://tu-servicio.com/tu-webhook
```

### Ejemplos por plataforma

**Netlify:**
```env
REBUILD_WEBHOOK_URL=https://api.netlify.com/build_hooks/TU_HOOK_ID
```
Crea el hook en: Netlify → Site → Build & deploy → Build hooks

**Vercel:**
```env
REBUILD_WEBHOOK_URL=https://api.vercel.com/v1/integrations/deploy/TU_DEPLOY_HOOK_URL
```
Crea el hook en: Vercel → Project → Settings → Git → Deploy Hooks

**GitHub Actions:**
```env
REBUILD_WEBHOOK_URL=https://api.github.com/repos/TU_USUARIO/TU_REPO/dispatches
```
Necesitarías agregar el header `Authorization` en el código (ajusta `rebuild.py`).

Si la variable está vacía, la API simplemente imprime en consola `Rebuild disparado (sin URL configurada)` y no falla.

---

## 7. Qué hace cada carpeta y archivo

```
cms-posts-api/
│
├── app/                        ← Código principal de la API
│   ├── main.py                 ← Punto de entrada: configura la app, crea tablas al arrancar
│   ├── database.py             ← Conexión a SQLite y fábrica de sesiones
│   ├── models.py               ← Tablas de la BD (User, Author, Category, Post)
│   ├── schemas.py              ← Validación de datos de entrada y salida (Pydantic)
│   ├── auth.py                 ← Login, tokens JWT, hash de contraseñas, permisos
│   ├── errors.py               ← Formato de error unificado {"error": {"code": "..."}}
│   │
│   ├── routers/                ← Un archivo por grupo de endpoints
│   │   ├── auth.py             ← POST /api/v1/auth/login
│   │   ├── posts.py            ← 10 endpoints de posts
│   │   ├── authors.py          ← 7 endpoints de autores
│   │   └── categories.py       ← 7 endpoints de categorías
│   │
│   └── services/
│       └── rebuild.py          ← Envía el webhook de rebuild en segundo plano
│
├── tests/
│   ├── test_api.py             ← 28 pruebas automáticas con pytest
│   └── api.http                ← Peticiones de ejemplo para VS Code REST Client
│
├── seed.py                     ← Carga datos de ejemplo (categorías, autores, posts)
├── requirements.txt            ← Lista de dependencias Python
├── .env.example                ← Plantilla de variables de entorno
├── .env                        ← Tu configuración real (no subir a Git)
├── cms.db                      ← Base de datos SQLite (se crea al arrancar)
└── README.md                   ← Este archivo
```

---

## 8. Problemas comunes y soluciones

### ❌ "No module named 'bcrypt'" o similar

```bash
# Asegúrate de tener el entorno virtual activado
source .venv/bin/activate   # Mac/Linux
.venv\Scripts\Activate.ps1  # Windows

# Vuelve a instalar dependencias
pip install -r requirements.txt
```

### ❌ La API arranca pero no hay tablas (error "no such table")

El archivo `cms.db` puede estar corrupto o la app no terminó de iniciar. Bórralo y vuelve a arrancar:

```bash
rm cms.db
uvicorn app.main:app --reload
```

### ❌ "Address already in use" al arrancar

El puerto 8000 está en uso. Usa otro puerto:

```bash
uvicorn app.main:app --reload --port 8001
```

### ❌ Los tests fallan con errores de base de datos

Los tests usan su propia base de datos temporal (`test_temp.db`). Si quedó un archivo corrupto de una ejecución anterior:

```bash
rm test_temp.db
python -m pytest tests/test_api.py -v
```

### ❌ El token JWT expiró (error 401)

El token dura 8 horas. Simplemente vuelve a hacer login:

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@test.com", "password": "Test1234!"}'
```

### ❌ "SECRET_KEY not found" o tokens inválidos

Asegúrate de tener el archivo `.env` con la variable `SECRET_KEY`:

```bash
cp .env.example .env
```

### ❌ El webhook de rebuild no funciona

1. Verifica que `REBUILD_WEBHOOK_URL` en `.env` sea la URL correcta
2. El error del webhook **no interrumpe** la API, solo se registra en consola
3. Revisa los logs de la consola donde corre uvicorn para ver el mensaje de error

---

## 9. Ejecutar las pruebas

```bash
# Activa el entorno virtual primero
source .venv/bin/activate   # Mac/Linux

# Ejecuta todos los tests con salida detallada
python -m pytest tests/test_api.py -v -s
```

Deberías ver **28 tests pasando** ✅

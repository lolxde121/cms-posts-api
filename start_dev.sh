#!/usr/bin/env bash
# start_dev.sh — Levanta simultáneamente las 3 APIs FastAPI y el Frontend React/Vite
set -e

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$BASE_DIR"

# Cargar variables de entorno si existe .env
if [ -f ".env" ]; then
  set -a
  source ".env"
  set +a
fi

export SECRET_KEY="${SECRET_KEY:-dev-secret-key-cambiar-en-produccion}"

# Activar entorno virtual
if [ -d ".venv" ]; then
  source ".venv/bin/activate"
fi

# Inicializar BD si no existe
if [ ! -f "cms.db" ]; then
  echo "📦 Creando base de datos inicial con seed.py..."
  python seed.py
fi

cleanup() {
  echo ""
  echo "🛑 Deteniendo servicios..."
  kill $(jobs -p) 2>/dev/null || true
  exit 0
}
trap cleanup SIGINT SIGTERM

echo "🚀 Levantando microservicios:"
echo "   • API CMS:     http://localhost:8001/docs"
echo "   • API Build:   http://localhost:8002/docs"
echo "   • API Metrics: http://localhost:8003/docs"
echo "   • Frontend:    http://localhost:5173"
echo ""

uvicorn api_cms.main:app --host 0.0.0.0 --port 8001 --reload &
uvicorn api_build.main:app --host 0.0.0.0 --port 8002 --reload &
uvicorn api_metrics.main:app --host 0.0.0.0 --port 8003 --reload &

if [ -d "frontend/node_modules" ]; then
  (cd frontend && npm run dev) &
else
  echo "⚠️  frontend/node_modules no encontrado. Ejecuta 'cd frontend && npm install' cuando tengas conexión."
fi

wait

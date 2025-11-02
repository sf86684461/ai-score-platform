#!/usr/bin/env bash
# AI Score 一键启动脚本 (macOS/Linux)
set -e

BACKEND_PORT=${BACKEND_PORT:-5001}
FRONTEND_PORT=${FRONTEND_PORT:-5173}
BACKEND_URL="http://localhost:${BACKEND_PORT}"
FRONTEND_URL="http://localhost:${FRONTEND_PORT}"

log() { echo "[start.sh] $*"; }

kill_port() {
  local port="$1"
  local pids
  pids=$(lsof -ti TCP:"$port" || true)
  if [ -n "$pids" ]; then
    log "端口 $port 被占用，杀进程: $pids"
    kill -9 $pids || true
    sleep 1
  fi
}

ensure_python_venv() {
  # 优先用 Python 3.11
  if [ ! -d "venv311" ]; then
    if command -v python3.11 >/dev/null 2>&1; then
      log "创建 Python3.11 虚拟环境 venv311"
      python3.11 -m venv venv311
    else
      log "python3.11 未检测到，改用系统 python3 创建 venv311"
      python3 -m venv venv311
    fi
  else
    log "检测到 venv311，跳过创建"
  fi

  # 升级基础工具
  ./venv311/bin/pip install -U pip setuptools wheel >/dev/null
}

ensure_backend_deps() {
  # 仅安装缺失的关键后端依赖（最小集合，基于近期修复）
  local pkgs=(Flask Flask-SQLAlchemy Flask-Migrate Flask-JWT-Extended Flask-CORS Flask-Babel SQLAlchemy alembic python-dotenv requests marshmallow Pillow pytesseract PyMuPDF openai beautifulsoup4 lxml networkx numpy python-docx python-pptx PyYAML)
  for pkg in "${pkgs[@]}"; do
    if ! ./venv311/bin/pip show "$pkg" >/dev/null 2>&1; then
      log "安装缺失后端依赖: $pkg"
      ./venv311/bin/pip install "$pkg"
    fi
  done
}

ensure_frontend_deps() {
  if [ -d "frontend" ]; then
    if [ ! -d "frontend/node_modules" ]; then
      log "前端依赖未安装，执行 npm install"
      (cd frontend && npm install --no-fund --no-audit)
    else
      log "检测到 frontend/node_modules，跳过安装"
    fi
  fi
}

start_backend() {
  kill_port "$BACKEND_PORT"

  # 优先使用 .env 的 DATABASE_URL（若存在）
  local db_url="sqlite:///ai_score.db"
  if [ -f ".env" ]; then
    # 仅解析 DATABASE_URL 行
    local env_db
    env_db=$(grep -E '^DATABASE_URL=' .env | head -n1 | cut -d'=' -f2-)
    if [ -n "$env_db" ]; then
      db_url="$env_db"
      log "检测到 .env 定义的 DATABASE_URL，使用: $db_url"
    fi
  fi

  # 打印当前数据库来源提示
  if [[ "$db_url" == postgresql* ]]; then
    log "当前数据库: PostgreSQL ($db_url)"
  else
    log "当前数据库: SQLite ($db_url)"
  fi

  # 启动后端（SQLite 或 .env 配置）
  log "启动后端到 ${BACKEND_URL}"
  nohup env \
    DATABASE_URL="$db_url" \
    FLASK_ENV="development" \
    FLASK_DEBUG="1" \
    SECRET_KEY="dev_secret_key" \
    JWT_SECRET_KEY="dev_jwt_secret_key" \
    CORS_ORIGINS="http://localhost:${FRONTEND_PORT},http://127.0.0.1:${FRONTEND_PORT}" \
    CACHE_TYPE="simple" \
    PYTHONPATH="backend" \
    ./venv311/bin/python backend/app.py > backend_server.log 2>&1 &

  echo $! > backend.pid

  # 等待健康检查就绪（最多 30 秒，1 秒/次）
  local ok=0
  for i in $(seq 1 30); do
    if curl -fsS "${BACKEND_URL}/api/health" >/dev/null 2>&1; then
      ok=1; break
    fi
    sleep 1
  done
  if [ "$ok" -eq 1 ]; then
    log "后端健康检查通过: ${BACKEND_URL}/api/health"
  else
    log "后端健康检查未通过，输出日志片段："
    tail -n 120 backend_server.log || true
  fi
}

start_frontend() {
  kill_port "$FRONTEND_PORT"

  log "启动前端到 ${FRONTEND_URL}"
  (cd frontend && nohup npm run dev -- --host --port "${FRONTEND_PORT}" > ../frontend_server.log 2>&1 &)
  echo $! > frontend.pid

  # 等待前端端口就绪（最多 30 秒）
  local ok=0
  for i in $(seq 1 30); do
    if lsof -ti TCP:"${FRONTEND_PORT}" >/dev/null 2>&1; then
      ok=1; break
    fi
    sleep 1
  done
  if [ "$ok" -eq 1 ]; then
    log "前端监听正常: ${FRONTEND_URL}"
  else
    log "前端启动异常，输出日志片段："
    tail -n 120 frontend_server.log || true
  fi
}

open_browser() {
  log "打开浏览器: ${FRONTEND_URL}"
  if command -v open >/dev/null 2>&1; then
    open "${FRONTEND_URL}"
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "${FRONTEND_URL}"
  else
    log "未找到系统打开浏览器命令，请手动访问: ${FRONTEND_URL}"
  fi
}

print_info() {
  echo ""
  echo "================ 启动完成 ================"
  echo "前端演示地址: ${FRONTEND_URL}"
  echo "后端 API: ${BACKEND_URL}"
  echo "提示: 多租户请求请在 Header 添加 'X-Tenant-ID: default'"
  echo "演示账号: admin / admin123"
  echo "如遇登录问题，可运行: ./venv311/bin/python backend/init_admin.py"
  echo "=========================================="
}

main() {
  log "开始一键启动 (macOS/Linux)"
  ensure_python_venv
  ensure_backend_deps
  ensure_frontend_deps
  start_backend
  start_frontend
  open_browser
  print_info
}

main "$@"
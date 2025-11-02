@echo off
REM AI Score 一键启动脚本 (Windows)
setlocal enabledelayedexpansion

set BACKEND_PORT=%BACKEND_PORT%
if "%BACKEND_PORT%"=="" set BACKEND_PORT=5001
set FRONTEND_PORT=%FRONTEND_PORT%
if "%FRONTEND_PORT%"=="" set FRONTEND_PORT=5173

set BACKEND_URL=http://localhost:%BACKEND_PORT%
set FRONTEND_URL=http://localhost:%FRONTEND_PORT%

echo [start.bat] 开始一键启动 (Windows)

REM 检查并杀掉占用端口的进程
call :kill_port %BACKEND_PORT%
call :kill_port %FRONTEND_PORT%

REM 确保 Python 3.11 虚拟环境
if not exist "venv311\Scripts\python.exe" (
  where py >nul 2>nul
  if %errorlevel%==0 (
    echo [start.bat] 使用 py 创建 venv311
    py -3.11 -m venv venv311 2>nul || py -3 -m venv venv311
  ) else (
    echo [start.bat] 请安装 Python 或将其加入 PATH
    exit /b 1
  )
) else (
  echo [start.bat] 检测到 venv311，跳过创建
)

REM 升级 pip 基础工具
call venv311\Scripts\pip.exe install -U pip setuptools wheel >nul

REM 仅安装缺少的后端依赖（最小集合，基于近期修复）
for %%P in (Flask Flask-SQLAlchemy Flask-Migrate Flask-JWT-Extended Flask-CORS Flask-Babel SQLAlchemy alembic python-dotenv requests marshmallow Pillow pytesseract PyMuPDF openai beautifulsoup4 lxml networkx numpy python-pptx PyYAML) do (
  venv311\Scripts\pip.exe show %%P >nul 2>nul
  if errorlevel 1 (
    echo [start.bat] 安装缺失后端依赖: %%P
    call venv311\Scripts\pip.exe install %%P
  )
)

REM 前端依赖
if exist "frontend" (
  if not exist "frontend\node_modules" (
    echo [start.bat] 前端依赖未安装，执行 npm install
    pushd frontend
    call npm install --no-fund --no-audit
    popd
  ) else (
    echo [start.bat] 检测到 frontend\node_modules，跳过安装
  )
)

REM 启动后端（后台进程）
echo [start.bat] 启动后端到 %BACKEND_URL%
REM 优先使用 .env 中的 DATABASE_URL（如存在）
set DB_URL=sqlite:///ai_score.db
if exist ".env" (
  for /f "tokens=1,* delims==" %%A in ('findstr /B /C:"DATABASE_URL=" ".env"') do (
    set DB_URL=%%B
    echo [start.bat] 检测到 .env 定义的 DATABASE_URL，使用: !DB_URL!
  )
)
REM 打印当前数据库来源提示
set DB_PREFIX=!DB_URL:~0,11!
if /I "!DB_PREFIX!"=="postgresql" (
  echo [start.bat] 当前数据库: PostgreSQL (!DB_URL!)
) else (
  echo [start.bat] 当前数据库: SQLite (!DB_URL!)
)
start "" cmd /c "set DATABASE_URL=!DB_URL!&& set FLASK_ENV=development&& set FLASK_DEBUG=1&& set SECRET_KEY=dev_secret_key&& set JWT_SECRET_KEY=dev_jwt_secret_key&& set CORS_ORIGINS=http://localhost:%FRONTEND_PORT%,http://127.0.0.1:%FRONTEND_PORT%&& set CACHE_TYPE=simple&& set PYTHONPATH=backend&& venv311\Scripts\python.exe backend\app.py 1>>backend_server.log 2>&1"
REM 等待后端健康检查（最多 30 秒）
set /a tries=0
:wait_health
set /a tries+=1
curl -fsS "%BACKEND_URL%/api/health" >nul 2>nul
if %errorlevel%==0 (
  echo [start.bat] 后端健康检查通过: %BACKEND_URL%/api/health
) else (
  if %tries% GEQ 30 (
    echo [start.bat] 后端健康检查未通过，输出日志片段：
    powershell -Command "Get-Content -Tail 120 'backend_server.log'"
  ) else (
    timeout /t 1 >nul
    goto wait_health
  )
)

REM 启动前端（后台进程）
echo [start.bat] 启动前端到 %FRONTEND_URL%
start "" cmd /c "cd frontend && npm run dev -- --host --port %FRONTEND_PORT% 1>>..\\frontend_server.log 2>&1"
REM 等待前端端口就绪（最多 30 秒）
set /a ftries=0
:wait_frontend
set /a ftries+=1
REM 使用 curl 检查首页可达（Vite 会返回页面）
curl -fsS "%FRONTEND_URL%" >nul 2>nul
if %errorlevel%==0 (
  echo [start.bat] 前端监听正常: %FRONTEND_URL%
) else (
  if %ftries% GEQ 30 (
    echo [start.bat] 前端启动异常，输出日志片段：
    powershell -Command "Get-Content -Tail 120 'frontend_server.log'"
  ) else (
    timeout /t 1 >nul
    goto wait_frontend
  )
)

REM 打开浏览器
echo [start.bat] 打开浏览器: %FRONTEND_URL%
start "" %FRONTEND_URL%

echo.
echo ================== 启动完成 ==================
echo 前端演示地址: %FRONTEND_URL%
echo 后端 API: %BACKEND_URL%
echo 提示: 多租户请求请在 Header 添加 "X-Tenant-ID: default"
echo 演示账号: admin / admin123
echo 如遇登录问题，可在 venv311 下执行: python backend\init_admin.py
echo =============================================
exit /b 0

:kill_port
REM 使用 netstat 查找端口并杀死进程
set PORT=%1
for /f "tokens=5" %%p in ('netstat -ano ^| findstr :%PORT% ^| findstr LISTENING') do (
  echo [start.bat] 端口 %PORT% 被占用，杀进程 PID=%%p
  taskkill /PID %%p /F >nul 2>nul
)
exit /b 0
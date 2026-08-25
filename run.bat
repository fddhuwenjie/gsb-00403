@echo off
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion

REM ============================================================
REM 学生成绩管理系统 - Windows 一键运行脚本
REM 兼容 Windows 10/11 CMD 和 PowerShell
REM ============================================================

echo.
echo ╔══════════════════════════════════════════╗
echo ║   学生成绩管理系统 - 一键运行脚本       ║
echo ╚══════════════════════════════════════════╝
echo.

REM ---- 检测 Python ----
set PYTHON_CMD=
where python >nul 2>&1 && set PYTHON_CMD=python
if not defined PYTHON_CMD (
    where python3 >nul 2>&1 && set PYTHON_CMD=python3
)
if not defined PYTHON_CMD (
    where py >nul 2>&1 && set PYTHON_CMD=py
)

if not defined PYTHON_CMD (
    echo [WARN] 未检测到 Python，请先安装:
    echo   下载地址: https://www.python.org/downloads/
    echo   安装时请勾选 "Add Python to PATH"
    echo   或运行: winget install Python.Python.3.12
    echo.
    pause
    exit /b 1
)

for /f "tokens=*" %%i in ('%PYTHON_CMD% --version 2^>^&1') do set PYTHON_VER=%%i
echo [OK]   %PYTHON_VER% (命令: %PYTHON_CMD%)

REM ---- 检测 pip ----
%PYTHON_CMD% -m pip --version >nul 2>&1
if errorlevel 1 (
    echo [WARN] pip 未安装，正在安装...
    %PYTHON_CMD% -m ensurepip --upgrade
    if errorlevel 1 (
        echo [ERROR] pip 安装失败，请手动安装
        pause
        exit /b 1
    )
)
echo [OK]   pip 已就绪

REM ---- 获取脚本目录 ----
set SCRIPT_DIR=%~dp0

REM ---- 显示菜单 ----
echo.
echo ========================================
echo    学生成绩管理系统 - 启动菜单
echo ========================================
echo.
echo   1) 本地直接运行 (推荐首次使用)
echo   2) Docker 容器运行
echo   3) 仅安装依赖
echo   0) 退出
echo.
set /p CHOICE="请选择 [0-3]: "

if "%CHOICE%"=="1" goto :LOCAL_RUN
if "%CHOICE%"=="2" goto :DOCKER_RUN
if "%CHOICE%"=="3" goto :INSTALL_ONLY
if "%CHOICE%"=="0" goto :EXIT
echo [ERROR] 无效选项
pause
exit /b 1

:LOCAL_RUN
echo.
echo [INFO] 正在安装 Python 依赖...
%PYTHON_CMD% -m pip install -r "%SCRIPT_DIR%backend\requirements.txt" --quiet
if errorlevel 1 (
    %PYTHON_CMD% -m pip install -r "%SCRIPT_DIR%backend\requirements.txt"
)
echo [OK]   依赖安装完成
echo.
echo [INFO] 正在启动应用程序...
cd /d "%SCRIPT_DIR%backend"
%PYTHON_CMD% main.py
goto :EOF

:DOCKER_RUN
where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker 未安装，请先安装:
    echo   下载: https://www.docker.com/products/docker-desktop/
    pause
    exit /b 1
)
echo.
echo [INFO] 正在以 Docker 模式启动...
cd /d "%SCRIPT_DIR%"
docker compose up --build -d 2>nul || docker-compose up --build -d
echo.
echo [OK]   启动成功！请在浏览器中访问:
echo         http://localhost:8000
echo.
pause
goto :EOF

:INSTALL_ONLY
echo.
echo [INFO] 正在安装 Python 依赖...
%PYTHON_CMD% -m pip install -r "%SCRIPT_DIR%backend\requirements.txt"
echo [OK]   依赖安装完成！
echo.
pause
goto :EOF

:EXIT
echo [INFO] 已退出
exit /b 0

@echo off
setlocal EnableExtensions
chcp 65001 >nul
set "APP_DIR=%~dp0"
if "%APP_DIR:~-1%"=="\" set "APP_DIR=%APP_DIR:~0,-1%"
cd /d "%APP_DIR%"

echo.
echo ============================================
echo   ItemFY - servidor local Python + SQLite
echo ============================================
echo.

REM Detecta Python 3.10 ou superior.
set "PY_CMD="
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY_CMD=py -3"
)
if "%PY_CMD%"=="" (
    where python >nul 2>nul
    if not errorlevel 1 (
        python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
        if not errorlevel 1 set "PY_CMD=python"
    )
)
if "%PY_CMD%"=="" (
    echo [ERRO] Python 3.10 ou superior nao foi encontrado.
    echo Instale em https://www.python.org/downloads/windows/
    echo Na instalacao, marque Add python.exe to PATH.
    echo.
    pause
    exit /b 1
)

REM Cria ambiente virtual local.
if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Criando ambiente virtual...
    %PY_CMD% -m venv .venv
    if errorlevel 1 goto :venv_error
)
set "VENV_PY=%APP_DIR%\.venv\Scripts\python.exe"

REM SQLite ja faz parte do Python. Instala Flask, bcrypt e cryptography.
"%VENV_PY%" -c "import flask, bcrypt, cryptography, sqlite3" >nul 2>nul
if errorlevel 1 (
    echo [2/4] Instalando dependencias Python...
    "%VENV_PY%" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 goto :pip_error
) else (
    echo [2/4] Dependencias Python ja instaladas.
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo Arquivo .env criado com a configuracao SQLite padrao.
)

REM Escolhe uma porta local livre.
for /f %%P in ('powershell -NoProfile -Command "$l = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0); $l.Start(); $p = $l.LocalEndpoint.Port; $l.Stop(); Write-Output $p"') do set "PORT=%%P"
if "%PORT%"=="" set "PORT=8000"
set "ITEMFY_PORT=%PORT%"

echo [3/4] Preparando SQLite e garantindo as tres contas de acesso...
"%VENV_PY%" check_database.py
if errorlevel 1 goto :database_error

echo.
echo [4/4] Iniciando ItemFY em http://127.0.0.1:%PORT%
echo O banco SQLite fica salvo em instance\itemfy.sqlite3. Itens e pedidos criados manualmente serao preservados.
echo Para encerrar, feche a janela do servidor ou pressione Ctrl+C nela.
echo.
start "ItemFY - servidor Python" /D "%APP_DIR%" "%VENV_PY%" app.py
timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:%PORT%"
echo.
echo CONTAS PARA ACESSO:
echo Usuario:     usuario@itemfy.test  / ItemFY@2026
echo Empresa:     empresa@itemfy.test  / ItemFY@2026
echo Entregador:  entregador@itemfy.test / ItemFY@2026
echo.
echo O navegador foi aberto. Esta janela pode ser fechada.
echo.
pause
exit /b 0

:venv_error
echo.
echo [ERRO] Nao foi possivel criar o ambiente virtual Python.
echo Confira se a instalacao do Python inclui o modulo venv.
echo.
pause
exit /b 1

:pip_error
echo.
echo [ERRO] Nao foi possivel instalar as dependencias.
echo Verifique a conexao com a internet ou as restricoes de rede.
echo.
pause
exit /b 1

:database_error
echo.
echo [ERRO] Nao foi possivel criar ou validar o banco SQLite.
echo Confira as permissoes de escrita na pasta do ItemFY e o itemfy.log.
echo.
pause
exit /b 1

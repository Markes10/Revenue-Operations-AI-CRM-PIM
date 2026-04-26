@echo off
setlocal EnableDelayedExpansion

cd /d "%~dp0"

echo Checking Docker installation...
docker --version >nul 2>&1
if errorlevel 1 (
    echo Docker CLI was not found. Please install Docker Desktop and try again.
    pause
    exit /b 1
)

echo Checking Docker daemon...
docker info >nul 2>&1
if errorlevel 1 (
    echo Docker is installed but the daemon is not running.
    echo Trying to start Docker Desktop...

    if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
        start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
    ) else if exist "%LocalAppData%\Programs\Docker\Docker\Docker Desktop.exe" (
        start "" "%LocalAppData%\Programs\Docker\Docker\Docker Desktop.exe"
    ) else (
        echo Docker Desktop executable was not found automatically.
        echo Please start Docker Desktop manually, then run this file again.
        pause
        exit /b 1
    )

    echo Waiting for Docker to become ready...
    set /a attempts=0

    :wait_for_docker
    timeout /t 5 /nobreak >nul
    docker info >nul 2>&1
    if not errorlevel 1 goto docker_ready

    set /a attempts+=1
    if !attempts! GEQ 24 (
        echo Docker did not become ready within 2 minutes.
        echo Please confirm Docker Desktop finished starting, then rerun this file.
        pause
        exit /b 1
    )

    goto wait_for_docker
)

:docker_ready
echo Building and starting the project...
docker compose up --build -d
if errorlevel 1 (
    echo The project failed to start.
    pause
    exit /b 1
)

echo.
echo The full stack is starting successfully.
echo Frontend:      http://localhost:3000
echo Backend docs:  http://localhost:8000/docs
echo Health check:  http://localhost:8000/api/health
echo.
echo To stop the project later, run:
echo docker compose down
echo.

start "" http://localhost:3000
exit /b 0

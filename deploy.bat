
@echo off
chcp 65001 > nul
setlocal

cd /d "%~dp0"

title Modal Chat Deployment

echo ==========================================
echo Modal Chat Deployment
echo ==========================================
echo.

where python >nul 2>&1

if errorlevel 1 (
    echo Python이 설치되어 있지 않습니다.
    pause
    exit /b 1
)

echo 의존성을 설치하는 중입니다.

python -m pip install -r requirements.txt

if errorlevel 1 (
    echo 의존성 설치에 실패했습니다.
    pause
    exit /b 1
)

echo.

python deploy_local.py

if errorlevel 1 (
    echo.
    echo 배포에 실패했습니다.
    pause
    exit /b 1
)

echo.
echo 배포가 완료되었습니다.

pause
endlocal

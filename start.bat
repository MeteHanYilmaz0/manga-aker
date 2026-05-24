@echo off
title FrameFlow Baslatici
echo =======================================
echo FrameFlow Baslatiliyor...
echo =======================================

echo.
echo [1/2] Backend API Baslatiliyor (Port: 8000)...
start "FrameFlow Backend" cmd /k "cd /d %~dp0backend && call venv\Scripts\activate.bat && uvicorn main:app --port 8000"

echo [2/2] Frontend Baslatiliyor (Port: 3000)...
start "FrameFlow Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo =======================================
echo Her iki servis de baslatildi! Acmak icin:
echo Frontend UI : http://localhost:3000
echo Backend API : http://localhost:8000/docs
echo =======================================
echo.
echo Kapatmak icin acilan iki siyah ekrani (cmd) carpidan kapatabilirsiniz.
pause

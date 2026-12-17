@echo off
chcp 65001 >nul
title Data ^& AI Knowledge Hub

cd /d "%~dp0"

echo ==================================================
echo   DATA ^& AI KNOWLEDGE HUB - KHOI CHAY TU DONG
echo ==================================================
echo.

:: Tim uv trong PATH hoac cac thu muc cai dat pho bien tren Windows
set "UV_CMD="
where uv >nul 2>nul && set "UV_CMD=uv"

if not defined UV_CMD if exist "%USERPROFILE%\.local\bin\uv.exe" (
    set "UV_CMD=%USERPROFILE%\.local\bin\uv.exe"
)

if not defined UV_CMD (
    for /f "delims=" %%I in ('dir /b /s "%LOCALAPPDATA%\Microsoft\WinGet\Packages\uv.exe" 2^>nul') do (
        set "UV_CMD=%%I"
    )
)

:: Neu may chua co uv -> tu dong tai va cai dat uv (khong can cai san Python)
if not defined UV_CMD (
    echo [1/2] May chua co uv - dang tu dong cai dat uv...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    if exist "%USERPROFILE%\.local\bin\uv.exe" (
        set "UV_CMD=%USERPROFILE%\.local\bin\uv.exe"
    ) else (
        set "UV_CMD=uv"
    )
)

echo [2/2] Dang khoi dong Data ^& AI Knowledge Hub...
echo (Lan dau chay se tu dong tai thu vien va du lieu moi nhat, vui long doi 1-2 phut)
echo.

"%UV_CMD%" run python run.py
if errorlevel 1 (
    echo.
    echo [LOI] Khong the khoi dong chuong trinh. Hay kiem tra ket noi mang hoac thu lai.
    pause
)

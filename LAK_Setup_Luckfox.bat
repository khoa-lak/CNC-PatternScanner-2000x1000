@echo off
chcp 65001 >nul
title LAK Studio - Tro Ly Cai Dat Bo Luckfox RV1106 Cho Nguoi Moi

:: Tu dong xin quyen Administrator de tu dat IP 172.32.0.70 cho card mang USB RNDIS (Ethernet 3)
net session >nul 2>&1
if %errorLevel% neq 0 (
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0embedded_boards\setup_luckfox_wizard.ps1"
pause

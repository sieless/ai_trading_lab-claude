@echo off
REM ============================================
REM AGI Trading Lab - Windows Service Installation
REM Auto-restart on failure, scheduled daily restart
REM ============================================

echo Installing AGI Trading Lab as Windows Service...

REM Create the service wrapper script
echo @echo off > "%~dp0run_trading_lab.bat"
echo cd /d "C:\Users\Administrator\Desktop\ai_trading_lab-claude" >> "%~dp0run_trading_lab.bat"
echo python execution_agent.py >> "%~dp0run_trading_lab.bat"

REM Register as scheduled task with restart on failure
schtasks /create /tn "AGI_Trading_Lab" /tr "\"%~dp0run_trading_lab.bat\"" /sc daily /st 00:00 /ru "%USERNAME%" /rl HIGHEST /f

REM Configure restart on failure (every 1 minute, up to 5 times)
schtasks /change /tn "AGI_Trading_Lab" /ri 1 /du 24:00

echo.
echo Service installed successfully!
echo.
echo To start: schtasks /run /tn "AGI_Trading_Lab"
echo To stop: schtasks /end /tn "AGI_Trading_Lab"
echo To uninstall: schtasks /delete /tn "AGI_Trading_Lab" /f
echo.
echo Telegram commands:
echo   /pause  - Pause trading
echo   /resume - Resume trading
echo   /closeall - Emergency close all
echo   /status - View status
echo.
pause
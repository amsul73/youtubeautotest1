@echo off
REM Basic Finance Note: make + review + upload one Short per day (run from Windows Task Scheduler)
chcp 65001 >nul
cd /d "%~dp0"
REM Claude Code native install location (works even if PATH was not updated)
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
if not exist logs mkdir logs
echo ===== %date% %time% =====>> logs\daily.log
claude -p "Run steps 1-7 of the daily upload procedure in CLAUDE.md from start to finish. If you are unsure or anything fails, do not prepare the upload: stop and write the reason in logs/upload_log.md. Reply in Korean." --permission-mode acceptEdits >> logs\daily.log 2>&1
echo.>> logs\daily.log

@echo off
title Churn scoring server (leave this window open)
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (python score_server.py) else (py score_server.py)
pause

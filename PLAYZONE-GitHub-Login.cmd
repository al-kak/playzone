@echo off
title PLAYZONE - GitHub login
echo.
echo   A one-time code will appear below and your browser will open.
echo   Paste the code at https://github.com/login/device and click Authorize.
echo.
"C:\Users\DELL\AppData\Local\pztools\gh\bin\gh.exe" auth login --hostname github.com --git-protocol https --web
echo.
echo   When you see "Logged in as ...", close this window and tell the agent "done".
pause

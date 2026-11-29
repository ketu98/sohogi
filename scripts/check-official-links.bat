@echo off
cd /d %~dp0\..
python scripts\check_official_links.py %*
pause

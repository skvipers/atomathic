@echo off
setlocal
cd /d "%~dp0"
if not defined ATOMATHIC_PORT set "ATOMATHIC_PORT=8765"
python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['ATOMATHIC_PORT']+'/api/runs', timeout=2).close()" 2>nul
if not errorlevel 1 (
    start "" "http://127.0.0.1:%ATOMATHIC_PORT%/"
    exit /b
)
python -c "import os, runpy, threading, webbrowser; threading.Timer(1, webbrowser.open, args=['http://127.0.0.1:'+os.environ['ATOMATHIC_PORT']+'/']).start(); runpy.run_module('lab', run_name='__main__')"
if errorlevel 1 pause

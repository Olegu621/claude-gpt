@echo off
setlocal
set "ROOT=%USERPROFILE%\.config\litellm"
start "" "%ROOT%\.venv\Scripts\pythonw.exe" -I "%ROOT%\chat.py"

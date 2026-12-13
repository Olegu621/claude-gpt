@echo off
setlocal
set "PY=%USERPROFILE%\.config\litellm\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -I "%USERPROFILE%\.config\litellm\chatgpt\auth_rotator.py" --next %*
exit /b %ERRORLEVEL%

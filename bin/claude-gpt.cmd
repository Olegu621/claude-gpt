@echo off
setlocal
set "ROOT=%USERPROFILE%\.config\litellm"
set "PROFILE=%USERPROFILE%\.claude\settings.gpt.json"
if not exist "%ROOT%\chatgpt\auth.json" goto login
"%ROOT%\.venv\Scripts\python.exe" -I "%ROOT%\ensure_proxy.py"
if errorlevel 1 exit /b 1
if not "%~1"=="--version" if not "%~1"=="--help" if not "%~1"=="-p" "%ROOT%\.venv\Scripts\python.exe" -I "%ROOT%\image_paste.py"
if exist "%ROOT%\aot\claude.aot.exe" goto aot
where clawgod >nul 2>nul
if errorlevel 1 goto vanilla
clawgod --add-dir "%ROOT%\gpt-commands" --settings "%PROFILE%" %*
exit /b %ERRORLEVEL%
:vanilla
claude --add-dir "%ROOT%\gpt-commands" --settings "%PROFILE%" %*
exit /b %ERRORLEVEL%
:aot
"%ROOT%\aot\claude.aot.exe" --add-dir "%ROOT%\gpt-commands" --settings "%PROFILE%" %*
exit /b %ERRORLEVEL%
:login
echo Complete the first login, then run claude-gpt again.
"%~dp0claude-gpt-login.cmd"

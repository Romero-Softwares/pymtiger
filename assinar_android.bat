@echo off
setlocal
pushd "%~dp0" || exit /b 1
".venv\Scripts\python.exe" -m tools.assinar_android %*
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" echo Falha na assinatura ou na verificacao.
if "%~1"=="" pause
exit /b %rc%

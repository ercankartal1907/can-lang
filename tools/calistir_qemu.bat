@echo off
setlocal DisableDelayedExpansion
if not exist "%~dp0..\dist\CAN_OS_Baslat.bat" (
  echo Once proje klasorunde python tools\surum.py komutunu calistirin.
  exit /b 1
)
call "%~dp0..\dist\CAN_OS_Baslat.bat" %*

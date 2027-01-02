@echo off
rem CAN OS'u QEMU ile açar. Kullanim: tools\calistir_qemu.bat [canos_X.img] [disk.img]
set IMG=%1
if "%IMG%"=="" for %%f in (canos_*.img) do set IMG=%%f
set DISK=%2
if "%DISK%"=="" set DISK=disk_bos.img
"C:\Program Files\qemu\qemu-system-i386.exe" -fda %IMG% -hda %DISK%

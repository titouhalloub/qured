@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvarsall.bat" x64
set PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1
C:\Users\pc\.cargo\bin\cargo build --release
copy /Y target\release\sft_core.dll sft_core.pyd
pause
@echo off
setlocal
rem Build the server in Release with CMake preset (requires VS + VCPKG_ROOT).
set "ROOT=%~dp0..\.."
if "%VCPKG_ROOT%"=="" (
  echo [ERROR] VCPKG_ROOT is not set. Install vcpkg and set VCPKG_ROOT first.
  exit /b 1
)
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" (
  echo [ERROR] vswhere.exe not found. Install Visual Studio with C++ tools.
  exit /b 1
)
for /f "usebackq tokens=*" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSINSTALL=%%i"
if not defined VSINSTALL (
  echo [ERROR] Visual Studio C++ toolchain not found.
  exit /b 1
)
call "%VSINSTALL%\VC\Auxiliary\Build\vcvars64.bat" >nul
pushd "%ROOT%\server"
cmake --preset release --fresh || goto :fail
cmake --build build\Windows --config Release || goto :fail
popd
echo [OK] Build finished.
exit /b 0
:fail
popd
echo [ERROR] Build failed.
exit /b 1

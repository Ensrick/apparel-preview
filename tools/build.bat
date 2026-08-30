@echo off
setlocal EnableExtensions
call :main > "%~dp0build.log" 2>&1
exit /b %errorlevel%

:main
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" goto :fail
for /f "usebackq tokens=*" %%I in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSROOT=%%I"
if not defined VSROOT goto :fail
call "%VSROOT%\VC\Auxiliary\Build\vcvars64.bat"
if errorlevel 1 goto :fail
if not defined APPAREL_VCPKG_ROOT set "APPAREL_VCPKG_ROOT=%USERPROFILE%\source\repos\vcpkg"
set "VCPKG_ROOT=%APPAREL_VCPKG_ROOT%"
if not exist "%VCPKG_ROOT%\scripts\buildsystems\vcpkg.cmake" goto :fail
set "NINJA=%VSROOT%\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja\ninja.exe"
set "CM=%VSROOT%\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"
if not exist "%NINJA%" goto :fail
if not exist "%CM%" goto :fail
set "PATH=%VSROOT%\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja;%PATH%"
if not defined CMAKE_BUILD_PARALLEL_LEVEL set "CMAKE_BUILD_PARALLEL_LEVEL=3"
if not defined VCPKG_MAX_CONCURRENCY set "VCPKG_MAX_CONCURRENCY=3"
cd /d "%~dp0.."
echo === CONFIGURE START ===
"%CM%" --fresh --preset release -DCMAKE_MAKE_PROGRAM="%NINJA%" -DCOMMONLIB_PREBUILT=ON -DENABLE_SKYRIM_VR=OFF
if errorlevel 1 goto :fail
echo === BUILD START ===
"%CM%" --build build/release
if errorlevel 1 goto :fail
echo === TESTS START ===
build\release\PreviewSetTests.exe
if errorlevel 1 goto :fail
echo === ALL_DONE ===
exit /b 0

:fail
echo ***BUILD_FAILED*** errorlevel %errorlevel%
exit /b 1

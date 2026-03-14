@echo off
setlocal

set "BASE_URL=%~1"
if "%BASE_URL%"=="" set "BASE_URL=http://localhost:8081"

echo Checking health at %BASE_URL%/health
curl.exe -s -i "%BASE_URL%/health"

endlocal

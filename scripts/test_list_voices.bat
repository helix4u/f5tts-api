@echo off
setlocal

set "BASE_URL=%~1"
if "%BASE_URL%"=="" set "BASE_URL=http://localhost:8081"

set "CONTAINER_NAME=f5tts-fastapi-api-1"
if not "%~2"=="" set "CONTAINER_NAME=%~2"

for /f "tokens=2 delims= " %%A in ('docker exec %CONTAINER_NAME% python /app/scripts/generate_token.py ^| findstr /B "Bearer "') do set "TOKEN=%%A"

if not defined TOKEN (
    echo Failed to generate a JWT token from container %CONTAINER_NAME%.
    exit /b 1
)

echo Listing voices from %BASE_URL%/api/v1/voices/list
curl.exe -s -i ^
  -H "Authorization: Bearer %TOKEN%" ^
  "%BASE_URL%/api/v1/voices/list"

endlocal

@echo off
setlocal

set "VOICE_PROFILE=%~1"
if "%VOICE_PROFILE%"=="" set "VOICE_PROFILE=Wayne"

set "TEXT=%~2"
if "%TEXT%"=="" set "TEXT=Testing voice synthesis from the batch file."

set "OUTPUT_FILE=%~3"
if "%OUTPUT_FILE%"=="" set "OUTPUT_FILE=%~dp0..\test_outputs\%VOICE_PROFILE%_test.wav"

set "BASE_URL=%~4"
if "%BASE_URL%"=="" set "BASE_URL=http://localhost:8081"

set "CONTAINER_NAME=%~5"
if "%CONTAINER_NAME%"=="" set "CONTAINER_NAME=f5tts-fastapi-api-1"

for /f "tokens=2 delims= " %%A in ('docker exec %CONTAINER_NAME% python /app/scripts/generate_token.py ^| findstr /B "Bearer "') do set "TOKEN=%%A"

if not defined TOKEN (
    echo Failed to generate a JWT token from container %CONTAINER_NAME%.
    exit /b 1
)

for %%I in ("%OUTPUT_FILE%") do set "OUTPUT_DIR=%%~dpI"
if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%"

set "JSON_FILE=%TEMP%\f5tts_request_%RANDOM%%RANDOM%.json"
(
    echo {
    echo   "text": "%TEXT%",
    echo   "voice_profile": "%VOICE_PROFILE%"
    echo }
) > "%JSON_FILE%"

echo Writing synthesized audio to %OUTPUT_FILE%
curl.exe -s -S -f ^
  -X POST "%BASE_URL%/api/v1/tts/synthesize" ^
  -H "Authorization: Bearer %TOKEN%" ^
  -H "Content-Type: application/json" ^
  --data "@%JSON_FILE%" ^
  --output "%OUTPUT_FILE%"

set "CURL_EXIT=%ERRORLEVEL%"
del "%JSON_FILE%" >nul 2>nul

if not "%CURL_EXIT%"=="0" (
    echo Synthesis request failed.
    exit /b %CURL_EXIT%
)

echo Done. Audio saved to:
echo %OUTPUT_FILE%

endlocal

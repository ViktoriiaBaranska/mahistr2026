# Start the app on a running Android emulator / USB phone:
#   adb tunnels (reset after every emulator restart) -> launch EatSmart -> Metro in this terminal.
# Usage (from mobile/):  npm run dev:android     or   powershell -File scripts/dev-android.ps1
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { "D:\Android\Sdk" }
$adb = Join-Path $sdk "platform-tools\adb.exe"

$dev = (& $adb devices) | Select-String "\tdevice$"
if (-not $dev) { Write-Host "No emulator / phone found. Start it first: $sdk\emulator\emulator -avd Medium_Phone -memory 2048" -ForegroundColor Red; exit 1 }

& $adb reverse tcp:8081 tcp:8081 | Out-Null    # Metro
& $adb reverse tcp:8000 tcp:8000 | Out-Null    # backend API
Write-Host "adb reverse: 8081 (Metro), 8000 (API)" -ForegroundColor Green

try { Invoke-WebRequest http://localhost:8000/api/v1/health -UseBasicParsing -TimeoutSec 3 | Out-Null; Write-Host "backend: OK" -ForegroundColor Green }
catch { Write-Host "backend on :8000 is not running (docker compose up -d, or uvicorn) - the app will show 'Сервер недоступний'" -ForegroundColor Yellow }

# open the app a few seconds after Metro starts (the build has no expo-dev-client, so the "a" key cannot open it)
Start-Job -ScriptBlock { param($a) Start-Sleep 6; & $a shell am force-stop com.foodest.eatsmart; & $a shell am start -n com.foodest.eatsmart/.MainActivity | Out-Null } -ArgumentList $adb | Out-Null
npx expo start --port 8081

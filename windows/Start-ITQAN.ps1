# تشغيل إتقان محلياً على Windows 10/11 داخل شبكة الشركة
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$backend = Join-Path $root "backend"
$web = Join-Path $root "web"
function Fail($message) { Write-Host ""; Write-Host $message -ForegroundColor Red; Read-Host "اضغط Enter للخروج"; exit 1 }
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Fail "Python غير مثبت. ثبّت Python 3.12 أو 3.13 مع تفعيل Add Python to PATH." }
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { Fail "Node.js غير مثبت. ثبّت إصدار LTS من nodejs.org ثم أعد تشغيل هذا الملف." }
$venv = Join-Path $backend ".venv"
$venvPython = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $venvPython)) { Write-Host "إنشاء بيئة Python..."; & python -m venv $venv; if ($LASTEXITCODE -ne 0) { Fail "تعذر إنشاء بيئة Python." } }
Write-Host "تثبيت مكتبات Backend (أول مرة فقط)..." -ForegroundColor Cyan
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { Fail "فشل تحديث pip." }
& $venvPython -m pip install -r (Join-Path $backend "requirements.txt")
if ($LASTEXITCODE -ne 0) { Fail "فشل تثبيت مكتبات Backend." }
# لا نستبدل إعدادات موجودة أو مفاتيح سرية سبق ضبطها.
$envFile = Join-Path $backend ".env"
if (-not (Test-Path $envFile)) {
  Copy-Item (Join-Path $backend ".env.example") $envFile
  $bytes = New-Object byte[] 32
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $rng.GetBytes($bytes)
  $secret = ([BitConverter]::ToString($bytes) -replace "-", "").ToLowerInvariant()
  $content = Get-Content $envFile -Raw
  $content = $content.Replace("replace-with-a-random-secret-at-least-50-characters", $secret)
  [System.IO.File]::WriteAllText($envFile, $content, (New-Object System.Text.UTF8Encoding($false)))
}
# حدّث أسماء المضيفين تلقائياً بعنوان الحاسوب داخل الشبكة حتى تقبل Django اتصالات الهواتف.
$ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
  Where-Object { $_.IPAddress -match "^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[0-1])\.)" } |
  Select-Object -ExpandProperty IPAddress -Unique
if (-not $ips) { Fail "لم أستطع تحديد عنوان الشبكة المحلية. تأكد من اتصال الحاسوب بشبكة Wi-Fi أو Ethernet." }
$hostList = (@("127.0.0.1","localhost") + @($ips)) -join ","
$originList = (@("http://localhost:5173") + @($ips | ForEach-Object { "http://" + $_ + ":5173" })) -join ","
$envLines = Get-Content $envFile
$envLines = $envLines | ForEach-Object {
  if ($_ -match "^DJANGO_ALLOWED_HOSTS=") { "DJANGO_ALLOWED_HOSTS=$hostList" }
  elseif ($_ -match "^CORS_ALLOWED_ORIGINS=") { "CORS_ALLOWED_ORIGINS=$originList" }
  else { $_ }
}
[System.IO.File]::WriteAllLines($envFile, [string[]]$envLines, (New-Object System.Text.UTF8Encoding($false)))
New-Item -ItemType Directory -Force -Path (Join-Path $backend "data"),(Join-Path $backend "media") | Out-Null
# نسخة احتياطية تلقائية قبل أي ترحيل، وتشمل قاعدة البيانات والصور فقط.
$dataDir = Join-Path $backend "data"
$mediaDir = Join-Path $backend "media"
$backupItems = @($dataDir, $mediaDir) | Where-Object { Test-Path $_ }
$hasBackupData = @($backupItems | ForEach-Object { Get-ChildItem $_ -Force -ErrorAction SilentlyContinue } | Where-Object { $_ }).Count -gt 0
if ($hasBackupData) {
  $backupDir = Join-Path $root "backups"
  New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
  $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
  $backupFile = Join-Path $backupDir ("itqan-before-start-" + $stamp + ".zip")
  Compress-Archive -Path $backupItems -DestinationPath $backupFile -CompressionLevel Optimal
  if (-not (Test-Path $backupFile)) { Fail "لم يتم إنشاء النسخة الاحتياطية؛ أوقفنا التشغيل لحماية البيانات." }
  Write-Host ("تم حفظ نسخة احتياطية: " + $backupFile) -ForegroundColor Green
}
Write-Host "تطبيق ترحيلات قاعدة البيانات دون حذف البيانات..." -ForegroundColor Cyan
Push-Location $backend
try { & $venvPython manage.py migrate; if ($LASTEXITCODE -ne 0) { Fail "فشلت ترحيلات قاعدة البيانات. لم يتم حذف أي بيانات." } } finally { Pop-Location }
if (-not (Test-Path (Join-Path $web "node_modules"))) {
  Write-Host "تثبيت مكتبات واجهة الويب..." -ForegroundColor Cyan
  Push-Location $web
  try { & npm install; if ($LASTEXITCODE -ne 0) { Fail "فشل تثبيت مكتبات الويب." } } finally { Pop-Location }
}
$backendCommand = "Set-Location -LiteralPath '$backend'; & '$venvPython' manage.py runserver 0.0.0.0:8000"
$webCommand = "Set-Location -LiteralPath '$web'; npm run dev -- --host 0.0.0.0"
Start-Process powershell.exe -ArgumentList @("-NoExit","-ExecutionPolicy","Bypass","-Command",$backendCommand)
Start-Sleep -Seconds 3
Start-Process powershell.exe -ArgumentList @("-NoExit","-ExecutionPolicy","Bypass","-Command",$webCommand)
$ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } | Select-Object -ExpandProperty IPAddress -Unique
Write-Host ""
Write-Host "تم تشغيل خادمي إتقان. على الحاسوب: http://localhost:5173" -ForegroundColor Green
Write-Host "على الهواتف المتصلة بنفس Wi-Fi:" -ForegroundColor Green
foreach ($ip in $ips) { Write-Host ("  http://" + $ip + ":5173") -ForegroundColor Yellow }
Write-Host "اترك نافذتي Backend وWeb مفتوحتين. لإيقاف التطبيق أغلق النافذتين." -ForegroundColor Cyan
Write-Host "إذا منع جدار حماية Windows الاتصال، اسمح بالوصول للشبكة الخاصة فقط." -ForegroundColor Cyan
Read-Host "اضغط Enter لإغلاق هذه النافذة"

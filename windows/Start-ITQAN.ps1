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
  $secret = -join ((1..48 | ForEach-Object { "{0:x2}" -f (Get-Random -Minimum 0 -Maximum 256) }))
  $content = Get-Content $envFile -Raw
  $content = $content.Replace("replace-with-a-random-secret-at-least-50-characters", $secret)
  Set-Content -Path $envFile -Value $content -Encoding utf8
}
New-Item -ItemType Directory -Force -Path (Join-Path $backend "data"),(Join-Path $backend "media") | Out-Null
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

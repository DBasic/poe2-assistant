# Готує проєкт на цьому ПК. Запускає агент (скіл setup), питань у консолі немає:
#   powershell -ExecutionPolicy Bypass -File setup.ps1 [-Install]
# Код 3 = бракує програм: агент питає згоди людини й запускає ще раз з -Install.
# Можна запускати повторно (і після git pull): наявні файли в user/ не змінює, доробляє лише те, чого бракує.
param([switch]$Install)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONUTF8 = '1'  # інакше Python падає на кирилиці в шляху, коли вивід читає агент
$env:UV_NO_CACHE = '1'  # без копії бібліотек на системному диску
$BrainRepo = 'https://github.com/lifan-builds/poe2brain.git'
$BrainCommit = '444077700e6d770099b2926c48c976c07270ab9a'  # версія, з якою перевірено скрипти
$Pob2Version = '0.3.2'  # так само; нова версія = і нові SHA-256 зі сторінки випуску
$Pob2Url = "https://github.com/Path-of-Agents/pob4agents/releases/download/poe2-v$Pob2Version"
$Pob2Files = [ordered]@{
    "pob4agents2-$Pob2Version-windows-x64.zip" = 'dc6312f1bf05d2439e6c11aad0481562d0bbf22378df223eb33e43c8014cf37b'
    'pob2-engine.zip' = 'd736af3c340153a618fe5c0f56fd2226d4a9f276c9ce9c2e8afa808282b0e38d'
    'pob2-zh-pack.zip' = 'd0182c997bf99d824b0c44600209aab4597f9416c3d2e94e07ac09028be5534d'
}

function Write-Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function Write-Ok($text) { Write-Host "   OK  $text" -ForegroundColor Green }
function Write-Todo($text) { Write-Host "   !   $text" -ForegroundColor Yellow }
function Test-Command($name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }
function Invoke-Native([string]$what, [scriptblock]$command) {
    & $command
    if ($LASTEXITCODE -ne 0) { throw "$what`: помилка (код $LASTEXITCODE). Виправ причину вище й запусти setup.ps1 ще раз." }
}
function Test-Python {
    if (-not (Test-Command py)) { return $false }
    & py -c 'import sys; sys.exit(sys.version_info < (3, 12))'
    return $LASTEXITCODE -eq 0
}
function Test-Programs { (Test-Command git) -and (Test-Python) -and (Test-Command uv) }
function Update-Env {
    $env:Path = (@($env:Path) + ('Machine', 'User' | ForEach-Object { [Environment]::GetEnvironmentVariable('Path', $_) })) -join ';'
}

Write-Step 'Програми: Git, Python 3.12+, uv'
# програма агента могла стартувати до встановлення: вона не бачить нових програм і змінних, поки її не перезапустити
$restart = -not (Test-Programs)
Update-Env
$missing = @()
if (-not (Test-Command git)) { $missing += 'Git.Git' }
if (-not (Test-Python)) { $missing += 'Python.Python.3.12' }
if (-not (Test-Command uv)) { $missing += 'astral-sh.uv' }
if ($missing) {
    if (-not $Install) {
        Write-Todo "бракує: $($missing -join ', '). Спитай згоди людини й запусти setup.ps1 з -Install"
        exit 3
    }
    if (-not (Test-Command winget)) {
        throw 'Немає winget. Людина ставить "App Installer" (Інсталятор застосунків) з Microsoft Store або самі програми: git-scm.com, python.org (3.12+), docs.astral.sh/uv. Потім запусти setup.ps1 ще раз.'
    }
    foreach ($id in $missing) {
        Invoke-Native $id { winget install --exact --id $id --source winget --accept-package-agreements --accept-source-agreements --disable-interactivity }
    }
    Update-Env
    if (-not (Test-Programs)) {
        throw 'Програми встановлено, але це вікно їх ще не бачить. Запусти setup.ps1 ще раз у новому терміналі.'
    }
}
Write-Ok 'усі є'

Write-Step 'Бібліотеки Python: numpy, opencv (розпізнавання скриншотів)'
& py -c "import sys; from importlib.util import find_spec; sys.exit(not (find_spec('numpy') and find_spec('cv2')))"
if ($LASTEXITCODE -ne 0) { Invoke-Native 'pip' { py -m pip install --disable-pip-version-check numpy opencv-python-headless } }
Write-Ok 'є'

Write-Step 'poe2brain: база гри й курси валют (перший раз кілька хвилин)'
$brain = 'soft/poe2brain'
if (-not (Test-Path "$brain/.git")) {
    Invoke-Native 'git init' { git init --quiet $brain }
    Invoke-Native 'git remote' { git -C $brain remote add origin $BrainRepo }
}
$head = git -C $brain rev-parse --verify --quiet HEAD
$branch = git -C $brain symbolic-ref --quiet HEAD
if ($head -eq $BrainCommit) { }
elseif ($head -and $branch) { Write-Todo "у soft/poe2brain твоя гілка ($branch): версію не змінюю" }
else {
    Invoke-Native 'git fetch' { git -C $brain fetch --depth 1 origin $BrainCommit }
    Invoke-Native 'git checkout' { git -C $brain checkout --quiet --detach FETCH_HEAD }
}
Invoke-Native 'uv sync' { uv --directory $brain sync --quiet }
$state = uv --directory $brain run poe2 version --json | ConvertFrom-Json
if ($state.game_realm -ne 'international') { Invoke-Native 'poe2 init' { uv --directory $brain run poe2 init international } }
if (-not $state.gamedata_db_ready) { throw 'poe2brain не готовий: дивись повідомлення вище.' }
Write-Ok "poe2brain $($state.version), патч гри $($state.patch)"

Write-Step 'pob4agents: Path of Building без вікна, торгівля, крафт (перший раз ~0,2 ГБ)'
$pob2 = 'soft/pob4agents'
$version = if (Test-Path "$pob2/bin/pob2.exe") { (py scripts/pob2.py version --json | ConvertFrom-Json).version }
if ($version -ne $Pob2Version -or -not (Test-Path "$pob2/runtime/engine/PoE2")) {
    if ($version) { py scripts/pob2.py stop | Out-Null }  # інакше файл програми зайнятий
    New-Item -ItemType Directory -Force "$pob2/download" | Out-Null
    foreach ($file in $Pob2Files.Keys) {
        Invoke-Native $file { curl.exe --fail --silent --show-error --location --output "$pob2/download/$file" "$Pob2Url/$file" }
        if ((Get-FileHash "$pob2/download/$file" -Algorithm SHA256).Hash -ne $Pob2Files[$file]) { throw "${file}: файл не той, з яким перевірено проєкт (SHA-256). Нічого не встановлено." }
    }
    Expand-Archive "$pob2/download/pob4agents2-$Pob2Version-windows-x64.zip" "$pob2/bin" -Force
    foreach ($file in 'pob2-engine.zip', 'pob2-zh-pack.zip') { Expand-Archive "$pob2/download/$file" "$pob2/download/engine" -Force }
    Invoke-Native 'pob2 bootstrap' { py scripts/pob2.py bootstrap --from-dir "$pob2/download/engine" --force }
    Remove-Item "$pob2/download" -Recurse
}
Write-Ok "pob4agents $Pob2Version"

Write-Step 'Особисті файли: user/'
$today = Get-Date -Format 'yyyy-MM-dd'
$utf8 = New-Object Text.UTF8Encoding $false
function Copy-New($from, $to) {
    if (Test-Path -LiteralPath $to) { return }
    New-Item -ItemType Directory -Force (Split-Path $to) | Out-Null
    $text = [IO.File]::ReadAllText((Join-Path $PSScriptRoot $from), $utf8).Replace('{{today}}', $today) -replace '> \*\*Позначки став у своїй копії.*\r?\n\r?\n'
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot $to), $text, $utf8)
    Write-Ok "створено $to"
}
foreach ($file in 'config.json', 'my-build.md', 'character/progress.md', 'character/stash.json') {
    Copy-New "templates/user/$file" "user/$file"
}
Copy-New 'guides/acts-1-6-checklist.md' 'user/character/campaign-checklist.md'
New-Item -ItemType Directory -Force 'user/builds', 'raw/mobalytics' | Out-Null
if (-not (Test-Path 'user/.git')) {
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot 'user/.gitignore'), "character/cards/`n", $utf8)
    Invoke-Native 'git init' { git init --quiet user }
    if (-not (git -C user config user.email)) {
        git -C user config user.name 'PoE2 player'
        git -C user config user.email 'player@localhost'
    }
    Invoke-Native 'git add' { git -C user add -A }
    Invoke-Native 'git commit' { git -C user commit --quiet -m 'Personal files from the template' }
    Write-Ok 'user/ має власну історію git лише на цьому ПК'
}
$game = py -c "import sys; sys.path.insert(0, 'scripts'); import config; print(config.GAME_DIR if config.CLIENT_LOG.exists() else '')"
if ($game) { Write-Ok "гра: $game" }
else { Write-Todo 'теку гри не знайдено: впиши шлях у game_dir файлу user/config.json (через / або \\) і запусти гру хоч раз' }

Write-Step 'Скіли для Claude Code (Codex і Antigravity читають .agents/skills самі)'
if (Test-Path '.claude/skills/setup/SKILL.md') { Write-Ok 'є' }
elseif (Get-Item '.claude/skills' -Force -ErrorAction SilentlyContinue) { Write-Todo '.claude/skills не веде до .agents/skills: видали його й запусти setup.ps1 ще раз' }
else {
    New-Item -ItemType Junction -Path '.claude/skills' -Target (Join-Path $PSScriptRoot '.agents/skills') | Out-Null
    Write-Ok 'створено .claude/skills'
}

if (Test-Command codex) {
    Write-Step 'Хуки Codex'
    py scripts/check_setup.py --codex
    if ($LASTEXITCODE -eq 0) { Write-Ok 'SessionStart і UserPromptSubmit дозволені' }
    else { Write-Todo 'Перевір довіру до теки в Codex CLI та обидва хуки проєкту в /hooks. Після дозволу відкрий новий чат.' }
}

Write-Step 'Сторінка Атласу'
Invoke-Native 'build_atlas_page.py' { py scripts/build_atlas_page.py }

if ($restart) { Write-Todo 'програма агента ще не бачить нових програм: людина має повністю закрити її й відкрити знову, інакше скрипти й хуки не працюватимуть' }
Write-Host "`nГотово. Далі: скіл setup, крок 1 (.agents/skills/setup/SKILL.md)" -ForegroundColor Green

# Source this script from PowerShell; changes apply only to the current process.
$mageMedRoot = Split-Path -Parent $PSScriptRoot
$mageMedVenv = Join-Path $mageMedRoot '.venv'
$env:UV_CACHE_DIR = Join-Path $mageMedRoot 'var/cache/uv'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $mageMedRoot 'var/python'
$env:npm_config_cache = Join-Path $mageMedRoot 'var/cache/npm'
# Prepend in reverse priority; the pinned npm must precede Node's bundled npm.
foreach ($mageMedTool in @(
    'var/tools/ollama-0.40.18',
    'var/tools/node-v24.22.3-win-x64',
    'var/tools/npm-11.16.0',
    'var/bootstrap-env/Scripts'
)) {
    $mageMedToolPath = Join-Path $mageMedRoot $mageMedTool
    if (Test-Path -LiteralPath $mageMedToolPath) {
        $env:Path = "$mageMedToolPath;$env:Path"
    }
}
$mageMedJava = Join-Path $mageMedRoot 'var/tools/jdk-21.0.13.1+2-jre'
if (Test-Path -LiteralPath $mageMedJava) {
    $env:JAVA_HOME = $mageMedJava
    $env:Path = "$mageMedJava\bin;$env:Path"
}
$mageMedNeo4j = Join-Path $mageMedRoot 'var/tools/neo4j-community-2026.10.1'
if (Test-Path -LiteralPath $mageMedNeo4j) { $env:NEO4J_HOME = $mageMedNeo4j }
$mageMedModels = Join-Path $mageMedRoot 'var/ollama_models'
if (-not $env:OLLAMA_MODELS -and (Test-Path -LiteralPath $mageMedModels)) {
    $env:OLLAMA_MODELS = $mageMedModels
}
$env:OLLAMA_NO_CLOUD = '1'
if (-not $env:OLLAMA_HOST) { $env:OLLAMA_HOST = '127.0.0.1:11434' }
if (Test-Path -LiteralPath (Join-Path $mageMedVenv 'Scripts/python.exe')) {
    $env:VIRTUAL_ENV = $mageMedVenv
    $env:Path = "$mageMedVenv\Scripts;$env:Path"
}
if (-not $env:MAGE_MED_CHROME_BIN) {
    $mageMedChrome = Join-Path $env:ProgramFiles 'Google/Chrome/Application/chrome.exe'
    if (Test-Path -LiteralPath $mageMedChrome) { $env:MAGE_MED_CHROME_BIN = $mageMedChrome }
}

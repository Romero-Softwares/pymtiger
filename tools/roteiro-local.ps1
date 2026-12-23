$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$state = New-Item -ItemType Directory -Force -Path '.test-env/roteiro'
$lock = [IO.File]::OpenWrite((Join-Path $state.FullName 'run.lock'))
try {
    if (Test-Path '.test-env/roteiro/pausa') { return }
    foreach ($file in 'ROTEIRO.md','pymtiger/__init__.py','pyproject.toml','.venv/Scripts/python.exe') {
        if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Falta $file" }
    }
    $package = Get-AppxPackage -Name OpenAI.Codex | Select-Object -First 1
    if (!$package) { throw 'Pacote OpenAI.Codex indisponivel' }
    $cli = Join-Path $package.InstallLocation 'app/resources/codex.exe'
    if (!(Test-Path -LiteralPath $cli -PathType Leaf)) { throw 'CLI indisponivel' }
    & '.venv/Scripts/python.exe' -X utf8 'tools/roteiro_ciclo.py' $cli
    if ($LASTEXITCODE -ne 0) { throw "Falha no executor do roteiro (exit=$LASTEXITCODE)" }
} finally {
    $lock.Dispose()
}

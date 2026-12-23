param(
    [string]$Diretorio = (Join-Path $PSScriptRoot '../.test-env/roteiro'),
    [switch]$UmaVez,
    [switch]$SomenteMonitor
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$atual = ''
$posicao = 0
$compartilhar = [IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete
$limiteLog = ''
if ($UmaVez) {
    Write-Output '[Roteiro] Consulta unica dos logs; nenhum executor sera iniciado.'
} elseif ($SomenteMonitor) {
    Write-Output '[Roteiro] Acompanhando logs em modo de leitura. Ctrl+C fecha apenas o monitor.'
} else {
    $projeto = Split-Path -Parent $PSScriptRoot
    $pausa = Join-Path $Diretorio 'pausa'
    $trava = Join-Path $Diretorio 'run.lock'
    if (Test-Path -LiteralPath $pausa -PathType Leaf) {
        Remove-Item -LiteralPath $pausa -Force
        Write-Output '[Roteiro] Retomada solicitada; marcador de pausa removido.'
    }
    New-Item -ItemType Directory -Force -Path $Diretorio | Out-Null
    $executorAtivo = $false
    if (Test-Path -LiteralPath $trava -PathType Leaf) {
        try {
            $sonda = [IO.File]::Open($trava, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
            $sonda.Dispose()
        } catch [IO.IOException] {
            $executorAtivo = $true
        }
    }
    if ($executorAtivo) {
        Write-Output '[Roteiro] Executor ja ativo; conectando ao log atual.'
    } else {
        $limiteLog = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
        $scriptExecutor = Join-Path $projeto 'tools/roteiro-local.ps1'
        $powershell = Join-Path $PSHOME 'powershell.exe'
        $argumentos = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $scriptExecutor + '"'))
        $processo = Start-Process -FilePath $powershell -ArgumentList $argumentos -WindowStyle Hidden -PassThru
        Write-Output "[Roteiro] Executor iniciado (PID $($processo.Id)); exibindo a saída abaixo."
    }
    Write-Output '[Roteiro] Ctrl+C encerra apenas o monitor do terminal.'
}
do {
    if (Test-Path -LiteralPath $Diretorio -PathType Container) {
        $logs = @(Get-ChildItem -LiteralPath $Diretorio -File -Filter '*.log' |
            Where-Object {
                $_.Name -match '^\d{8}-\d{6}-\d{3}\.log$' -and
                $_.Name -ge $atual -and
                (!$limiteLog -or $_.Name -ge ($limiteLog + '.log'))
            } |
            Sort-Object Name)
        if (!$atual -and $logs.Count) { $logs = @($logs[-1]) }
        foreach ($arquivo in $logs) {
            $novo = $arquivo.Name -ne $atual
            if (!$novo -and $arquivo.Length -eq $posicao -and $logs.Count -eq 1) { continue }
            $inicio = if ($novo -or $arquivo.Length -lt $posicao) { 0 } else { $posicao }
            # Liberar o arquivo antes de imprimir ou aguardar (Add-Content no PS 5.1).
            try {
                $fluxo = [IO.File]::Open($arquivo.FullName, 'Open', 'Read', $compartilhar)
                try {
                    $fluxo.Position = $inicio
                    $leitor = [IO.StreamReader]::new($fluxo, [Text.Encoding]::Unicode, ($inicio -eq 0))
                    $texto = $leitor.ReadToEnd()
                    $posicao = $fluxo.Position
                } finally { $fluxo.Dispose() }
            } catch [IO.IOException] { break }
            if ($novo) { Write-Output "[Roteiro] $($arquivo.Name)" }
            if (!$atual) {
                $texto = (($texto -split '\r?\n') | Select-Object -Last 41) -join [Environment]::NewLine
            }
            [Console]::Write($texto)
            $atual = $arquivo.Name
        }
    }
    if (!$UmaVez) { Start-Sleep -Milliseconds 500 }
} while (!$UmaVez)

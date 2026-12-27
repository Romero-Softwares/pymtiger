param(
    [Parameter(Mandatory)][ValidatePattern('^emulator-\d+$')][string]$Serial,
    [string]$Build = 'exemplos/mobile/android/build'
)
$ErrorActionPreference = 'Stop'
function Invoke-TigerAdb {
    $output = & adb -s $Serial @args
    if ($LASTEXITCODE -ne 0) { throw "adb falhou: $output" }
    return $output
}

# Use um emulador de testes. Campo grava uma ficha no banco local.
Invoke-TigerAdb shell getprop ro.build.version.sdk
Invoke-TigerAdb shell getprop ro.product.cpu.abi
foreach ($case in @(
    @{ Path = $Build; Id = 'demo'; Test = 'PinchCheck'; Success = '(?m)^PASS\s*$' },
    @{ Path = "$Build/campo"; Id = 'campo'; Test = 'CampoCheck'; Success = 'campo=OK monitor Python \+ SQLite \+ filtro \+ CSV' }
)) {
    $apk = "$($case.Path)/outputs/apk"
    foreach ($dir in 'debug', 'androidTest/debug') {
        $suffix = if ($dir -eq 'debug') { '' } else { '-androidTest' }
        $file = Resolve-Path "$apk/$dir/PyMTigerMobile-debug$suffix.apk"
        $install = Invoke-TigerAdb install -r $file.Path
        if ($install -notcontains 'Success') { throw "Falha na instalacao: $install" }
    }
    $runner = "org.pymtiger.$($case.Id).test/org.pymtiger.demo.$($case.Test)"
    $result = (Invoke-TigerAdb shell am instrument -w $runner) -join "`n"
    Write-Output $result
    if ($result -notmatch $case.Success -or $result -match 'FAIL|INSTRUMENTATION_CODE: 0') {
        throw "Falha em $runner"
    }
}

param(
    [Parameter(Mandatory)][string]$Loader,
    [Parameter(Mandatory)][string]$Metadata,
    [Parameter(Mandatory)][string]$Weights,
    [Parameter(Mandatory)][string]$RunDirectory
)
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    $run=(Resolve-Path -LiteralPath $RunDirectory).Path
    $lock=[IO.File]::Open((Join-Path $run 'pass-probe-worker.lock'),'OpenOrCreate','ReadWrite','None')
    # The GGUF embedding process maps a second copy of the checkpoint into RAM.
    $embedding=Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -match 'embedding24\.py --port' -and
                       $_.CommandLine.Contains((Join-Path $run 'embeddings')) }
    foreach ($worker in $embedding) { Wait-Process -Id $worker.ProcessId -ErrorAction SilentlyContinue }
    $out=Join-Path $run 'pass-probes'
    if (-not (Test-Path -LiteralPath (Join-Path $out 'metrics.json'))) {
        python passes24.py --loader $Loader --metadata $Metadata --weights $Weights --out $out
        if ($LASTEXITCODE -ne 0) { throw 'The fixed-pass probe stopped. See its journal and stderr.' }
    }
} finally {
    if ($lock) { $lock.Dispose() }
    Pop-Location
}

param(
    [Parameter(Mandatory)][string]$SelfModels,
    [Parameter(Mandatory)][string]$LbfSource,
    [Parameter(Mandatory)][string]$RunDirectory,
    [int]$Port=18241
)
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    $run=(Resolve-Path -LiteralPath $RunDirectory).Path
    $lock=[IO.File]::Open((Join-Path $run 'supplement-worker.lock'),'OpenOrCreate','ReadWrite','None')
    $private=Join-Path $run 'steward.json'
    $matrix=Join-Path $run 'matrix.sqlite'
    $ready=$false
    for ($i=0; $i -lt 240; $i++) {
        try {
            $models=Invoke-RestMethod -NoProxy -TimeoutSec 5 -Uri "http://127.0.0.1:$Port/v1/models"
            $ready='inkling-2-mini' -in $models.data.id
        } catch {}
        if ($ready) { break }
        Start-Sleep -Seconds 30
    }
    if (-not $ready) { throw 'Requested generation endpoint is unavailable.' }
    $self=Join-Path $run 'selfmodels'
    $receipt=Join-Path $self ('prefix-' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmss') + '.json')
    python selfmodels24.py --selfmodels $SelfModels --private $private --matrix $matrix --out $self --receipt $receipt --port $Port
    if ($LASTEXITCODE -ne 0) { Write-Warning 'SelfModels collection interrupted. Completed training calls remain in its journal.' }
    $lbf=Join-Path $run 'lbf-inkling'
    if (-not (Test-Path (Join-Path $lbf 'metrics.json'))) {
        python lbf_inkling24.py --source $LbfSource --private $private --matrix $matrix --out $lbf --port $Port
        if ($LASTEXITCODE -ne 0) { throw 'LBF collection interrupted. Completed episodes remain in its journal.' }
    }
} finally {
    if ($lock) { $lock.Dispose() }
    Pop-Location
}

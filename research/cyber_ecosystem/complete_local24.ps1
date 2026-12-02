param(
    [Parameter(Mandatory)][string]$Server,
    [Parameter(Mandatory)][string]$Checkpoint,
    [Parameter(Mandatory)][string]$RunDirectory,
    [Parameter(Mandatory)][string]$SelfModels,
    [Parameter(Mandatory)][string]$LbfSource,
    [Parameter(Mandatory)][string]$DataGoblin,
    [int]$Port=18241
)
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
function Wait-CampaignWorker([string]$Path) {
    while (Test-Path -LiteralPath $Path) {
        try {
            $handle=[IO.File]::Open($Path,'Open','Read','None')
            $handle.Dispose()
            return
        } catch [IO.IOException] {
            Start-Sleep -Seconds 60
        }
    }
}
try {
    $run=(Resolve-Path -LiteralPath $RunDirectory).Path
    $lock=[IO.File]::Open((Join-Path $run 'completion-worker.lock'),'OpenOrCreate','ReadWrite','None')
    $matrix=Join-Path $run 'matrix.sqlite'
    $private=Join-Path $run 'steward.json'
    $aggregate=Join-Path $run 'model-qualification.json'
    $prefixScore=Join-Path $run 'selfmodels/prefix-final.json'
    $sha='78fcedcf93c5d1bfe83e225513b71392bb52259be0eaa5f8899c856a2e5834ae'
    # A separately started main worker may own the single generation slot.
    Wait-CampaignWorker (Join-Path $run 'generation-worker.lock')
    $lastCount=-1
    $stalled=0
    while (-not (Test-Path -LiteralPath $aggregate)) {
        $counts=python -c "import sqlite3,sys; from campaign24 import DESIGN,MODEL_ARMS; import eval as p; db=sqlite3.connect(sys.argv[1]); print(db.execute('select count(*) from scores').fetchone()[0],len(p.FAMILIES)*len(MODEL_ARMS)*(DESIGN['dev_per_family']+DESIGN['confirm_per_family_per_rep']*DESIGN['confirm_repetitions']))" $matrix
        if ($LASTEXITCODE -ne 0) { throw 'Cannot read the local model journal' }
        $done,$required=$counts.Trim().Split(' ')
        if ([int]$done -eq [int]$required) {
            python finalize24.py --db $matrix --private $private --out $aggregate
            if ($LASTEXITCODE -ne 0) { throw 'Final model-journal audit failed' }
            break
        }
        if ([int]$done -eq $lastCount) { $stalled++ } else { $stalled=0 }
        if ($stalled -ge 3) { throw "Three restarts produced no new journal rows at $done" }
        $lastCount=[int]$done
        try {
            & ./local24.ps1 -Server $Server -Checkpoint $Checkpoint -CheckpointSha $sha -RunDirectory $run -Port $Port
        } catch {
            Write-Warning "Main worker stopped at a durable checkpoint. $($_.Exception.Message)"
            Start-Sleep -Seconds 30
        }
    }
    Wait-CampaignWorker (Join-Path $run 'supplement-worker.lock')
    $report=Get-Content -Raw -LiteralPath $aggregate | ConvertFrom-Json
    $self=Join-Path $run 'selfmodels'
    $lbf=Join-Path $run 'lbf-inkling'
    $rare=Join-Path $run 'inkling-rare'
    $candidateDir=Join-Path $run 'inkling-train'
    $export=Join-Path $run 'gdk-final'
    # Re-open the same pinned local model only for outstanding supplemental work.
    $needInference=(-not (Test-Path (Join-Path $lbf 'metrics.json'))) -or
                   (-not (Get-ChildItem -LiteralPath $self -Filter 'prefix-*.json' -ErrorAction SilentlyContinue)) -or
                   (-not (Test-Path (Join-Path $rare 'metrics.json'))) -or
                   ($report.local_teacher.qualified -and -not (Test-Path (Join-Path $candidateDir 'manifest.json')))
    if ($needInference) {
        $supplement={
            & ./controllers24.ps1 -SelfModels $SelfModels -LbfSource $LbfSource -RunDirectory $run -Port $Port
            if (-not (Test-Path (Join-Path $rare 'metrics.json'))) {
                python model_rare24.py --port $Port --private $private --out $rare
                if ($LASTEXITCODE -ne 0) { throw 'Rare detector replay failed' }
            }
            if ($report.local_teacher.qualified -and -not (Test-Path (Join-Path $candidateDir 'manifest.json'))) {
                python model_distill24.py --db $matrix --private $private --port $Port --out $candidateDir --limit 24
                if ($LASTEXITCODE -ne 0) { throw 'Train-candidate verification failed' }
            }
        }.GetNewClosure()
        & ./local24.ps1 -Server $Server -Checkpoint $Checkpoint -CheckpointSha $sha -RunDirectory $run -Port $Port -GenerationWork $supplement
    }
    if (-not (Test-Path -LiteralPath $prefixScore)) {
        python selfmodels24.py --selfmodels $SelfModels --private $private --matrix $matrix --out $self --receipt $prefixScore --score-only
        if ($LASTEXITCODE -ne 0) { throw 'Final SelfModels routing failed' }
    }
    if (-not (Test-Path (Join-Path $export 'receipt.json'))) {
        $options=@()
        if ($report.local_teacher.qualified) {
            $options=@('--matrix',$matrix,'--candidates',(Join-Path $candidateDir 'trajectories.jsonl'))
        }
        python gdk24.py --datagoblin $DataGoblin --out $export @options
        if ($LASTEXITCODE -ne 0) { throw 'Final GDK curation failed' }
    }
    $release=Join-Path $run 'verified-release'
    if (-not (Test-Path -LiteralPath (Join-Path $release 'manifest.json'))) {
        python release24.py --run $run --out $release
        if ($LASTEXITCODE -ne 0) { throw 'Final public-report audit failed' }
    }
    Write-Output "Final report, public metrics and SHA-256 manifest written in $release"
} finally {
    if ($lock) { $lock.Dispose() }
    Pop-Location
}

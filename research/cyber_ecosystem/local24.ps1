param(
    [Parameter(Mandatory)][string]$Server,
    [Parameter(Mandatory)][string]$Checkpoint,
    [Parameter(Mandatory)][string]$RunDirectory,
    [string]$PrivateKeys,
    [string]$CheckpointSha,
    [int]$Port = 18241,
    [int]$GpuLayers = 21,
    [switch]$SmokeOnly,
    [switch]$EmbeddingsOnly,
    [scriptblock]$GenerationWork
)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $engine = (Resolve-Path -LiteralPath $Server).Path
    $weights = (Resolve-Path -LiteralPath $Checkpoint).Path
    if ((Split-Path $weights -Leaf) -ne 'Inkling-2-Mini-UD-Q4_K_M.gguf') { throw 'Unexpected checkpoint file' }
    $run = (New-Item -Path $RunDirectory -ItemType Directory -Force).FullName
    $lockName = if ($EmbeddingsOnly) { 'embedding-worker.lock' } else { 'generation-worker.lock' }
    $runLock = [System.IO.File]::Open((Join-Path $run $lockName), 'OpenOrCreate', 'ReadWrite', 'None')
    if (-not $EmbeddingsOnly) {
        # This laptop cannot reliably initialize both large GGUF contexts at once.
        $representationWorker = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
            Where-Object { $_.CommandLine -match 'embedding24\.py --port 18242 --out ' -and
                           $_.CommandLine.Contains((Join-Path $run 'embeddings')) }
        foreach ($worker in $representationWorker) {
            Wait-Process -Id $worker.ProcessId -ErrorAction SilentlyContinue
        }
    }
    if (-not $PrivateKeys) { $PrivateKeys = Join-Path $run 'steward.json' }
    $actualSha = (Get-FileHash $weights -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($CheckpointSha -and $CheckpointSha -ne $actualSha) { throw 'Checkpoint digest mismatch' }
    $CheckpointSha = $actualSha
    $arguments = @('-m', ('"' + $weights + '"'), '--alias', 'inkling-2-mini', '--host', '127.0.0.1',
                   '--port', $Port, '-c', '4096', '-np', '1', '-ngl', $GpuLayers, '--no-ui', '--reasoning', 'off')
    $log = Join-Path $run ('server-' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfff') + '.log')
    if ($EmbeddingsOnly) {
        # A short decoder-only readout needs neither generation cache nor a large warmup batch.
        $arguments = @('-m', ('"' + $weights + '"'), '--alias','inkling-2-mini','--host','127.0.0.1',
                       '--port',$Port,'--device','none','-ngl','0','-c','512','-b','64','-ub','64',
                       '-np','1','--embeddings','--pooling','last','--no-warmup','--no-ui',
                       '--cache-ram','0','--threads','2','--threads-batch','2')
    }
    $proc = Start-Process -FilePath $engine -ArgumentList $arguments -WindowStyle Hidden -PassThru -RedirectStandardError $log
    try {
        $ready = $false
        for ($i=0; $i -lt 180; $i++) {
            if ($proc.HasExited) { throw "Local server exited with $($proc.ExitCode). See $log" }
            try {
                $health = Invoke-RestMethod -NoProxy -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2
                if ($health.status -eq 'ok') { $ready = $true; break }
            } catch {}
            Start-Sleep -Seconds 2
        }
        if (-not $ready) { throw "Local server failed readiness. See $log" }
        if ($EmbeddingsOnly) {
            python embedding24.py --port $Port --out (Join-Path $run 'embeddings')
            if ($LASTEXITCODE -ne 0) { throw 'Representation probe interrupted' }
            return
        }
        if ($GenerationWork) {
            & $GenerationWork
            return
        }
        python inkling24.py --port $Port --out (Join-Path $run 'model-native-smoke.jsonl') --resume
        if ($LASTEXITCODE -ne 0) { throw 'Native smoke failed' }
        if (-not $SmokeOnly) {
            $probeDirectory = Join-Path $run 'model-probes'
            if (-not (Test-Path (Join-Path $probeDirectory 'metrics.json'))) {
                python model_probes24.py --port $Port --out $probeDirectory
                if ($LASTEXITCODE -ne 0) { Write-Warning 'Behavioral probes interrupted. See the probe journal.' }
            }
            $rareDirectory = Join-Path $run 'inkling-rare'
            if (-not (Test-Path (Join-Path $rareDirectory 'metrics.json'))) {
                python model_rare24.py --port $Port --private $PrivateKeys --out $rareDirectory
                if ($LASTEXITCODE -ne 0) { Write-Warning 'Rare detector qualification interrupted. See its readout journal.' }
            }
            $familySmoke = Join-Path $run 'family-model-smoke'
            if (-not (Test-Path (Join-Path $familySmoke 'metrics.json'))) {
                python family_smoke24.py --port $Port --out $familySmoke
                if ($LASTEXITCODE -ne 0) { Write-Warning 'Family graph smoke paused. Its completed calls are journaled.' }
            }
            python matrix24.py --private $PrivateKeys --db (Join-Path $run 'matrix.sqlite') --port $Port --checkpoint-sha $CheckpointSha
            if ($LASTEXITCODE -ne 0) { throw 'Matrix paused, completed episode rows are durable' }
            $aggregate = Join-Path $run 'model-qualification.json'
            if (-not (Test-Path -LiteralPath $aggregate)) {
                python finalize24.py --private $PrivateKeys --db (Join-Path $run 'matrix.sqlite') --out $aggregate
                if ($LASTEXITCODE -ne 0) { throw 'Model qualification audit failed' }
            }
        }
    } finally {
        if (-not $proc.HasExited) { $proc.Kill(); $proc.WaitForExit() }
    }
} finally {
    if ($runLock) { $runLock.Dispose() }
    Pop-Location
}

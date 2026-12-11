# Retorna 0 se livre, 3 se existe processo, 2 em falha de verificacao.
param(
    [string]$ScriptPath = 'D:\OFFline\Videos\@ensaio\_sistema\app\revisao_web.py',
    [switch]$Encerrar
)

function Get-EditorProcesses {
    $possible = @(Get-CimInstance Win32_Process -ErrorAction Stop |
        Where-Object {
            $_.CommandLine -and ($_.Name -ieq 'pythonw.exe' -or $_.Name -ieq 'python.exe')
        })
    $listeners = @(Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue)
    $venv = Join-Path (Split-Path -Parent $wanted) '.venv\Scripts'
    return $possible | Where-Object {
        $_.CommandLine.IndexOf($wanted, [System.StringComparison]::OrdinalIgnoreCase) -ge 0 -or
        ($listeners.OwningProcess -contains $_.ProcessId -and
            $_.CommandLine -match '(?:^|[\s"])revisao_web\.py(?=[\s"]|$)' -and
            $_.CommandLine.IndexOf($venv, [System.StringComparison]::OrdinalIgnoreCase) -ge 0)
    }
}

try {
    $wanted = [System.IO.Path]::GetFullPath($ScriptPath)
    $active = @(Get-EditorProcesses)
    if ($Encerrar -and $active.Count -gt 0) {
        $listeners = @(Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue)
        $editorListener = $listeners | Where-Object { $active.ProcessId -contains $_.OwningProcess }
        if ($editorListener) {
            try {
                $status = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/status' -TimeoutSec 3
                if ($status.estado -eq 'executando') {
                    Write-Host 'Ha um processamento em andamento. Aguarde e tente novamente.'
                    exit 3
                }
                if ($status.estado -in @('ocioso', 'concluido', 'erro')) {
                    Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/encerrar' -Method Post -ContentType 'application/json' -Body '{}' -TimeoutSec 3 | Out-Null
                }
            } catch {
                Write-Host 'O Editor nao confirmou o encerramento.'
            }
        }
        $deadline = [DateTime]::UtcNow.AddSeconds(7)
        do {
            Start-Sleep -Milliseconds 300
            $active = @(Get-EditorProcesses)
        } while ($active.Count -gt 0 -and [DateTime]::UtcNow -lt $deadline)
    }
    if ($active.Count -gt 0) {
        Write-Host ''
        Write-Host 'ATENCAO: o Editor ainda esta em execucao.' -ForegroundColor Yellow
        foreach ($p in $active) {
            Write-Host ('  PID ' + $p.ProcessId + ' - ' + $p.Name)
        }
        Write-Host 'Abra http://127.0.0.1:8765, clique em Encerrar e tente novamente.'
        exit 3
    }
    Write-Host 'Nenhum processo do Editor em execucao.'
    exit 0
} catch {
    Write-Host ('ERRO: nao foi possivel verificar os processos: ' + $_.Exception.Message)
    exit 2
}

# generate_script.ps1 - genere le script JSON d'une video avec Claude Code (headless) et le valide.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File generate_script.ps1 -Sujet "..." -Type explication -OutDir C:\...\run
#
# - claude -p --output-format json --json-schema (sortie structuree), sans outils ni MCP, prompt systeme court.
# - Validation par validate_script.py ; si invalide, 2e essai avec la liste des erreurs (2 essais max).
# - stdout : une ligne JSON {"ok":true,"script":"...\script.json",...} ou {"ok":false,"error":"..."} (code 1).
# Fichier volontairement en ASCII (PowerShell 5.1 lit les .ps1 sans BOM en ANSI).

param(
    [Parameter(Mandatory = $true)][string]$Sujet,
    [Parameter(Mandatory = $true)][ValidateSet('explication', 'histoire')][string]$Type,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [string]$Model = '',
    [int]$MaxAttempts = 2,
    [int]$TimeoutSec = 300,
    [switch]$ForceInvalidFirst  # test uniquement : rejette le 1er essai pour verifier la regeneration
)

$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding $false
try { [Console]::OutputEncoding = $utf8 } catch {}

$Root = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $Root '.venv\Scripts\python.exe'

function Write-Log([string]$msg) { [Console]::Error.WriteLine($msg) }

function Write-Result($obj, [int]$code) {
    [Console]::Out.WriteLine(($obj | ConvertTo-Json -Compress -Depth 10))
    exit $code
}

# Guillemets a la mode CreateProcess / CommandLineToArgvW.
function Format-Arg([string]$a) {
    if ($a -eq '') { return '""' }
    if ($a -notmatch '[\s"]') { return $a }
    $s = [regex]::Replace($a, '(\\*)"', { param($m) ($m.Groups[1].Value * 2) + '\"' })
    $s = [regex]::Replace($s, '(\\+)$', { param($m) $m.Groups[1].Value * 2 })
    return '"' + $s + '"'
}

function Invoke-Native([string]$exe, [string[]]$argList, [string]$stdin, [int]$timeout) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $exe
    $psi.Arguments = ($argList | ForEach-Object { Format-Arg $_ }) -join ' '
    $psi.UseShellExecute = $false
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.StandardOutputEncoding = $utf8
    $psi.StandardErrorEncoding = $utf8
    $psi.CreateNoWindow = $true
    $psi.WorkingDirectory = $OutDir
    $p = [System.Diagnostics.Process]::Start($psi)
    $outTask = $p.StandardOutput.ReadToEndAsync()
    $errTask = $p.StandardError.ReadToEndAsync()
    if ($stdin) {
        $bytes = $utf8.GetBytes($stdin)
        $p.StandardInput.BaseStream.Write($bytes, 0, $bytes.Length)
    }
    $p.StandardInput.Close()
    if (-not $p.WaitForExit($timeout * 1000)) {
        try { $p.Kill() } catch {}
        return @{ code = -1; out = ''; err = "timeout apres $timeout s" }
    }
    $p.WaitForExit()
    return @{ code = $p.ExitCode; out = $outTask.Result; err = $errTask.Result }
}

try {
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    $OutDir = (Resolve-Path $OutDir).Path

    $cfg = $null
    $cfgPath = Join-Path $Root 'config.json'
    if (Test-Path $cfgPath) { $cfg = Get-Content $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json }

    if (-not $Model) { $Model = if ($cfg -and $cfg.script -and $cfg.script.model) { $cfg.script.model } else { 'sonnet' } }
    $Claude = if ($cfg -and $cfg.script -and $cfg.script.claude) { $cfg.script.claude } else { Join-Path $env:USERPROFILE '.local\bin\claude.exe' }
    if (-not (Test-Path $Claude)) {
        $c = Get-Command claude -ErrorAction SilentlyContinue
        if ($c) { $Claude = $c.Source } else { throw "claude.exe introuvable ($Claude)" }
    }

    $schema = (Get-Content (Join-Path $PSScriptRoot 'script_schema.json') -Raw -Encoding UTF8 | ConvertFrom-Json) | ConvertTo-Json -Compress -Depth 20
    $sysFile = Join-Path $PSScriptRoot 'prompt_system.md'
    $template = Get-Content (Join-Path $PSScriptRoot 'prompt_script.md') -Raw -Encoding UTF8
    $basePrompt = $template.Replace('{{SUJET}}', $Sujet).Replace('{{TYPE}}', $Type)

    $claudeArgs = @('-p', '--output-format', 'json', '--json-schema', $schema, '--model', $Model,
        '--system-prompt-file', $sysFile, '--tools', '', '--strict-mcp-config',
        '--setting-sources', 'project', '--no-session-persistence')

    $scriptPath = Join-Path $OutDir 'script.json'
    $errors = @()
    $previous = ''
    for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
        $prompt = $basePrompt
        if ($attempt -gt 1) {
            $prompt += "`n`nATTENTION : ta proposition precedente a ete refusee par le validateur pour ces raisons :`n- " +
                ($errors -join "`n- ") + "`n`nProposition refusee :`n$previous`n`nRenvoie une version corrigee qui respecte TOUTES les regles."
        }
        Write-Log "Essai $attempt/$MaxAttempts : claude ($Model) pour '$Sujet' [$Type]"
        $t0 = Get-Date
        $r = Invoke-Native $Claude $claudeArgs $prompt $TimeoutSec
        $rawPath = Join-Path $OutDir "claude_raw_$attempt.json"
        [System.IO.File]::WriteAllText($rawPath, $r.out, $utf8)
        Write-Log ("  reponse en {0:N0} s (code {1})" -f ((Get-Date) - $t0).TotalSeconds, $r.code)

        if ($r.code -ne 0 -or -not $r.out.Trim()) {
            $msg = ($r.err + ' ' + $r.out).Trim()
            if ($msg.Length -gt 400) { $msg = $msg.Substring(0, 400) }
            $errors = @("echec de claude (code $($r.code)) : $msg")
            Write-Log "  $($errors[0])"
            continue
        }

        $v = Invoke-Native $Py @((Join-Path $PSScriptRoot 'validate_script.py'), '--in', $rawPath, '--type', $Type, '--out', $scriptPath) '' 60
        if ($v.err.Trim()) { Write-Log $v.err.TrimEnd() }
        $res = $v.out.Trim() | ConvertFrom-Json
        if ($ForceInvalidFirst -and $attempt -eq 1 -and $res.ok) {
            $res = [pscustomobject]@{ ok = $false; errors = @('TEST : le hook doit contenir le mot "incroyable"');
                script = (Get-Content $scriptPath -Raw -Encoding UTF8 | ConvertFrom-Json) }
            Write-Log "  (test) 1er essai rejete volontairement"
        }
        if ($res.ok) {
            Write-Log "  script valide : $($res.words) mots, environ $($res.est_seconds) s"
            Write-Result ([ordered]@{ ok = $true; script = $scriptPath; title = $res.title; words = $res.words;
                    est_seconds = $res.est_seconds; attempts = $attempt; model = $Model }) 0
        }
        $errors = @($res.errors)
        $previous = if ($res.script) { $res.script | ConvertTo-Json -Depth 10 } else { $r.out }
    }
    Write-Result ([ordered]@{ ok = $false; error = "script invalide apres $MaxAttempts essais : " + ($errors -join ' | ') }) 1
}
catch {
    Write-Result ([ordered]@{ ok = $false; error = "$($_.Exception.Message)" }) 1
}

# Function: Select and run a declared Python or Rust backend on Windows.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# Usage: vlsit_run.ps1 [--backend auto|python|rust] [--python SCRIPT.py] [--rust TOOL] -- ARGS
# Exit: backend exit code; 2 invalid launcher arguments; 3 requested backend unavailable.

$backend = 'auto'
$pythonScript = ''
$rustTool = ''
$index = 0
while ($index -lt $args.Count -and $args[$index] -ne '--') {
    if ($args[$index] -eq '--help') {
        Write-Output 'Usage: vlsit_run.ps1 [--backend auto|python|rust] [--python SCRIPT.py] [--rust TOOL] -- ARGS'
        exit 0
    }
    $option = $args[$index]
    $index++
    if ($index -ge $args.Count -or $args[$index] -eq '--') {
        [Console]::Error.WriteLine("error: missing value for $option")
        exit 2
    }
    switch -CaseSensitive ($option) {
        '--backend' { $backend = $args[$index] }
        '--python' { $pythonScript = $args[$index] }
        '--rust' { $rustTool = $args[$index] }
        default { [Console]::Error.WriteLine("error: unknown launcher option $option"); exit 2 }
    }
    $index++
}

if ($index -ge $args.Count -or $backend -cnotin @('auto', 'python', 'rust') -or
    (-not $pythonScript -and -not $rustTool) -or
    ($pythonScript -and $pythonScript -cnotmatch '\Avlsit_[a-z0-9_]+\.py\z') -or
    ($rustTool -and $rustTool -cnotmatch '\Avlsit_[a-z0-9_]+\z')) {
    [Console]::Error.WriteLine('error: expected declared backend names followed by --; see --help')
    exit 2
}
$forward = @()
if ($index + 1 -lt $args.Count) { $forward = $args[($index + 1)..($args.Count - 1)] }

if ($backend -ne 'rust' -and $pythonScript) {
    $script = Join-Path $PSScriptRoot $pythonScript
    if (Test-Path -LiteralPath $script -PathType Leaf) {
        $finder = Join-Path $PSScriptRoot 'vlsit_find_python.ps1'
        $python = & $finder
        if ($LASTEXITCODE -eq 0 -and $python) {
            [Console]::Error.WriteLine("backend: python ($python)")
            & $python $script @forward
            exit $LASTEXITCODE
        }
    }
}

if ($backend -ne 'python' -and $rustTool) {
    $machine = $env:PROCESSOR_ARCHITEW6432
    if (-not $machine) { $machine = $env:PROCESSOR_ARCHITECTURE }
    $arch = switch ($machine) {
        'AMD64' { 'x86_64' }
        'ARM64' { 'aarch64' }
    }
    if ($arch) {
        $package = $env:VLSIT_BIN_DIR
        if (-not $package) { $package = Join-Path $PSScriptRoot 'bin' }
        $binary = Join-Path (Join-Path $package "windows-$arch") "$rustTool.exe"
        if (Test-Path -LiteralPath $binary -PathType Leaf) {
            [Console]::Error.WriteLine("backend: rust ($binary)")
            & $binary @forward
            exit $LASTEXITCODE
        }
        [Console]::Error.WriteLine("Rust backend expected at $binary")
    }
}
[Console]::Error.WriteLine("error: requested backend '$backend' is unavailable; use Python 3.8+ or provide the declared native binary for this platform")
exit 3

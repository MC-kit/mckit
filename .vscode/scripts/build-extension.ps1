# Build the C++ extension with the shared CMake preset and install the
# resulting module into the project virtual environment so Python imports the
# freshly built binary.
param(
    [ValidateSet('Debug', 'Release')]
    [string] $Configuration = 'Debug',

    # Only run CMake configure (no build, no copy).
    [switch] $ConfigureOnly
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$buildDir = Join-Path $root 'build\vs2026'
$preset = $Configuration.ToLowerInvariant()

$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path $vswhere)) {
    throw "vswhere.exe not found. Is Visual Studio installed?"
}

# -all is required here: an installation that is waiting for a reboot is
# otherwise hidden from vswhere (and therefore from CMake's own detection).
$vsPath = & $vswhere -all -products * -latest -version '[18.0,19.0)' -property installationPath |
    Select-Object -First 1
if (-not $vsPath) {
    throw 'No Visual Studio installation was found.'
}
$vsPath = $vsPath.Trim()

$cmake = Join-Path $vsPath 'Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe'
if (-not (Test-Path $cmake)) {
    $cmake = (Get-Command cmake -ErrorAction Stop).Source
}

# Work around the incomplete/unregistered VS instance: CMake accepts an
# explicit instance together with a version. 18.0.0.0 is enough for CMake to
# accept any Visual Studio 18 installation.
$env:MCKIT_VS_GENERATOR_INSTANCE = "$($vsPath -replace '\\', '/'),version=18.0.0.0"

Push-Location $root
try {
    if ($ConfigureOnly -or -not (Test-Path (Join-Path $buildDir 'CMakeCache.txt'))) {
        Write-Host "Configuring with $cmake"
        & $cmake --preset windows-x64
        if ($LASTEXITCODE -ne 0) {
            exit $LASTEXITCODE
        }
        if ($ConfigureOnly) {
            return
        }
    }

    Write-Host "Building $Configuration"
    & $cmake --build --preset $preset
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }

    $configDir = Join-Path $buildDir $Configuration
    $pyd = Get-ChildItem $configDir -Filter 'geometry*.pyd' |
        Select-Object -First 1
    if (-not $pyd) {
        throw "No geometry*.pyd found in $configDir"
    }

    $dest = Join-Path $root '.venv\Lib\site-packages\mckit'
    if (-not (Test-Path $dest)) {
        throw "The virtual environment package directory was not found: $dest"
    }

    Copy-Item $pyd.FullName $dest -Force

    $pdb = Join-Path $configDir 'geometry.pdb'
    $destPdb = Join-Path $dest 'geometry.pdb'
    if (Test-Path $pdb) {
        Copy-Item $pdb $destPdb -Force
    }
    else {
        Remove-Item $destPdb -ErrorAction SilentlyContinue
    }

    Write-Host "Installed $($pyd.Name) ($Configuration) into $dest"
}
finally {
    Pop-Location
}

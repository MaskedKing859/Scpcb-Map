param(
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$webRoot = Join-Path $projectRoot "Webserver"
$distRoot = Join-Path $projectRoot "dist"
$bundlePath = Join-Path $distRoot "SCPMap"
$zipPath = Join-Path $distRoot "SCPMap-portable.zip"

foreach ($tool in @("javac", "jar", "jpackage")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "A JDK 17 or newer with $tool on PATH is required."
    }
}

foreach ($requiredPath in @(
    (Join-Path $webRoot "server.properties"),
    (Join-Path $webRoot "frontend"),
    (Join-Path $webRoot "scpcbFiles"),
    (Join-Path $webRoot "Events")
)) {
    if (-not (Test-Path -LiteralPath $requiredPath)) {
        throw "Required package input is missing: $requiredPath"
    }
}

if (-not $Force -and ((Test-Path -LiteralPath $bundlePath) -or (Test-Path -LiteralPath $zipPath))) {
    throw "Package output already exists. Use package.bat -Force to replace it."
}

$tempRoot = Join-Path $env:TEMP ("scpcb-map-package-" + [Guid]::NewGuid().ToString("N"))
$classesPath = Join-Path $tempRoot "classes"
$inputPath = Join-Path $tempRoot "input"
$imagePath = Join-Path $tempRoot "image"
$zipStagePath = Join-Path $tempRoot "SCPMap-portable.zip"
$eventSourcePath = Join-Path $webRoot "Events"

New-Item -ItemType Directory -Path $classesPath, $inputPath, $imagePath | Out-Null

try {
    $sourceDirectories = @(
        (Join-Path $webRoot "scpcbmap-core\src"),
        (Join-Path $webRoot "scpcbmap-search\src"),
        (Join-Path $webRoot "scpcbmap-webmap\src")
    )
    $sourceDirectories += Get-ChildItem -LiteralPath $eventSourcePath -Directory |
        ForEach-Object { Join-Path $_.FullName "src" } |
        Where-Object { Test-Path -LiteralPath $_ }

    $javaSources = foreach ($sourceDirectory in $sourceDirectories) {
        Get-ChildItem -LiteralPath $sourceDirectory -Filter "*.java" -File -Recurse |
            ForEach-Object { $_.FullName }
    }
    if (-not $javaSources) {
        throw "No Java sources were found."
    }

    $compileArgs = @(
        "--release", "17",
        "--add-modules", "java.desktop,jdk.httpserver",
        "-encoding", "UTF-8",
        "-d", $classesPath
    ) + @($javaSources)
    & javac @compileArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Java compilation failed with exit code $LASTEXITCODE."
    }

    $jarPath = Join-Path $inputPath "SCPMap.jar"
    & jar --create --file $jarPath --main-class "ru.sooslick.scpcb.server.ServerMain" -C $classesPath .
    if ($LASTEXITCODE -ne 0) {
        throw "JAR creation failed with exit code $LASTEXITCODE."
    }

    Copy-Item -LiteralPath (Join-Path $webRoot "server.properties") -Destination $inputPath
    Copy-Item -LiteralPath (Join-Path $webRoot "frontend") -Destination $inputPath -Recurse
    Copy-Item -LiteralPath (Join-Path $webRoot "scpcbFiles") -Destination $inputPath -Recurse
    Copy-Item -LiteralPath $eventSourcePath -Destination $inputPath -Recurse

    $jpackageArgs = @(
        "--type", "app-image",
        "--name", "SCPMap",
        "--app-version", "1.5.2",
        "--input", $inputPath,
        "--main-jar", "SCPMap.jar",
        "--main-class", "ru.sooslick.scpcb.server.ServerMain",
        "--add-modules", "java.desktop,jdk.httpserver",
        "--win-console",
        "--dest", $imagePath
    )
    & jpackage @jpackageArgs
    if ($LASTEXITCODE -ne 0) {
        throw "jpackage failed with exit code $LASTEXITCODE."
    }

    $appImagePath = Join-Path $imagePath "SCPMap"
    $startScript = "@echo off`r`ncd /d `"%~dp0app`"`r`n`"%~dp0SCPMap.exe`"`r`n"
    [System.IO.File]::WriteAllText(
        (Join-Path $appImagePath "Start-Map.bat"),
        $startScript,
        [System.Text.Encoding]::ASCII
    )
    Compress-Archive -Path (Join-Path $imagePath "*") -DestinationPath $zipStagePath -CompressionLevel Optimal

    if ($Force) {
        if (Test-Path -LiteralPath $bundlePath) {
            Remove-Item -LiteralPath $bundlePath -Recurse -Force
        }
        if (Test-Path -LiteralPath $zipPath) {
            Remove-Item -LiteralPath $zipPath -Force
        }
    }

    New-Item -ItemType Directory -Path $distRoot -Force | Out-Null
    Move-Item -LiteralPath $appImagePath -Destination $bundlePath
    Move-Item -LiteralPath $zipStagePath -Destination $zipPath

    Write-Output "Portable app: $bundlePath"
    Write-Output "ZIP package:  $zipPath"
    Write-Output "Start the server with Start-Map.bat."
    Write-Output "Open http://localhost:1499/ after it starts."
}
finally {
    if (Test-Path -LiteralPath $tempRoot) {
        Remove-Item -LiteralPath $tempRoot -Recurse -Force
    }
}

# Make the folder to upload to the backend Space (Docker).
# It copies ONLY backend/, requirements.txt, the Dockerfile and the Space README.
#     powershell -ExecutionPolicy Bypass -File tools\build_hf_backend.ps1 -OutDir $env:TEMP\lm-backend
param([Parameter(Mandatory = $true)][string]$OutDir)
$ErrorActionPreference = "Stop"

$repo = Split-Path -Parent $PSScriptRoot
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutDir).TrimEnd('\')
if (($out + '\').StartsWith($repo + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw "Choose a folder OUTSIDE the repository."
}
if ((Test-Path -LiteralPath $out) -and (Get-ChildItem -LiteralPath $out -Force)) {
    throw "The folder is not empty. Delete it or choose a new one: $out"
}
New-Item -ItemType Directory -Force $out | Out-Null

function Copy-RepoFile($relative, $target) {
    $to = Join-Path $out $target
    New-Item -ItemType Directory -Force (Split-Path -Parent $to) | Out-Null
    Copy-Item -LiteralPath (Join-Path $repo $relative) -Destination $to
}

# never copied: caches, databases, data folders, secrets, audio and models
$skip = '\\(__pycache__|data)\\|\.(pyc|db|db-journal|cact|wav|mp3|m4a|ogg|webm|mp4)$|\\\.env'
Get-ChildItem -LiteralPath (Join-Path $repo "backend") -Recurse -File -Force | ForEach-Object {
    $relative = $_.FullName.Substring($repo.Length + 1)
    if (("\" + $relative) -notmatch $skip) { Copy-RepoFile $relative $relative }
}
# the only exceptions to "no data folders": the SAMPLE clinic list the app shows, and DEMO-REAL's saved voice numbers
Copy-RepoFile "backend\data\clinics.yaml" "backend\data\clinics.yaml"
if (Test-Path (Join-Path $repo "backend\data\demo_real_voice.json")) {
    Copy-RepoFile "backend\data\demo_real_voice.json" "backend\data\demo_real_voice.json"
}

Copy-RepoFile "requirements.txt" "requirements.txt"
Copy-RepoFile "deploy\hf-backend\Dockerfile" "Dockerfile"
Copy-RepoFile "deploy\hf-backend\README.md" "README.md"

Write-Output $out

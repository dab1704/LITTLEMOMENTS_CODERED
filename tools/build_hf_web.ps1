# Build the web app and make the folder to upload to the static Space.
# It stops with an error if an intro or story video (or any audio) ends up in the output.
#     powershell -ExecutionPolicy Bypass -File tools\build_hf_web.ps1 -BackendUrl https://NAME.hf.space -OutDir $env:TEMP\lm-web
param(
    [Parameter(Mandatory = $true)][string]$BackendUrl,
    [Parameter(Mandatory = $true)][string]$OutDir
)
$ErrorActionPreference = "Stop"

if ($BackendUrl -notmatch '^https?://') { throw "BackendUrl must start with https:// (or http:// for a local test)." }
$repo = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $repo "frontend"
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutDir).TrimEnd('\')
if (($out + '\').StartsWith($repo + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw "Choose a folder OUTSIDE the repository."
}
if ((Test-Path -LiteralPath $out) -and (Get-ChildItem -LiteralPath $out -Force)) {
    throw "The folder is not empty. Delete it or choose a new one: $out"
}

$oldUrl = $env:EXPO_PUBLIC_API_URL
Push-Location $frontend
try {
    $env:EXPO_PUBLIC_API_URL = $BackendUrl.TrimEnd('/')
    if (Test-Path dist) { Remove-Item -Recurse -Force dist }
    # --clear: otherwise Metro may reuse a cached build with the old address
    npx expo export --platform web --clear | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "The web export failed." }
} finally {
    $env:EXPO_PUBLIC_API_URL = $oldUrl
    Pop-Location
}
$dist = Join-Path $frontend "dist"

# Check by name AND by content (a renamed copy has the same hash)
$licensed = @(Get-ChildItem -Path (Join-Path $frontend "assets\intro*"), (Join-Path $frontend "assets\story*") -File -ErrorAction SilentlyContinue |
    ForEach-Object { (Get-FileHash -LiteralPath $_.FullName).Hash })
$bad = @(Get-ChildItem -LiteralPath $dist -Recurse -File | Where-Object {
    $_.Name -match '^(intro|story)([._-])' -or
    $_.Extension -match '^\.(m4a|mp3|wav|ogg|db|cact)$' -or
    $licensed -contains (Get-FileHash -LiteralPath $_.FullName).Hash
})
if ($bad) { throw ("These files must not be published: " + ($bad.Name -join ", ")) }

New-Item -ItemType Directory -Force $out | Out-Null
Copy-Item -Path (Join-Path $dist "*") -Destination $out -Recurse

# Hugging Face may open /index.html, which the app would treat as an unknown screen: make it "/"
$index = Join-Path $out "index.html"
$fix = "<script>if(location.pathname.endsWith('/index.html'))history.replaceState(null,'',location.pathname.slice(0,-10)+location.search)</script>"
$html = [IO.File]::ReadAllText($index)
[IO.File]::WriteAllText($index, $html.Replace("<head>", "<head>$fix"))

$readme = "---`ntitle: LittleMoments`nsdk: static`napp_file: index.html`n---`n`n" +
    "LittleMoments web demo. Screening support, not a diagnosis. DEMO / SYNTHETIC data only: do not enter anything real.`n"
[IO.File]::WriteAllText((Join-Path $out "README.md"), $readme)

Write-Output $out

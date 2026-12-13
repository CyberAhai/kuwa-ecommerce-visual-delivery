param([string]$Root, [string]$Brand)
$ErrorActionPreference = 'Stop'
if (-not $Root) { $Root = $env:KUWA_SPEC_ROOT }
if (-not $Root) { $Root = $env:KUWA_DESIGN_RELEASE }
if (-not $Root) { $Root = Join-Path $PSScriptRoot '../rules' }
$rootPath = (Resolve-Path -LiteralPath $Root).Path
$indexPath = Join-Path $rootPath '发布索引.json'
$index = Get-Content -LiteralPath $indexPath -Encoding UTF8 -Raw | ConvertFrom-Json
if ($index.workflowVersion -ne 2) { throw 'Expected workflowVersion=2.' }
$files = @('发布索引.json') + $index.flow + @($index.standard) + $index.review + @($index.acceptance.guide, $index.acceptance.script)
if ($Brand -and $index.brands.PSObject.Properties[$Brand]) { $files += $index.brands.PSObject.Properties[$Brand].Value }
[pscustomobject]@{
    root = $rootPath
    workflowVersion = $index.workflowVersion
    files = @($files | ForEach-Object { [pscustomobject]@{ path = $_; sha256 = (Get-FileHash -LiteralPath (Join-Path $rootPath $_) -Algorithm SHA256).Hash.ToLowerInvariant() } })
} | ConvertTo-Json -Depth 6

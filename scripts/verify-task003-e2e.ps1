# Task 003 live import verification (API + worker + Compose stack must be running).
# Requires PowerShell 7+ (multipart -Form). From repo root:
#   pwsh -File .\scripts\verify-task003-e2e.ps1
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$BaseUrl = if ($env:STP_API_BASE) { $env:STP_API_BASE } else { "http://127.0.0.1:8001/api/v1" }
$FixtureDir = Join-Path $PSScriptRoot "..\tests\fixtures\acceptance\python-fastapi" | Resolve-Path
$ZipPath = Join-Path $env:TEMP "stp-python-fastapi-acceptance.zip"
$Email = "task003-verify-$([Guid]::NewGuid().ToString('N').Substring(0, 10))@example.com"
$Password = "CorrectHorseBattery1!"

if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $FixtureDir "*") -DestinationPath $ZipPath

$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession

function Invoke-StpJson {
    param(
        [string]$Method,
        [string]$Path,
        [object]$Body = $null
    )
    $uri = "$BaseUrl$Path"
    $params = @{
        Uri         = $uri
        Method      = $Method
        WebSession  = $session
        ContentType = "application/json"
    }
    if ($null -ne $Body) {
        $params.Body = ($Body | ConvertTo-Json -Depth 6)
    }
    return Invoke-RestMethod @params
}

Write-Host "== Register =="
$user = Invoke-StpJson -Method POST -Path "/auth/register" -Body @{
    email        = $Email
    password     = $Password
    display_name = "Task 003 Verification"
}
$user | ConvertTo-Json -Compress | Write-Host

Write-Host "== Workspace + project =="
$workspace = Invoke-StpJson -Method POST -Path "/workspaces" -Body @{
    name        = "Task 003 verification"
    description = "Live ZIP import"
}
$project = Invoke-StpJson -Method POST -Path "/workspaces/$($workspace.id)/projects" -Body @{
    name        = "Python FastAPI acceptance"
    description = "From tests/fixtures/acceptance/python-fastapi"
    primary_language = "Python"
}
$ws = $workspace.id
$projectId = $project.id

Write-Host "== ZIP upload =="
$uploadUri = "$BaseUrl/workspaces/$ws/projects/$projectId/imports/zip"
$upload = Invoke-RestMethod -Uri $uploadUri -Method POST -WebSession $session -Form @{
    file = Get-Item -LiteralPath $ZipPath
}
$importId = $upload.id
$upload | ConvertTo-Json -Depth 4 | Write-Host

Write-Host "== Poll import (max 120s) =="
$deadline = (Get-Date).AddSeconds(120)
$final = $null
do {
    Start-Sleep -Seconds 2
    $final = Invoke-StpJson -Method GET -Path "/workspaces/$ws/projects/$projectId/imports/$importId"
    Write-Host ("  status={0} step={1} message={2}" -f $final.status, $final.progress_step, $final.progress_message)
} while (
    $final.status -notin @("completed", "failed", "cancelled") -and (Get-Date) -lt $deadline
)

if ($final.status -ne "completed") {
    Write-Error "Import did not complete successfully: $($final | ConvertTo-Json -Depth 4)"
}

Write-Host "== Versions + discovery =="
$versions = Invoke-StpJson -Method GET -Path "/workspaces/$ws/projects/$projectId/imports/versions"
$versions | ConvertTo-Json -Depth 3 | Write-Host
$versionId = $versions[0].id
$detail = Invoke-StpJson -Method GET -Path "/workspaces/$ws/projects/$projectId/imports/versions/$versionId"
Write-Host "Finding count: $($detail.findings.Count)"
$detail.findings | Select-Object category, title, value, source_file, confidence | Format-Table -AutoSize

$fastapiHit = $detail.findings | Where-Object { $_.title -match "FastAPI" -or $_.value -match "fastapi" }
if (-not $fastapiHit) {
    Write-Warning "Expected FastAPI-related finding; review findings table above."
}

Write-Host "== SUCCESS: import $($importId) completed; version $($versions[0].label) =="
Write-Host "Technical inventory URL (web): http://localhost:5173/w/$ws/projects/$projectId/discovery"
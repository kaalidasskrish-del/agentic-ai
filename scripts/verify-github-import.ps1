# Verifies GitHub import against a running API, worker, and Compose stack.
# Public repo test uses no PAT. Private test requires STP_GITHUB_PAT (never echoed).
param(
  [string]$PublicRepo = "octocat/Hello-World",
  [string]$ApiBase = "http://127.0.0.1:8001/api/v1"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Invoke-StpJson {
    param([string]$Method, [string]$Path, [object]$Body = $null)
    $params = @{
        Uri        = "$ApiBase$Path"
        Method     = $Method
        WebSession = $script:Session
        ContentType = "application/json"
    }
    if ($null -ne $Body) {
        $params.Body = ($Body | ConvertTo-Json -Depth 4)
    }
    return Invoke-RestMethod @params
}

$email = "github-verify-$([Guid]::NewGuid().ToString('N').Substring(0, 8))@example.com"
$password = "CorrectHorseBattery1!"
$script:Session = New-Object Microsoft.PowerShell.Commands.WebRequestSession

Write-Host "== Register =="
Invoke-StpJson -Method POST -Path "/auth/register" -Body @{
    email        = $email
    password     = $password
    display_name = "GitHub verification"
} | Out-Null

$ws = (Invoke-StpJson -Method POST -Path "/workspaces" -Body @{
    name = "GitHub verify workspace"
}).id
$project = (Invoke-StpJson -Method POST -Path "/workspaces/$ws/projects" -Body @{
    name = "GitHub import target"
}).id

Write-Host "== Public GitHub import (no PAT) =="
$publicImport = Invoke-StpJson -Method POST -Path "/workspaces/$ws/projects/$project/imports/github" -Body @{
    repository = $PublicRepo
}
Write-Host "Import id: $($publicImport.id) status: $($publicImport.status)"

$deadline = (Get-Date).AddMinutes(5)
do {
    Start-Sleep -Seconds 3
    $status = Invoke-StpJson -Method GET -Path "/workspaces/$ws/projects/$project/imports/$($publicImport.id)"
    Write-Host ("  {0} {1}" -f $status.status, $status.progress_message)
} while ($status.status -notin @("completed", "failed", "cancelled") -and (Get-Date) -lt $deadline)

if ($status.status -ne "completed") {
    throw "Public GitHub import did not complete: $($status | ConvertTo-Json -Depth 3)"
}
Write-Host "PUBLIC GITHUB IMPORT: PASS"

if (-not $env:STP_GITHUB_PAT) {
    Write-Host "PRIVATE GITHUB IMPORT: NOT RUN (set STP_GITHUB_PAT and re-run)"
    exit 0
}

Write-Host "== Connect PAT for private repo test =="
Invoke-StpJson -Method POST -Path "/github/connection" -Body @{
    access_token = $env:STP_GITHUB_PAT
} | Out-Null

$privateRepo = $env:STP_GITHUB_PRIVATE_REPO
if (-not $privateRepo) {
    Write-Host "PRIVATE GITHUB IMPORT: NOT RUN (set STP_GITHUB_PRIVATE_REPO=owner/repo)"
    exit 0
}

$privateImport = Invoke-StpJson -Method POST -Path "/workspaces/$ws/projects/$project/imports/github" -Body @{
    repository = $privateRepo
}
$deadline = (Get-Date).AddMinutes(5)
do {
    Start-Sleep -Seconds 3
    $status = Invoke-StpJson -Method GET -Path "/workspaces/$ws/projects/$project/imports/$($privateImport.id)"
    Write-Host ("  private {0} {1}" -f $status.status, $status.progress_message)
} while ($status.status -notin @("completed", "failed", "cancelled") -and (Get-Date) -lt $deadline)

if ($status.status -ne "completed") {
    throw "Private GitHub import did not complete."
}
Write-Host "PRIVATE GITHUB IMPORT: PASS"
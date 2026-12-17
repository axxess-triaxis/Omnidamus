# Checks a deployed app: health is open, an unsigned call is refused, a signed-in call gets a decision.
param([Parameter(Mandatory)][string]$Url, [Parameter(Mandatory)][string]$ClientId)
$ErrorActionPreference = 'Stop'
$body = @{ conversation_id = 'smoke-1'; channel = 'whatsapp'; from_address = '+15550001111'
  body = 'Can we move the demo to 3pm on Friday?' } | ConvertTo-Json

$health = Invoke-WebRequest "$Url/health" -TimeoutSec 120 -MaximumRetryCount 5 -RetryIntervalSec 10
if ($health.StatusCode -ne 200) { throw "health returned $($health.StatusCode)" }
$open = Invoke-WebRequest "$Url/decide" -Method Post -Body $body -ContentType application/json -SkipHttpErrorCheck
if ($open.StatusCode -ne 401) { throw "an unsigned call returned $($open.StatusCode), expected 401" }

$token = az account get-access-token --scope "api://$ClientId/access_as_user" --query accessToken -o tsv
if ($LASTEXITCODE -ne 0) { throw 'could not get a token' }
$timer = [Diagnostics.Stopwatch]::StartNew()
$decision = Invoke-RestMethod "$Url/decide" -Method Post -Body $body -ContentType application/json -Headers @{ Authorization = "Bearer $token" } -TimeoutSec 120
if (-not $decision.reply_text) { throw 'no decision came back' }
Write-Host "Passed: health 200, unsigned 401, signed-in decision in $($timer.ElapsedMilliseconds) ms on $($decision.reply_channel)"

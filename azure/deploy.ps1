# Deploys Omnidamus to Azure. Shows every change first and asks before creating anything.
#   az login
#   ./azure/deploy.ps1 -ImageTag <commit sha> -AlertEmail you@example.com -MonthlyBudget 35
# Remove everything again: ./azure/deploy.ps1 -Destroy
[CmdletBinding()]
param(
  [string]$ImageTag,
  [string]$AlertEmail,
  [int]$MonthlyBudget,
  [string]$ResourceGroup = 'rg-omnidamus',
  [string]$Location = 'southindia',
  [switch]$Destroy
)
$ErrorActionPreference = 'Stop'
$AppName = 'omnidamus-azure'
$AzureCli = '04b07795-8ddb-461a-bbee-02f9e1bf7b46'
$RoleId = '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'

function Invoke-Az {
  $out = & az @args
  if ($LASTEXITCODE -ne 0) { throw "az $($args[0..2] -join ' ') failed" }
  $out
}
function Confirm-Step([string]$Question) {
  if ((Read-Host "$Question Type yes to continue") -ne 'yes') { throw 'Stopped. Nothing further was changed.' }
}

$account = Invoke-Az account show -o json | ConvertFrom-Json
Write-Host "Subscription: $($account.name) ($($account.state))"

if ($Destroy) {
  Invoke-Az resource list -g $ResourceGroup --query '[].{name:name,type:type}' -o table
  Confirm-Step "Permanently delete resource group $ResourceGroup and everything listed above?"
  Invoke-Az group delete -n $ResourceGroup --yes
  Write-Host "Deleted. The app registration '$AppName' is free and was left in place. The Azure OpenAI account"
  Write-Host 'stays recoverable for a while (soft delete); see az cognitiveservices account list-deleted.'
  return
}
if (-not $ImageTag -or $ImageTag -eq 'latest' -or -not $AlertEmail -or $MonthlyBudget -lt 1) {
  throw 'Pass -ImageTag (a commit sha, not latest), -AlertEmail and -MonthlyBudget (at least 1).'
}

$role = Invoke-Az role definition list --name 'Cognitive Services OpenAI User' --query '[0].name' -o tsv
if ($role -ne $RoleId) { throw "The role ID in main.bicep is wrong: Azure says $role" }

Confirm-Step "Register the resource providers, create resource group $ResourceGroup in $Location and an Entra app registration (all free)?"
foreach ($ns in 'Microsoft.App', 'Microsoft.Network', 'Microsoft.OperationalInsights', 'Microsoft.CognitiveServices', 'Microsoft.ManagedIdentity', 'Microsoft.Consumption') {
  Invoke-Az provider register --namespace $ns --wait | Out-Null
}
Invoke-Az group create -n $ResourceGroup -l $Location --tags project=omnidamus | Out-Null

# The app registration has no secret: it only names the audience callers ask a token for.
$client = Invoke-Az ad app list --display-name $AppName --query '[0].appId' -o tsv
if (-not $client) {
  $client = Invoke-Az ad app create --display-name $AppName --sign-in-audience AzureADMyOrg --query appId -o tsv
}
$object = Invoke-Az ad app show --id $client --query id -o tsv
$scope = Invoke-Az ad app show --id $client --query "api.oauth2PermissionScopes[?value=='access_as_user'].id | [0]" -o tsv
$new = -not $scope
if ($new) { $scope = [guid]::NewGuid().ToString() }
$scopes = @{ requestedAccessTokenVersion = 2; oauth2PermissionScopes = @(@{
      id = $scope; value = 'access_as_user'; type = 'User'; isEnabled = $true
      adminConsentDisplayName = 'Call Omnidamus'; adminConsentDescription = 'Call Omnidamus as the signed-in user'
      userConsentDisplayName = 'Call Omnidamus'; userConsentDescription = 'Call Omnidamus as you' }) }
$file = New-TemporaryFile
try {
  # Two calls: a client can be pre-authorized only for a scope that already exists.
  $steps = @(@{ identifierUris = @("api://$client"); api = $scopes })
  $steps += @{ api = $scopes + @{ preAuthorizedApplications = @(@{ appId = $AzureCli; delegatedPermissionIds = @($scope) }) } }
  if (-not $new) { $steps = @($steps[1]) }
  foreach ($body in $steps) {
    $body | ConvertTo-Json -Depth 6 | Set-Content $file -Encoding utf8NoBOM
    Invoke-Az rest --method PATCH --url "https://graph.microsoft.com/v1.0/applications/$object" --headers Content-Type=application/json --body "@$file" | Out-Null
  }
} finally { Remove-Item $file }
if (-not (Invoke-Az ad sp list --filter "appId eq '$client'" --query '[0].id' -o tsv)) { Invoke-Az ad sp create --id $client | Out-Null }
$me = Invoke-Az ad signed-in-user show --query id -o tsv

$params = @("image=ghcr.io/axxess-triaxis/omnidamus-azure:$ImageTag", "location=$Location", "authClientId=$client",
  "allowedPrincipalIds=[`"$me`"]", "alertEmail=$AlertEmail", "monthlyBudget=$MonthlyBudget")
$template = Join-Path $PSScriptRoot 'main.bicep'
Invoke-Az deployment group what-if -g $ResourceGroup -f $template -p @params
Confirm-Step 'Create the resources above? The network costs about US$0.035 an hour (US$25 a month) until removed, plus model calls and logs.'
$url = Invoke-Az deployment group create -g $ResourceGroup -n omnidamus -f $template -p @params --query properties.outputs.url.value -o tsv

Write-Host "Deployed: $url"
& (Join-Path $PSScriptRoot 'smoke.ps1') -Url $url -ClientId $client

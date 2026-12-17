# Omnidamus on Azure

The routing agent, unchanged, on Azure Container Apps with Azure OpenAI. It returns a decision for one message. It
does not send messages or store conversations: the AWS Lambda remains the only customer-facing deployment.

**Status: built, not deployed yet.**

```mermaid
flowchart LR
  Caller -- Entra ID token --> Auth[Container Apps sign-in]
  Auth --> App[Omnidamus container]
  App -- managed identity --> Model[Azure OpenAI]
  App --> Logs[Log Analytics]
```

## How it maps to the AWS version

| Job | AWS | Azure |
|---|---|---|
| Run the code | Lambda, container image | Container Apps, scales to zero |
| Model | Amazon Bedrock | Azure OpenAI, v1 API |
| App's access to the model | IAM role | Managed identity, one role on one account |
| Who may call it | SNS signatures, API key for `/start` | Entra ID sign-in, named users only |
| Image registry | ECR | GitHub Container Registry |
| Infrastructure as code | SAM | Bicep |
| Logs | CloudWatch | Log Analytics, 30 days, 1 GB a day cap |
| Conversation store | DynamoDB | Not built |

There are no API keys: key sign-in is switched off on the Azure OpenAI account.

## Deploy

1. Run the **Azure image** workflow. Note the commit tag in its summary.
2. Make the `omnidamus-azure` package public in GitHub, once. Container Apps pulls it without a password.
3. Run `az login`, then:

```powershell
./azure/deploy.ps1 -ImageTag <commit sha> -AlertEmail <you> -MonthlyBudget 10
```

The script shows every change and waits for `yes`, then runs `azure/smoke.ps1`.

## Cost

Compute is free at zero replicas, and Container Apps includes a monthly free grant. Model calls and logs are billed by
use. Model capacity is limited to 10,000 tokens a minute. The budget sends an email; it does **not** stop spending.

## Remove

```powershell
./azure/deploy.ps1 -Destroy
```

## Not verified yet

- The deployment itself, the Entra ID sign-in rules and the model's structured output on Azure
- Availability of every resource type in `southindia`, and the model quota on a new subscription

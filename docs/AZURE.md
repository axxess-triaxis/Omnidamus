# Omnidamus on Azure

The routing agent, unchanged, on Azure Container Apps with Azure OpenAI. It returns a decision for one message. It
does not send messages or store conversations: the AWS Lambda remains the only customer-facing deployment.

**Status: built, not deployed yet.**

```mermaid
flowchart LR
  Caller -- Entra ID token --> Auth[Container Apps sign-in]
  Auth --> App[Omnidamus container]
  App -- managed identity, private subnet only --> Model[Azure OpenAI]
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

There are no API keys: key sign-in is switched off on the Azure OpenAI account. The account also refuses every network
except the app's subnet, through a service endpoint. Its `publicNetworkAccess` stays `Enabled` because that is the
setting for "selected networks"; the default rule is deny. Scanners may still flag it. The Azure portal's playground and
calls from a laptop are refused too.

## Deploy

1. Run the **Azure image** workflow. Note the commit tag in its summary.
2. Make the `omnidamus-azure` package public in GitHub, once. Container Apps pulls it without a password.
3. Run `az login`, then:

```powershell
./azure/deploy.ps1 -ImageTag <commit sha> -AlertEmail <you> -MonthlyBudget 35
```

The script shows every change and waits for `yes`, then runs `azure/smoke.ps1`.

## Cost

| Item | When it is charged | Price |
|---|---|---|
| Load balancer and two public IPs, needed by the private network | Always, even when idle | About US$0.035 an hour: US$0.84 a day, US$25 a month |
| App compute | Only while handling requests | Free monthly grant, then by the second |
| Model calls and logs | By use | Model capped at 10,000 tokens a minute, logs at 1 GB a day |

List prices from Azure's retail price feed, 17 December 2026. To keep the cost near zero, deploy for a demo and remove
it afterwards. The budget sends an email; it does **not** stop spending.

## Remove

```powershell
./azure/deploy.ps1 -Destroy
```

## Not verified yet

- The deployment itself, the Entra ID sign-in rules and the model's structured output on Azure
- The service endpoint on the Container Apps subnet: Microsoft's pages describe each part, not this combination
- Availability of every resource type in `southindia`, and the model quota on a new subscription

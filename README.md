# E-commerce support agent on AWS Lambda

Ask about an order, then ask a follow-up without repeating the order number.
The Python Lambda handler authenticates the shopper, loads their last five
exchanges and calls a LangChain agent powered by Gemini. Read-only tools
query fictional store records in SQLite. The handler saves each successful
question, reply, UTC timestamp and list of tool names.

[Run the offline demo](#try-it-offline) · [Estimate costs](#what-1000-questions-could-cost) · [Deploy to AWS Lambda](#deploy-to-aws-lambda)

## Why this project is useful

A shopper asks, “Can I still return my keyboard?” A generic FAQ can explain
the return policy. This agent can also check when that shopper received the
keyboard and give the actual return deadline.

| Customer question | What the agent checks | What the shopper gets |
| --- | --- | --- |
| Where are my headphones? | `get_my_orders` | Carrier, tracking number and estimated delivery |
| Where is my refund? How long will it take? | `get_my_orders` and `get_store_policies` | Refund amount, payment method, status and expected processing time |
| What do I need to do for ticket T-502? | `get_my_tickets` | The latest request from support, such as attaching a photo |

These lookups can save shoppers a wait and reduce repetitive work for support
staff. The agent can explain how to request a refund but cannot issue one.
To evaluate a pilot, track how often customers get a correct answer without
contacting support again, and compare the cost per resolved case.

## Why costs can stay low

- **No idle application server.** API Gateway receives each request. Lambda
  runs the Python handler on demand and bills for invocations and execution
  time, including time spent waiting for Gemini.
- **No dedicated database server for this demo.** SQLite runs inside Lambda
  using the bundled sample records. DynamoDB charges on demand for chat
  history reads and writes, plus storage.
- **Limited chat context.** The handler loads at most five previous exchanges
  for each shopper. A long conversation does not send the entire transcript
  to Gemini every time. Large catalog results and repeated model calls can
  still increase costs.

### What 1,000 questions could cost

**About $9.13 in this example, including $9.00 for Gemini.** This is a
planning estimate in USD for 1,000 successful `POST /chat` requests in
`us-east-1` (N. Virginia), before free tiers or credits. It is not a measured
bill. The offline demo makes no paid API calls.

| Component and official rates | Example usage | Estimated cost |
| --- | --- | ---: |
| [Lambda](https://aws.amazon.com/lambda/pricing/) | 1,000 × 1.5 GB × 5 billed seconds × $0.0000166667 per GB-second, plus $0.20 per million invocations | $0.1252 |
| [API Gateway HTTP API](https://aws.amazon.com/api-gateway/pricing/) | 1,000 small requests at $1 per million | $0.0010 |
| [DynamoDB](https://aws.amazon.com/dynamodb/pricing/) | 1,000 read units at $0.125 per million and 1,000 write units at $0.625 per million | $0.00075 |
| [Gemini Hydrogen](https://ai.google.dev/gemini-api/docs/pricing#gemini-4-hydrogen) input | 4 million tokens at $1.50 per million | $6.00 |
| Gemini Hydrogen output | 400,000 tokens at $7.50 per million | $3.00 |

The example assumes **4,000 input and 400 billable output tokens per question**
across all model calls, including tool definitions, tool results, repeated
context and any thinking tokens. A single question can require one model call
to select tools and another to answer. The DynamoDB estimate assumes one
strongly consistent query reading up to 4 KB and one write of up to 1 KB per
turn. Larger items use more units.

For a realistic budget, replace these assumptions with Lambda billed duration
from CloudWatch and token usage from Google AI Studio. Allow for logs, stored
history, deployment artifacts, data transfer, retries, extra API calls and
taxes. Check current regional rates and monitor AWS and Google spending
separately. The five-turn context limit does not delete old history.

## Try it offline

Use Python 3.12+ in PowerShell. If you have already set up the project
environment, activate it and skip the install.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python demo.py
python -m unittest discover -s tests -v
```

The demo substitutes scripted responses for Gemini. It runs the
actual handler, LangChain tool calls and history endpoint against temporary
SQLite data, then discards the conversation. It needs no API key or AWS account.

> **Asha** — Where is my refund for ORD-1003?  
> **Agent** — Your INR 1299 refund for Canvas backpack is processing via UPI.  
> **Asha** — How long does it take?  
> **Agent** — After approval, refunds take 5-7 business days to reach the original payment method. Contact support with the order number if overdue.

## Explore the sample store

The token selects the shopper. Never pass an account ID in the request.
Use different random tokens for the two accounts. An empty second token
disables Kabir's account. Duplicate tokens are rejected.

| Shopper | Token setting | Example questions |
| --- | --- | --- |
| Asha (C001) | `API_BEARER_TOKEN` | Where are my headphones? What is the tracking number for ORD-1001? |
| Asha | Same | Can I exchange the shoes in ORD-1002? Can I change the address on ORD-1004? |
| Asha | Same | What happened to ticket T-501? How many reward points do I have? |
| Kabir (C002) | `SECOND_CUSTOMER_TOKEN` | Is my keyboard still eligible for return? What does ticket T-502 need? |
| Kabir | Same | Was ORD-2002 refunded? Why is ORD-2003 pending? |

[demo_store.sql](demo_store.sql) contains two customers, seven orders, two
support tickets and the store policies. Dates are relative to the day of
each lookup. This is a rolling snapshot, so orders never advance on their own.
Edit the seed and restart the function to change examples.

- `get_my_orders`, `get_my_profile` and `get_my_tickets` filter by the authenticated
  customer. The model cannot select another shopper or submit SQL.
- `get_store_policies` covers shipping, returns, refunds, address changes,
  invoices, payments, delivery problems, rewards, account help and warranties.
- The separate DummyJSON product tools still support searches, categories,
  listings and product reviews. Catalog prices and stock do not represent purchases.
- For changes, disputes or missing information, the agent explains self-service
  steps or how to contact a human. The example store menus are fictional.
  No order changes, ticket creation, live transfers or payments occur.

## Chat with Gemini locally

For a live chat without Docker, copy `.env.example` to `.env` and set
`GEMINI_API_KEY`, `API_BEARER_TOKEN` and optionally `SECOND_CUSTOMER_TOKEN`.
The default model is `gemini-4-hydrogen`. Use dummy questions only.
Gemini receives recent chat messages and tool results and may charge for use.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Fill in .env before continuing.
python demo.py --live asha
# Or, with SECOND_CUSTOMER_TOKEN configured
python demo.py --live kabir
```

Direct Python invocations store history in `demo-store-history.sqlite3` in
the system temporary directory. Override `HISTORY_DB` to use a different file.
Each demo shopper has one conversation across calls. Changing a token keeps the
history associated with that shopper.

## HTTP API

| Route | Authentication | Result |
| --- | --- | --- |
| `GET /health` | Public | `{"status":"ok"}` |
| `POST /chat` | Bearer | Send `{"message":"..."}` and receive `{"response":"..."}` |
| `GET /history` | Bearer | `{"history":[...]}` with up to five exchanges, oldest first |

For local HTTP testing, install AWS SAM CLI and Docker, copy
`local-env.example.json` to `local-env.json` and fill in the keys and tokens.
Leave `HISTORY_TABLE` empty for SQLite. Use a warm container to keep local
history between requests. Recreating the container resets it.

```powershell
sam build --use-container
sam local start-api --warm-containers EAGER `
    --env-vars local-env.json `
    --parameter-overrides "GeminiApiKey=local-placeholder ApiBearerToken=local-placeholder-token-with-32-chars"
```

In another PowerShell window, run the following with your local token.

```powershell
$base = "http://127.0.0.1:3000"
$headers = @{ Authorization = "Bearer replace-with-your-token" }
Invoke-RestMethod -Method Post -Uri "$base/chat" -Headers $headers `
    -ContentType "application/json" `
    -Body (@{ message = "Where is ORD-1001?" } | ConvertTo-Json)
(Invoke-RestMethod -Uri "$base/history" -Headers $headers).history
```

## Deploy to AWS Lambda

[AWS SAM](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/using-sam-cli-deploy.html)
uses [template.yaml](template.yaml) to create the Python 3.12 Lambda function,
API Gateway HTTP API, DynamoDB history table, access logs and execution role
in one CloudFormation stack. The role grants the function `Query` and
`PutItem` on the history table. The sample store stays in SQLite.

### 1. Check the tools and AWS account

Install [AWS CLI v2](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html),
[AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html)
and [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/).
On Windows, use the SAM MSI installer and reopen PowerShell. Start Docker
Desktop with Linux containers. Run the commands below from the directory
containing `template.yaml` in the same PowerShell session.

```powershell
aws --version
sam --version
docker info --format '{{.OSType}}'
$stack = "ecommerce-support-demo"
$region = "us-east-1"
```

Use an AWS profile with permission to deploy the stack, create its IAM role
and upload build artifacts to S3. If your organization uses
[IAM Identity Center](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html),
configure a profile with `aws configure sso`, then run
`aws sso login --profile your-profile` and set `$env:AWS_PROFILE = "your-profile"`.
If your default profile is already configured, skip that setup.

```powershell
aws sts get-caller-identity --region $region
```

Check the account and role before continuing. Obtain a
[Gemini API key](https://aistudio.google.com/apikey) and generate a separate
random token of at least 32 characters for each enabled shopper. Store them
in a password manager.

### 2. Validate and build the Lambda package

The template uses `CodeUri: .`. Build from a clean folder containing only
the runtime files so local credentials, chat data and the Windows virtual
environment stay out of the deployment. Docker builds Linux dependencies.
Repeat this block after editing the application.

```powershell
sam validate --lint --template-file template.yaml --region $region
if ($LASTEXITCODE -ne 0) { throw "Template validation failed" }

$src = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
$files = "template.yaml", "requirements.txt", "agent.py", "support.py", "history.py", "demo_store.sql"
Copy-Item -LiteralPath $files -Destination $src.FullName -ErrorAction Stop
sam build --use-container --template-file (Join-Path $src.FullName "template.yaml")
if ($LASTEXITCODE -ne 0) { throw "SAM build failed" }
```

### 3. Deploy the stack

```powershell
sam deploy --guided --stack-name $stack --region $region --template-file .aws-sam/build/template.yaml
```

| Guided prompt | What to enter |
| --- | --- |
| Stack name and Region | Keep the values above or use your chosen stack and Region consistently |
| `GeminiApiKey` | Your Gemini key |
| `ApiBearerToken` | Asha's random token |
| `SecondCustomerToken` | Kabir's distinct token, or leave blank to disable his account |
| Confirm changes before deploy | Yes, then review the proposed resources |
| Allow SAM CLI IAM role creation | Yes, if authorized to create the function role |
| Allow endpoints without API Gateway authorization | Accept only for this public demo. Lambda checks bearer tokens on `/chat` and `/history`. `/health` is public |
| Save arguments to a configuration file | Choose No for this walkthrough to avoid saving local deployment settings |

Review the change set and confirm deployment. Wait for CloudFormation to
finish. Use the same stack name and Region for updates.

### 4. Test the deployed API

Read the `ChatApiUrl` stack output and enter Asha's token when prompted.
The chat request calls Gemini and may incur charges.

```powershell
$chatUrl = aws cloudformation describe-stacks --stack-name $stack --region $region `
    --query "Stacks[0].Outputs[?OutputKey=='ChatApiUrl'].OutputValue | [0]" --output text
if (-not $chatUrl -or $chatUrl -eq "None") { throw "Check the stack name, Region and deployment status" }
$base = $chatUrl -replace '/chat$', ''
Invoke-RestMethod -Uri "$base/health"

$token = Read-Host "Asha's bearer token" -AsSecureString
$headers = @{ Authorization = "Bearer " + ([pscredential]::new("asha", $token)).GetNetworkCredential().Password }
$body = @{ message = "Where is my order ORD-1001?" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri $chatUrl -Headers $headers -ContentType "application/json" -Body $body
(Invoke-RestMethod -Uri "$base/history" -Headers $headers).history
```

Expect `status = ok`, a reply about the headphones in transit, and a history
entry containing the question, reply and tool names. Health alone only
confirms that the handler responds.

If you get **401**, check the shopper token. For **502** or **503**, inspect
the function logs, Gemini key, model access and DynamoDB permissions. The
template sets a 28-second Lambda timeout.

```powershell
sam logs --name AgentFunction --stack-name $stack --region $region --tail
```

### 5. Remove the demo when finished

The [SAM delete command](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-cli-command-reference-sam-delete.html)
removes the stack, **including its DynamoDB conversation history**. Save
anything you need first and verify the stack name before confirming.

```powershell
sam delete --stack-name $stack --region $region
```

## Before using real customer data

Keep credentials and local environment files private. This demo uses static
tokens and stores chat text in plaintext at the application level. Before using
real customer data, integrate verified per-user identities, configure retention
and redaction, and review what is sent to the model. Keep the read-only tools
separate from any future workflow that authorizes account changes.

# E-commerce support agent on AWS Lambda

**Parcelly** is a demo AI support agent for an online store. Shoppers can track an order, check a refund or follow up on a ticket in one chat. It uses fictional customer records and store policies so you can test the full conversation on AWS.

![Asha tracks ORD-1001 in 12 steps, from her browser through API Gateway, Lambda, Gemini and DynamoDB to the final reply.](docs/architecture/parcelly-request-flow.gif)

[Deploy with the AWS console](AWS-CONSOLE.md) · [View AWS screenshots](#aws-screenshots)

![Asha asks about ORD-1001. Parcelly shows the carrier, tracking number and estimated delivery date alongside her four orders.](docs/images/customer.png)

## Why use an AI agent?

A shopper might ask “Where’s my refund?” and then “How long will it take?” Answering the first question requires an order lookup. The second depends on what the shopper meant by “it” and which store policy applies.

> **Asha** — Where’s my refund for ORD-1003?<br>
> **Parcelly** — Your return was approved. The ₹1,299 refund to your original UPI payment method is processing.
>
> **Asha** — How long will it take?<br>
> **Parcelly** — Refunds usually take 5–7 business days after approval. If it’s been longer, contact support with order number ORD-1003.

Gemini uses the recent chat to understand the follow-up. It can ask Lambda to run `get_my_orders` for Asha’s refund status and `get_store_policies` for the timeframe.

- **Shoppers** can ask in their own words and get a next step without repeating the order number or searching the help center.
- **Support teams** can spend less time on routine status checks and focus on exceptions, such as a refund that’s overdue.
- **Developers** can inspect the saved question, reply and tool names in DynamoDB to see which lookups the agent used.

## What to ask

| Shopper | Question | What to expect from the demo data |
| --- | --- | --- |
| Asha | Where are my headphones? | In transit with SwiftParcel, tracking number `SP-88241` |
| Asha | Can I change the delivery address for ORD-1004? | The charger is still processing. Go to **My orders → Manage**. |
| Kabir | Can I still return my keyboard? | The standard 14-day return window has passed. |
| Kabir | What do I need to do for ticket T-502? | Attach a photo of the faulty key in **Help → My cases**. |

**What stays under human control?** The agent can explain store policies and point shoppers to support. Its tools can only read store records. It cannot change an order, issue a refund, create a ticket or contact a person on the shopper’s behalf.

## AWS architecture

![Parcelly routes browser requests through API Gateway to Lambda, which calls Gemini and queries DynamoDB. IAM controls access and CloudWatch collects logs.](docs/architecture/parcelly-aws.png)

### What happens when a shopper sends a message?

1. **API Gateway** forwards the browser’s `POST /chat` request to the Python Lambda function.
2. **Lambda** verifies the shopper’s token, limits customer lookups to that account and loads up to five recent exchanges from DynamoDB.
3. **Gemini** chooses the tools it needs. Lambda runs them through LangChain and sends the results back to Gemini to write the reply.
4. **Lambda** saves the question, reply, timestamp and tool names in DynamoDB, then returns the answer through API Gateway.

To check the refund example, open Asha’s latest chat records under `C001` in DynamoDB. Compare `data.question` and `data.reply` with the tool names in `data.tools`.

### Why run it on Lambda?

The demo handles requests as they arrive, so there’s no dedicated chat server to keep running between tests. DynamoDB uses on-demand capacity. This suits occasional traffic, but AWS usage and Gemini calls can still incur charges.

## AWS screenshots

<details>
<summary><strong>API Gateway and Lambda</strong> · How requests reach the agent</summary>

The five routes serve the website, health check, shopper account, chat and history.

![API Gateway routes for parcelly-http with a Lambda integration on each route](docs/images/api_gateway.png)

The `parcelly-support` function uses `console_app.handler` to serve the page and handle API requests.

![Lambda function overview with console_app.py and index.html in the deployment package](docs/images/lambda_func.png)

</details>

<details>
<summary><strong>DynamoDB and IAM</strong> · Sample records and permissions</summary>

The initial store contains two shoppers, seven orders, two tickets and eleven policies. Successful conversations add new records.

![DynamoDB showing 22 items in ParcellyDemo, including Kabir’s orders and profile](docs/images/dynamo_table.png)

The Lambda execution role combines basic logging permissions with a [table policy](table-policy.json) for `Query` and `PutItem`.

![IAM execution role with AWSLambdaBasicExecutionRole and the ParcellyDemoTable inline policy](docs/images/iam_role.png)

</details>

<details>
<summary><strong>CloudWatch</strong> · Inspecting a failed chat request</summary>

The Lambda report shows how long each invocation took and how much memory it used.

![CloudWatch log events showing Lambda request IDs, duration and memory usage](docs/images/new_cloudwatch_logs.png)

A completed invocation can still return an HTTP 502 to the shopper. Filtering for `"Support request failed"` revealed a `GoogleAPIError` during testing.

![CloudWatch search results with a GoogleAPIError in the expanded log entry](docs/images/cloudwatch_logs.png)

</details>

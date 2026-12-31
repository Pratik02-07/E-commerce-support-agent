# Deploy Parcelly manually in the AWS console

Use **parcelly-lambda.zip** as downloaded. It contains the Python 3.12 x86_64
Linux packages, Lambda code, store seed and static HTML. You do not need SAM,
Docker, the AWS CLI, a layer or a separate web host. The ZIP uses the AWS
runtime's boto3 SDK. Use one Region for every resource. The examples use
Asia Pacific (Mumbai), `ap-south-1`.

Open [index.html](index.html) directly in a browser to try an offline preview.
It shows sample products and scripted replies. The HTTPS version uses the
API on the same host. The signed-out product list is illustrative. Signing
in replaces it with the shopper's DynamoDB orders.

**Request flow** — Browser → API Gateway HTTP API → Lambda → Gemini and DynamoDB.
Lambda serves the static page at `GET /`. It checks the shopper's bearer
token for `GET /account`, `POST /chat` and `GET /history`. The health check
is public. The model's tools can look up store records but cannot change orders.

## 1. Create the table

In [DynamoDB](https://ap-south-1.console.aws.amazon.com/dynamodbv2/home?region=ap-south-1)
choose **Tables → Create table**.

| Setting | Value |
| --- | --- |
| Table name | `ParcellyDemo` |
| Partition key | `customer_id` (String) |
| Sort key | `turn_id` (String) |
| Capacity | On-demand |

Wait for **Active**. Copy the **table ARN** from its overview. No indexes or
manual item entry are needed.

## 2. Upload the Lambda ZIP

Open [Lambda](https://ap-south-1.console.aws.amazon.com/lambda/home?region=ap-south-1#/functions).
Choose **Create function → Author from scratch**. Use a regular event function
with on-demand capacity if prompted.

| Setting | Value |
| --- | --- |
| Name | `parcelly-support` |
| Runtime | **Python 3.12** |
| Architecture | **x86_64** |
| Execution role | Create a new role with basic Lambda permissions |
| Networking | Leave the default networking in place for outbound access to Gemini |

1. Create the function. In **Code → Code source → Upload from → .zip file**,
   select `parcelly-lambda.zip` and save. Wait for the update to finish.
   A large package can be runnable even if the inline editor cannot open it.
2. In **Code → Runtime settings → Edit**, set **Handler** to
   `console_app.handler` and save. The default handler will not work.
3. In **Configuration → General configuration → Edit**, set memory to
   **1536 MB** and timeout to **28 seconds**. Save.

See [AWS Python ZIP deployment](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html).

## 3. Give the function access to this table

Under **Configuration → Permissions**, open the execution role link.
In IAM choose **Add permissions → Create inline policy → JSON**.
Replace the *entire* `PASTE_TABLE_ARN_HERE` value with the DynamoDB table
ARN you copied. Keep the quotes. Use this policy, also supplied in
[table-policy.json](table-policy.json).

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["dynamodb:Query", "dynamodb:PutItem"],
    "Resource": "PASTE_TABLE_ARN_HERE"
  }]
}
```

Choose **Next**, name it `ParcellyDemoTable` and create it. Keep the basic
Lambda logging policy. The role does not need full DynamoDB access.

## 4. Add the settings in Lambda

Go to **Configuration → Environment variables → Edit**. Enter the following
key names exactly. No quotes are needed in the console.

| Key | Value |
| --- | --- |
| `STORE_TABLE` | `ParcellyDemo` |
| `HISTORY_TABLE` | `ParcellyDemo` |
| `API_BEARER_TOKEN` | A unique random token for Asha, at least 32 characters |
| `SECOND_CUSTOMER_TOKEN` | A different random token for Kabir, at least 32 characters |
| `GEMINI_API_KEY` | Your [Google AI Studio key](https://aistudio.google.com/apikey) |
| `GEMINI_MODEL` | `gemini-4-hydrogen` or a tool-capable model available to your account |

Generate the two shopper tokens with a password manager. Save them privately.
The page asks for a **shopper token only**, without the word Bearer. The
Gemini key stays in Lambda. Save and wait for the update to complete. You
can test the seed, page and sign-in before adding a working Gemini key.

## 5. Load the store data once

In **Lambda → Test → Create new event** paste this JSON as the complete event
and choose **Test**.

```json
{"action":"seed-demo"}
```

Expected first result is `{"added":22,"already_present":0}`.
Running the same event again skips existing keys and preserves edits.
HTTP requests cannot trigger the seed through API Gateway's proxy envelope.

In DynamoDB choose **Explore table items → ParcellyDemo**. The seed uses
the dates on the day you run it. The dates remain fixed after insertion.

| Partition | Records |
| --- | --- |
| `STORE#C001` | Asha, 4 orders and ticket T-501 |
| `STORE#C002` | Kabir, 3 orders and ticket T-502 |
| `STORE#POLICIES` | 11 store policies |
| `C001` and `C002` | Chat turns appear here after successful replies |

Also run this Lambda test. Check for `statusCode` **200** and an OK body.

```json
{"httpMethod":"GET","path":"/health"}
```

## 6. Connect the web page and API

1. Open [API Gateway](https://ap-south-1.console.aws.amazon.com/apigateway/main/apis?region=ap-south-1).
   Choose **Create API → HTTP API → Build**.
2. Add a **Lambda** integration, choose the same Region and `parcelly-support`,
   and name the API `parcelly-http`. Use the Lambda proxy integration with
   payload format **2.0**. Allow API Gateway to invoke this function.
3. Configure the following five routes, all pointing to the same integration.
   Replace any autogenerated route using the function name. Use the method
   dropdown and enter only the path in the path field.

   | Method | Path |
   | --- | --- |
   | GET | `/` |
   | GET | `/health` |
   | GET | `/account` |
   | POST | `/chat` |
   | GET | `/history` |

4. Keep the **$default** stage with **Auto-deploy** on. Review and create the
   API. Under **Routes**, confirm all five integrations are attached. The
   deployed page uses root-relative URLs, so a named stage like `/prod`
   requires code changes. There is no need to enable CORS or a Function URL.
5. For this dummy-data demo, Lambda handles shopper authentication. With no
   gateway authorizer the endpoint is reachable by the public. Under the
   stage's throttling settings, set a small default rate such as 2 requests
   per second and burst 5. These limits do not cap spending. Monitor AWS and
   Google usage separately. Do not share your access tokens.

See [HTTP API setup](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-develop.html)
and [API Gateway routing](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-develop-routes.html).

## 7. Test the actual website

Copy the stage's **Invoke URL**. Open it at the root in your browser.
Appending `/health` should return `{"status":"ok"}`. Return to the root,
choose **Sign in**, and paste Asha's shopper token. Live chat may incur charges.

| Test | What to check |
| --- | --- |
| Click Wireless headphones | In transit, SwiftParcel, SP-88241 |
| Ask “Where is my refund for ORD-1003?” | INR 1,299, UPI, processing |
| Ask “How long will it take?” | The earlier refund gives context for 5–7 business days |
| Choose Home → History | The last five successful exchanges appear |
| Sign out and sign in as Kabir | The order list changes. ORD-1001 should be absent |
| Ask about T-502 | The ticket requests a photo of the faulty key |

**Prove that the page reads the database.** In DynamoDB, open the item
`STORE#C001` / `ORDER#ORD-1001`. Edit the existing `data.status` field
to `Out for delivery` and save. Sign in again as Asha and check the order
card. Ask for the latest status. Restore `In transit` when done. Check the
latest `C001` history item for `data.question`, `data.reply` and `data.tools`.

## Troubleshooting and cleanup

| Symptom | Check |
| --- | --- |
| Import error | Select Python 3.12, x86_64, the supplied ZIP and `console_app.handler` |
| Seed access denied | Check the execution role, policy ARN, Region and table keys |
| 404 on the page | Verify GET / and the $default stage with auto-deploy |
| 401 | Use the raw shopper token. Check for duplicate tokens or extra spaces |
| 503 on sign-in | Verify both table settings and the successful seed event |
| 502 or timeout on chat | Check Lambda → Monitor → View CloudWatch logs, Gemini access, model quota, timeout and outbound networking |

This is a demonstration with static shopper tokens. Use real identity
verification, secret management, input redaction, spending controls and a
history retention policy before handling customer data. The page holds the
token in memory. Reloading or signing out clears it. The table retains past
turns until removed. No refunds, cancellations or support transfers occur.

After testing, delete the HTTP API, Lambda function, dedicated execution role,
DynamoDB table and CloudWatch log group if no longer needed. **Deleting the
table removes all saved orders and chats.** Revoke any temporary Gemini key.


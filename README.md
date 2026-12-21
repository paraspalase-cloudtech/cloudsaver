# CloudSaver: On-Demand EC2 Cost Optimizer

A serverless system on AWS where a developer's EC2 machine runs only while the developer is using it.
The machine starts from a personal link and stops by itself a few minutes after logout, so no machine sits idle.

The problem: a company runs 100 `m5a.xlarge` servers across 4 locations in different time zones, with no fixed working hours.
A fixed "start at 9, stop at 6" rule does not work, so each machine needs to follow its own developer.
This project is a working demo with 4 small `t3.micro` machines in the Mumbai region (`ap-south-1`). The same design applies to larger machines.

![Dashboard](docs/images/05-dashboard.png)

## How it works

```
Developer opens personal link
        |
        v
Lambda (start_machine): checks the secret key, finds the machine by its Owner tag, starts it
        |
        v
EC2 machine runs. A script checks every minute whether anyone is logged in.
No login for 3 minutes after logout (or 10 minutes after start): the machine powers off.
        |
        v
EC2 state change -> EventBridge rule -> Lambda (log_event) -> DynamoDB table
                                                                   |
                                                                   v
                                                 Lambda (dashboard) -> web page
```

## AWS services used

EC2, Lambda (with Function URLs), EventBridge, DynamoDB, IAM (least-privilege roles).

## Repository contents

| Path | Purpose |
|---|---|
| `lambda/start_machine.py` | Starts only the machine whose `Owner` tag matches the link. Checks a secret key. Optional weekend block. |
| `lambda/log_event.py` | Saves one DynamoDB row each time a machine becomes running or stopped. |
| `lambda/dashboard.py` | Key-protected page with machine state, hours run today and the last 10 events. |
| `iam/*.json` | Least-privilege policies for each Lambda role. Replace `<ACCOUNT_ID>`. |
| `eventbridge/event-pattern.json` | Event pattern for EC2 running and stopped changes. |
| `scripts/cloudsaver-idle-stop.sh` and `.service` | Auto-stop script and its systemd service. |
| `scripts/user-data.sh` | The two files above as one EC2 launch "User data" installer. |

## Setup

1. **EC2 machines:** launch Amazon Linux 2023 `t3.micro` instances in Mumbai. Tag each with `Owner` (for example `Paras`) and `Project = cloudsaver`.
   Paste `scripts/user-data.sh` into Advanced details, User data. Make sure the box is not empty before launching.

   ![Instances](docs/images/01-instances.png)

2. **Start function:** create Lambda `cloudsaver-start-machine` (Python 3.13) from `lambda/start_machine.py`.
   Attach `iam/start-policy.json` to its role. Set these environment variables:
   - `TOKENS`: JSON of developer name to random secret key, for example `{"paras": "<random-key>", "sandip": "<random-key>"}`
   - `BLOCK_WEEKENDS`: `true` or `false`

   Create a Function URL with auth type NONE. The secret keys protect it.

3. **Personal link:** `<function-url>/?owner=paras&key=<that developer's key>`

   ![Start link](docs/images/03-start-link.png)

4. **Event log:** create DynamoDB table `cloudsaver-events` (partition key `instance_id`, sort key `time`, both String).
   Create Lambda `cloudsaver-log-event` from `lambda/log_event.py` with `iam/log-policy.json`.
   Create an EventBridge rule from `eventbridge/event-pattern.json` with that Lambda as the target.

   ![Event log](docs/images/04-dynamodb-log.png)

5. **Dashboard:** create Lambda `cloudsaver-dashboard` from `lambda/dashboard.py` with `iam/dashboard-policy.json`.
   Set environment variable `DASH_KEY` to a random key and create a Function URL.
   Open `<function-url>/?key=<DASH_KEY>`.

## Tested behaviour

- The personal link starts only that developer's machine.
- After logout the machine stops by itself. With no login it stops about 10 minutes after starting.
- DynamoDB records a running row and a stopped row with the owner and exact time.
- The dashboard shows each machine's state and the hours it ran.

## Limits

- A stopped machine cannot notice a login, so if nobody opens the link it stays off.
- The stop happens 1 to 3 minutes after logout, so a quick reconnect does not shut the machine down.
- A machine takes about 1 to 2 minutes to start.
- A link with a secret key is a simple version. A production system would use a login page (for example Amazon Cognito) and AWS Secrets Manager.

## Future work

- Scheduled start with EventBridge at each developer's working hours.
- Login page with Amazon Cognito instead of keys in links.
- CloudWatch alarm as a backup stop if the script fails.
- Price comparison between the Frankfurt and India regions.

## Security

No secret keys, links or account numbers are stored here. Never commit `TOKENS` values, `DASH_KEY`, Function URLs with keys, or `.pem` files.

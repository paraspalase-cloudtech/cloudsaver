import hmac
import html
import json
import os
from datetime import datetime, timedelta, timezone

import boto3

ec2 = boto3.client("ec2")
IST = timezone(timedelta(hours=5, minutes=30))


def page(code, title, message):
    body = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>CloudSaver</title></head>"
        "<body style='font-family:Arial,sans-serif;max-width:480px;margin:60px auto;padding:0 16px'>"
        f"<h2>{html.escape(title)}</h2><p>{html.escape(message)}</p>"
        "<p style='color:#64748b;font-size:13px'>CloudSaver: machines run only when you use them.</p>"
        "</body></html>"
    )
    return {"statusCode": code, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": body}


def lambda_handler(event, context):
    params = event.get("queryStringParameters") or {}
    owner = (params.get("owner") or "").strip().lower()
    key = params.get("key") or ""

    # 1. Check the secret key for this developer
    tokens = json.loads(os.environ.get("TOKENS", "{}"))
    expected = tokens.get(owner)
    if not expected or not hmac.compare_digest(expected.encode(), key.encode()):
        return page(403, "Not allowed", "This link is not valid.")

    # 2. Optional rule: machines stay off on Saturday and Sunday (Indian time)
    if os.environ.get("BLOCK_WEEKENDS", "false").lower() == "true":
        if datetime.now(IST).weekday() >= 5:
            return page(200, "Weekend", "Machines are off on Saturday and Sunday.")

    # 3. Find this developer's machine by its tags
    found = ec2.describe_instances(
        Filters=[
            {"Name": "tag:Project", "Values": ["cloudsaver"]},
            {"Name": "tag:Owner", "Values": [owner.capitalize()]},
            {"Name": "instance-state-name", "Values": ["pending", "running", "stopping", "stopped"]},
        ]
    )
    machines = [i for r in found["Reservations"] for i in r["Instances"]]
    if not machines:
        return page(404, "No machine found", f"There is no machine for {owner.capitalize()}.")

    machine = machines[0]
    state = machine["State"]["Name"]
    name = owner.capitalize()

    # 4. Start it if it is stopped
    if state in ("running", "pending"):
        return page(200, f"{name}, your machine is on", "It is already running or starting. Connect in about 2 minutes.")
    if state == "stopping":
        return page(200, f"{name}, one moment", "Your machine is shutting down. Open this link again in a minute.")

    ec2.start_instances(InstanceIds=[machine["InstanceId"]])
    print(f"Started {machine['InstanceId']} for {name}")
    return page(200, f"{name}, your machine is starting", "Wait about 2 minutes, then connect. It stops by itself after you log out.")

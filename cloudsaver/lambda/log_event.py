import boto3
from datetime import datetime, timedelta, timezone

ec2 = boto3.client("ec2")
table = boto3.resource("dynamodb").Table("cloudsaver-events")
IST = timezone(timedelta(hours=5, minutes=30))


def lambda_handler(event, context):
    detail = event.get("detail", {})
    instance_id = detail.get("instance-id")
    state = detail.get("state")
    if not instance_id or state not in ("running", "stopped"):
        return

    owner = "unknown"
    try:
        found = ec2.describe_instances(InstanceIds=[instance_id])
        tags = found["Reservations"][0]["Instances"][0].get("Tags", [])
        owner = next((t["Value"] for t in tags if t["Key"] == "Owner"), "unknown")
        project = next((t["Value"] for t in tags if t["Key"] == "Project"), "")
        if project != "cloudsaver":
            return
    except Exception as e:
        print("Tag lookup failed:", e)

    now = datetime.now(IST)
    table.put_item(Item={
        "instance_id": instance_id,
        "time": now.isoformat(),
        "owner": owner,
        "state": state,
        "time_display": now.strftime("%d %b %Y, %I:%M:%S %p"),
    })
    print(f"Logged {owner} {state}")

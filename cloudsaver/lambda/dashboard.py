import hmac
import html
import os
from datetime import datetime, timedelta, timezone

import boto3

table = boto3.resource("dynamodb").Table("cloudsaver-events")
IST = timezone(timedelta(hours=5, minutes=30))


def all_items():
    resp = table.scan()
    items = resp["Items"]
    while "LastEvaluatedKey" in resp:
        resp = table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
        items += resp["Items"]
    return items


def lambda_handler(event, context):
    key = (event.get("queryStringParameters") or {}).get("key", "")
    expected = os.environ.get("DASH_KEY", "")
    if not expected or not hmac.compare_digest(expected.encode(), key.encode()):
        return {"statusCode": 403, "headers": {"Content-Type": "text/plain"}, "body": "Not allowed"}

    items = sorted(all_items(), key=lambda i: i["time"])
    now = datetime.now(IST)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    machines = {}
    for it in items:
        m = machines.setdefault(it["instance_id"], {
            "owner": it["owner"], "state": "unknown", "since": "", "seconds": 0.0, "start": None})
        t = datetime.fromisoformat(it["time"])
        if it["state"] == "running":
            m["start"] = t
        elif it["state"] == "stopped" and m["start"]:
            s = max(m["start"], day_start)
            if t > s:
                m["seconds"] += (t - s).total_seconds()
            m["start"] = None
        m["state"] = it["state"]
        m["since"] = it.get("time_display", "")

    for m in machines.values():
        if m["start"]:
            s = max(m["start"], day_start)
            m["seconds"] += (now - s).total_seconds()

    always_on = (now - day_start).total_seconds() / 3600
    rows = ""
    total_run = 0.0
    for iid, m in sorted(machines.items(), key=lambda x: x[1]["owner"]):
        hours = m["seconds"] / 3600
        total_run += hours
        color = "#16a34a" if m["state"] == "running" else "#64748b"
        rows += (
            f"<tr><td>{html.escape(m['owner'])}</td>"
            f"<td style='color:{color};font-weight:bold'>{html.escape(m['state'])}</td>"
            f"<td>{html.escape(m['since'])}</td>"
            f"<td>{hours:.2f} h</td></tr>"
        )

    always_total = always_on * max(len(machines), 1)
    saved = 100 * (1 - total_run / always_total) if always_total > 0 else 0

    recent = ""
    for it in reversed(items[-10:]):
        recent += (
            f"<tr><td>{html.escape(it['owner'])}</td>"
            f"<td>{html.escape(it['state'])}</td>"
            f"<td>{html.escape(it.get('time_display', ''))}</td></tr>"
        )

    body = f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width, initial-scale=1'>
<meta http-equiv='refresh' content='30'><title>CloudSaver Dashboard</title>
<style>body{{font-family:Arial,sans-serif;max-width:720px;margin:30px auto;padding:0 16px}}
table{{width:100%;border-collapse:collapse;margin-bottom:24px}}
th,td{{text-align:left;padding:8px;border-bottom:1px solid #e2e8f0}}
.box{{background:#f1f5f9;padding:14px;border-radius:8px;margin-bottom:24px}}</style></head><body>
<h2>CloudSaver Dashboard</h2>
<div class='box'>Today (IST): machines ran <b>{total_run:.2f} h</b> in total, compared with
<b>{always_total:.2f} h</b> if they had stayed on all day. That is about <b>{saved:.0f}%</b> less compute time.</div>
<h3>Machines</h3>
<table><tr><th>Developer</th><th>State</th><th>Since</th><th>Ran today</th></tr>{rows}</table>
<h3>Last 10 events</h3>
<table><tr><th>Developer</th><th>State</th><th>Time</th></tr>{recent}</table>
<p style='color:#64748b;font-size:13px'>Refreshes every 30 seconds. Updated {now.strftime('%d %b %Y, %I:%M:%S %p')} IST.</p>
</body></html>"""
    return {"statusCode": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": body}

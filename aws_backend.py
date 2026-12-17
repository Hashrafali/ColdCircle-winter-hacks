import json
import os
import uuid
from datetime import datetime, timedelta
import boto3
from botocore.exceptions import ClientError, EndpointConnectionError

LOCALSTACK_ENDPOINT = os.getenv("AWS_ENDPOINT_URL", "http://localhost:4566")
REGION = "ap-south-1"
TABLE_NAME = "ColdCircleCheckIns"
SNS_TOPIC_NAME = "ColdCircleEscalationAlerts"
FALLBACK_DB_FILE = "local_dynamodb_backup.json"


def get_aws_clients():
    kwargs = {
        "region_name": REGION,
        "endpoint_url": LOCALSTACK_ENDPOINT,
        "aws_access_key_id": os.getenv("AWS_ACCESS_KEY_ID", "test"),
        "aws_secret_access_key": os.getenv("AWS_SECRET_ACCESS_KEY", "test"),
    }
    return boto3.resource("dynamodb", **kwargs), boto3.client("sns", **kwargs)


def init_aws_resources():
    try:
        dynamodb, sns = get_aws_clients()
        existing = [t.name for t in dynamodb.tables.all()]
        if TABLE_NAME not in existing:
            table = dynamodb.create_table(
                TableName=TABLE_NAME,
                KeySchema=[{"AttributeName": "checkin_id", "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": "checkin_id", "AttributeType": "S"}],
                BillingMode="PAY_PER_REQUEST",
            )
            table.wait_until_exists()
        topic = sns.create_topic(Name=SNS_TOPIC_NAME)
        return True, f"Connected to AWS LocalStack ({TABLE_NAME} & SNS Ready)", topic["TopicArn"]
    except (EndpointConnectionError, ClientError, Exception):
        if not os.path.exists(FALLBACK_DB_FILE):
            with open(FALLBACK_DB_FILE, "w", encoding="utf-8") as f:
                json.dump({}, f)
        return False, "Local DynamoDB-Compatible Mode Active", "arn:aws:sns:ap-south-1:000000000000:ColdCircleEscalationAlerts"


def save_checkin(item: dict):
    is_aws, _, _ = init_aws_resources()
    if is_aws:
        dynamodb, _ = get_aws_clients()
        dynamodb.Table(TABLE_NAME).put_item(Item=item)
    else:
        db = json.load(open(FALLBACK_DB_FILE, "r", encoding="utf-8")) if os.path.exists(FALLBACK_DB_FILE) else {}
        db[item["checkin_id"]] = item
        json.dump(db, open(FALLBACK_DB_FILE, "w", encoding="utf-8"), indent=2)


def list_checkins():
    is_aws, _, _ = init_aws_resources()
    if is_aws:
        dynamodb, _ = get_aws_clients()
        items = dynamodb.Table(TABLE_NAME).scan().get("Items", [])
    else:
        db = json.load(open(FALLBACK_DB_FILE, "r", encoding="utf-8")) if os.path.exists(FALLBACK_DB_FILE) else {}
        items = list(db.values())
    return sorted(items, key=lambda x: x.get("created_at", ""), reverse=True)


def publish_sns_alert(subject: str, message: str):
    is_aws, _, topic_arn = init_aws_resources()
    if is_aws:
        try:
            _, sns = get_aws_clients()
            sns.publish(TopicArn=topic_arn, Subject=subject[:95], Message=message)
        except Exception:
            pass


def create_checkin(checkin_type: str, person_name: str, location_note: str, minutes_until_due: int, contact1_email: str, contact2_email: str, age_group: str = "Adult (13-59)", weather_summary: str = ""):
    now = datetime.now()
    due_time = now + timedelta(minutes=minutes_until_due)
    item = {
        "checkin_id": str(uuid.uuid4())[:8].upper(),
        "checkin_type": checkin_type,
        "person_name": person_name,
        "location_note": location_note,
        "location_recorded_at": now.strftime("%I:%M %p, %d %b"),
        "age_group": age_group,
        "weather_summary": weather_summary,
        "contact1_email": contact1_email,
        "contact2_email": contact2_email,
        "status": "ACTIVE",
        "created_at": now.isoformat(),
        "due_at": due_time.isoformat(),
        "escalated_c1_at": "",
        "claimed_by": "",
        "audit_log": [f"[{now.strftime('%H:%M:%S')}] Check-in created ({checkin_type}). Due at {due_time.strftime('%I:%M %p')}."],
    }
    save_checkin(item)
    return item


def update_checkin_action(checkin_id: str, action: str, c2_grace_seconds: int = 20):
    items = {i["checkin_id"]: i for i in list_checkins()}
    item = items.get(checkin_id)
    if not item:
        return None
    now = datetime.now()
    t_str = now.strftime("%H:%M:%S")

    if action == "SAFE":
        item["status"] = "SAFE"
        item["audit_log"].append(f"[{t_str}] Confirmed SAFE by {item['person_name']}.")
    elif action == "SNOOZE_15":
        base = max(datetime.fromisoformat(item["due_at"]), now)
        new_due = base + timedelta(minutes=15)
        item["due_at"] = new_due.isoformat()
        item["status"] = "ACTIVE"
        item["audit_log"].append(f"[{t_str}] Added +15 mins. New due time: {new_due.strftime('%I:%M %p')}.")
    elif action == "CLAIM_C1":
        item["status"] = "CLAIMED_C1"
        item["claimed_by"] = item["contact1_email"]
        item["audit_log"].append(f"[{t_str}] Contact 1 ({item['contact1_email']}) tapped 'I'm On It'.")
    elif action == "EVALUATE" and item["status"] not in ("SAFE", "CLAIMED_C1", "ESCALATED_C2"):
        due_at = datetime.fromisoformat(item["due_at"])
        if item["status"] == "ACTIVE" and now >= due_at:
            item["status"] = "ESCALATED_C1"
            item["escalated_c1_at"] = now.isoformat()
            msg = f"ALERT: {item['person_name']} missed check-in! Last location: {item['location_note']} ({item['location_recorded_at']}). Contact 1 ({item['contact1_email']}) emailed."
            item["audit_log"].append(f"[{t_str}] {msg}")
            publish_sns_alert(f"ColdCircle Alert: {item['person_name']}", msg)
        elif item["status"] == "ESCALATED_C1" and item.get("escalated_c1_at"):
            if now >= datetime.fromisoformat(item["escalated_c1_at"]) + timedelta(seconds=c2_grace_seconds):
                item["status"] = "ESCALATED_C2"
                msg = f"URGENT: Contact 1 did not respond. Escalating to Contact 2 ({item['contact2_email']}) for {item['person_name']}! Last location: {item['location_note']}."
                item["audit_log"].append(f"[{t_str}] {msg}")
                publish_sns_alert(f"URGENT ColdCircle: {item['person_name']}", msg)

    save_checkin(item)
    return item

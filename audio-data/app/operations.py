"""Operation reservation and business writes share one InnoDB transaction."""

import hashlib
import json

from .errors import bad_request, conflict


def reserve(cursor, user, kind, key, body):
    if not key:
        return None
    if not user or not key.isascii() or len(key) > 100:
        raise bad_request("INVALID_OPERATION", "操作编号不合法")
    digest = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
    cursor.execute(
        "INSERT INTO service_operations(user_id,kind,operation_key,payload_digest) VALUES (%s,%s,%s,%s) ON DUPLICATE KEY UPDATE operation_key=operation_key",
        (user, kind, key, digest),
    )
    cursor.execute(
        "SELECT payload_digest,response FROM service_operations WHERE user_id=%s AND kind=%s AND operation_key=%s FOR UPDATE",
        (user, kind, key),
    )
    row = cursor.fetchone()
    if row["payload_digest"] != digest:
        raise conflict("OPERATION_CONFLICT", "该操作编号已用于其他请求")
    return json.loads(row["response"]) if row["response"] else None


def finish(cursor, user, kind, key, response):
    if key:
        cursor.execute(
            "UPDATE service_operations SET response=%s WHERE user_id=%s AND kind=%s AND operation_key=%s",
            (json.dumps(response), user, kind, key),
        )
    return response

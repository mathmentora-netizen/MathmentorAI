import os
from functools import wraps
from flask import request, jsonify
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

# ใช้ environment variable ตอน deploy จริง เพื่อไม่ให้ secret key อยู่ในโค้ด
SECRET_KEY = os.environ.get("APP_SECRET_KEY", "dev-secret-change-me")
TOKEN_MAX_AGE_SECONDS = 60 * 60 * 24 * 7  # 7 วัน

_serializer = URLSafeTimedSerializer(SECRET_KEY)


def create_auth_token(user_id):
    return _serializer.dumps({"userId": user_id})


def verify_auth_token(token):
    try:
        payload = _serializer.loads(token, max_age=TOKEN_MAX_AGE_SECONDS)
        return payload.get("userId")
    except SignatureExpired:
        return None
    except BadSignature:
        return None


def get_user_id_from_request():
    """
    อ่าน userId จาก Authorization: Bearer <token>
    ถ้าไม่มี token จะ fallback ไปอ่าน userId ใน body เพื่อให้ทดสอบง่ายช่วง prototype
    """
    auth_header = request.headers.get("Authorization", "")

    if auth_header.startswith("Bearer "):
        token = auth_header.replace("Bearer ", "", 1).strip()
        user_id = verify_auth_token(token)
        if user_id:
            return user_id

    data = request.get_json(silent=True) or {}
    return data.get("userId")


def require_user_id(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user_id = get_user_id_from_request()
        if not user_id:
            return jsonify({
                "message": "กรุณา login หรือส่ง Authorization token"
            }), 401
        return fn(user_id, *args, **kwargs)

    return wrapper

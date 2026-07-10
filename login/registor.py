from flask import Blueprint, jsonify, request
import uuid
from datetime import datetime
from werkzeug.security import generate_password_hash

from database import get_db_connection
from services.auth import create_auth_token
from services.session_planner import save_learning_profile, get_session_time_options, normalize_minutes

register_bp = Blueprint("register", __name__)


@register_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json()

    username = data.get("username")
    password = data.get("password")
    gmail = data.get("gmail")
    gradeLevel = data.get("gradeLevel")
    targetExam = data.get("targetExam")
    targetScore = data.get("targetScore")

    # เวลาที่ผู้ใช้เลือกตอนสมัครสำหรับโหมดแก้จุดอ่อน
    # รองรับ field ได้หลายชื่อ เพื่อให้ frontend ส่งง่าย:
    # studyTimeMinutes, studyTimePreset, dailyTargetMinutes, preferredSessionMinutes, preferredSessionPreset
    selected_study_time = (
        data.get("studyTimeMinutes")
        if data.get("studyTimeMinutes") is not None
        else data.get("studyTimePreset")
    )
    if selected_study_time is None:
        selected_study_time = data.get("dailyTargetMinutes")
    if selected_study_time is None:
        selected_study_time = data.get("preferredSessionMinutes")
    if selected_study_time is None:
        selected_study_time = data.get("preferredSessionPreset")

    if not username or not password or not gmail or not gradeLevel or not targetExam or selected_study_time is None:
        return jsonify({
            "message": "ข้อมูลไม่ครบ",
            "requiredFields": [
                "username",
                "password",
                "gmail",
                "gradeLevel",
                "targetExam",
                "studyTimeMinutes หรือ studyTimePreset"
            ],
            "sessionTimeOptions": get_session_time_options()
        }), 400

    normalized_study_minutes = normalize_minutes(selected_study_time, 30)

    userId = str(uuid.uuid4())
    createdAt = datetime.now().isoformat()
    hashed_password = generate_password_hash(password)

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO users (
                userId, username, password, gmail, gradeLevel, targetExam, createdAt
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            userId,
            username,
            hashed_password,
            gmail,
            gradeLevel,
            targetExam,
            createdAt
        ))

        conn.commit()

    except Exception as e:
        conn.close()
        return jsonify({
            "message": "สมัครไม่สำเร็จ",
            "error": str(e)
        }), 400

    conn.close()

    # สร้าง learning profile ตั้งแต่ตอนสมัครเลย
    learning_profile = save_learning_profile(userId, {
        "targetExam": targetExam,
        "targetScore": targetScore,
        "dailyTargetMinutes": normalized_study_minutes,
        "preferredSessionMinutes": normalized_study_minutes,
        "allowMultipleSessionsPerDay": data.get("allowMultipleSessionsPerDay", True)
    })

    token = create_auth_token(userId)

    return jsonify({
        "message": "User registered successfully",
        "token": token,
        "tokenType": "Bearer",
        "sessionTimeOptions": get_session_time_options(),
        "user": {
            "userId": userId,
            "username": username,
            "gmail": gmail,
            "gradeLevel": gradeLevel,
            "targetExam": targetExam,
            "createdAt": createdAt
        },
        "learningProfile": learning_profile
    }), 201

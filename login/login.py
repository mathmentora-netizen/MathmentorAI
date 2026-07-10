from flask import Blueprint, request, jsonify
from werkzeug.security import check_password_hash

from database import get_db_connection
from services.auth import create_auth_token

login_bp = Blueprint("login", __name__) # สร้าง Blueprint สำหรับหน้าเข้าสู่ระบบ


@login_bp.route("/login", methods=["POST"])
def login(): # เข้าสู่ระบบ
    data = request.get_json()

    gmail = data.get("gmail")
    password = data.get("password")

    if not gmail or not password:
        return jsonify({
            "message": "กรุณากรอก gmail และ password"
        }), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT userId, username, password, gmail, gradeLevel, targetExam, createdAt
        FROM users
        WHERE gmail = ?
    """, (gmail,)) # ดึงข้อมูลผู้ใช้จากฐานข้อมูลโดยใช้ gmail

    user = cursor.fetchone()
    conn.close()

    if user is None: 
        return jsonify({
            "message": "ไม่พบบัญชีนี้"
        }), 404 

    stored_password = user[2] # ดึงรหัสผ่านที่เก็บไว้ในฐานข้อมูล

    if not check_password_hash(stored_password, password):
        return jsonify({
            "message": "รหัสผ่านไม่ถูกต้อง"
        }), 401 

    token = create_auth_token(user[0])

    return jsonify({
        "message": "Login successful",
        "token": token,
        "tokenType": "Bearer",
        "user": {
            "userId": user[0],
            "username": user[1],
            "gmail": user[3],
            "gradeLevel": user[4],
            "targetExam": user[5],
            "createdAt": user[6]
        }
    }), 200 # เข้าสู่ระบบสำเร็จ
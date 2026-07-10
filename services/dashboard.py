from services.storage import load_json
from services.session_planner import get_learning_profile, get_completed_minutes_today

RECENT_ATTEMPTS_LIMIT = 10


def build_dashboard_data(user_id):
    """
    รวมข้อมูลทุกอย่างที่หน้า dashboard ต้องใช้ไว้ในจุดเดียว:
    - profile (เป้าหมาย + เวลาเรียน)
    - mastery รายconcept ล่าสุด
    - สถิติรวม (จำนวนข้อ, ความถูกต้อง, เวลาเรียนวันนี้)
    - ประวัติการตอบล่าสุด พร้อม stem ของโจทย์ (join กับ questions.json)
    """
    profile = get_learning_profile(user_id)

    all_mastery = load_json("user_mastery.json", {})
    mastery = all_mastery.get(user_id, {})

    attempts = load_json("attempts.json", [])
    user_attempts = [a for a in attempts if a.get("userId") == user_id]

    total_attempts = len(user_attempts)
    correct_attempts = sum(1 for a in user_attempts if a.get("isCorrect"))
    accuracy_rate = round(correct_attempts / total_attempts, 4) if total_attempts else None

    questions = load_json("questions.json", [])
    question_map = {q.get("questionId"): q for q in questions}

    recent_attempts = []
    for attempt in reversed(user_attempts[-RECENT_ATTEMPTS_LIMIT:]):
        question = question_map.get(attempt.get("questionId"), {})
        recent_attempts.append({
            "questionId": attempt.get("questionId"),
            "stem": question.get("stem"),
            "chapter": question.get("chapter"),
            "primaryConcept": question.get("primaryConcept"),
            "isCorrect": attempt.get("isCorrect"),
            "timeSpentSec": attempt.get("timeSpentSec"),
            "answeredAt": attempt.get("answeredAt")
        })

    return {
        "profile": profile,
        "mastery": mastery,
        "stats": {
            "totalAttempts": total_attempts,
            "correctAttempts": correct_attempts,
            "accuracyRate": accuracy_rate,
            "studyMinutesToday": get_completed_minutes_today(user_id)
        },
        "recentAttempts": recent_attempts
    }

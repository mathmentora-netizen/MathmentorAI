"""
บริการรวมข้อมูล session ที่ทำเสร็จแล้วสำหรับหน้า "ข้อสอบย้อนหลัง"
ตามหัวข้อ 14 ของเอกสาร ("หน้าข้อสอบ มี ทั้ง ข้อสอบย้อนหลัง และ โหมด แก้จุดอ่อน")
"""

from services.storage import load_json


def list_past_sessions(user_id, limit=50):
    """คืน session ล่าสุดของผู้ใช้พร้อมสถิติสรุป"""
    sessions = load_json("study_sessions.json", [])
    attempts = load_json("attempts.json", [])
    questions_map = {q.get("questionId"): q for q in load_json("questions.json", [])}

    user_sessions = [s for s in sessions if s.get("userId") == user_id]
    user_sessions.sort(key=lambda s: s.get("startedAt", ""), reverse=True)

    result = []
    for s in user_sessions[:limit]:
        sid = s.get("sessionId")
        session_attempts = [a for a in attempts if a.get("sessionId") == sid]
        total = len(session_attempts)
        correct = sum(1 for a in session_attempts if a.get("isCorrect"))
        chapters = set()
        for a in session_attempts:
            q = questions_map.get(a.get("questionId"), {})
            if q.get("chapter"):
                chapters.add(q.get("chapter"))

        result.append({
            "sessionId": sid,
            "startedAt": s.get("startedAt"),
            "endedAt": s.get("endedAt"),
            "status": s.get("status"),
            "mode": s.get("mode"),
            "totalAttempts": total,
            "correctAttempts": correct,
            "accuracyRate": round(correct / total, 4) if total else None,
            "chapters": sorted(list(chapters))
        })

    return result


def get_session_detail(user_id, session_id):
    """คืน attempt list ของ session เดียวพร้อม stem ของโจทย์"""
    sessions = load_json("study_sessions.json", [])
    session = next(
        (s for s in sessions
         if s.get("sessionId") == session_id and s.get("userId") == user_id),
        None
    )
    if not session:
        return None

    attempts = load_json("attempts.json", [])
    questions_map = {q.get("questionId"): q for q in load_json("questions.json", [])}

    session_attempts = [a for a in attempts if a.get("sessionId") == session_id]
    detail_attempts = []
    for a in session_attempts:
        q = questions_map.get(a.get("questionId"), {})
        detail_attempts.append({
            "attemptId": a.get("attemptId"),
            "questionId": a.get("questionId"),
            "stem": q.get("stem"),
            "chapter": q.get("chapter"),
            "primaryConcept": q.get("primaryConcept"),
            "isCorrect": a.get("isCorrect"),
            "timeSpentSec": a.get("timeSpentSec"),
            "answeredAt": a.get("answeredAt"),
            "mistakeId": a.get("mistakeId")
        })

    return {"session": session, "attempts": detail_attempts}

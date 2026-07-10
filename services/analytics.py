"""
บริการรวมข้อมูลย้อนหลังสำหรับหน้า วิเคราะห์
รายสัปดาห์ / รายเดือน / รายปี ตามที่ระบุในหัวข้อ 14 ของเอกสาร

หลักการ: ทำงานบน attempts.json + user_mastery.json + study_sessions.json ที่ระบบเก็บอยู่แล้ว
ไม่ต้องเพิ่ม data source ใหม่ — สอดคล้องกับหลักการ "เก็บข้อมูลทุกครั้งที่ผู้ใช้ตอบโจทย์"
"""

from datetime import datetime, timedelta
from collections import defaultdict

from services.storage import load_json


def _parse_iso(iso_str):
    """แปลง ISO-8601 UTC string (มี Z ต่อท้าย) เป็น datetime"""
    if not iso_str:
        return None
    try:
        return datetime.fromisoformat(iso_str.rstrip("Z"))
    except (ValueError, AttributeError):
        return None


def _bucket_key(dt, granularity):
    """คีย์สำหรับจัดกลุ่ม attempts ตามช่วงเวลา"""
    if granularity == "week":
        # ISO week
        y, w, _ = dt.isocalendar()
        return f"{y}-W{w:02d}"
    if granularity == "month":
        return f"{dt.year}-{dt.month:02d}"
    return str(dt.year)  # year


def _range_days(granularity):
    """จำนวนวันย้อนหลังที่จะแสดงในแต่ละ granularity"""
    return {"week": 7 * 12, "month": 30 * 12, "year": 365 * 3}.get(granularity, 30)


def build_analytics(user_id, granularity="week"):
    """
    รวมข้อมูลย้อนหลังเป็นชุดที่หน้าวิเคราะห์เอาไปวาดกราฟได้ทันที
    granularity: 'week' | 'month' | 'year'
    """
    if granularity not in ("week", "month", "year"):
        granularity = "week"

    attempts = [a for a in load_json("attempts.json", []) if a.get("userId") == user_id]
    sessions = [s for s in load_json("study_sessions.json", []) if s.get("userId") == user_id]
    mastery = load_json("user_mastery.json", {}).get(user_id, {})

    # กรอง attempts ที่อยู่ในช่วงเวลาที่สนใจ
    cutoff = datetime.utcnow() - timedelta(days=_range_days(granularity))
    filtered_attempts = []
    for a in attempts:
        dt = _parse_iso(a.get("answeredAt"))
        if dt and dt >= cutoff:
            filtered_attempts.append((dt, a))

    # จัดกลุ่มตามช่วงเวลา
    buckets = defaultdict(lambda: {"total": 0, "correct": 0, "totalTimeSec": 0})
    for dt, a in filtered_attempts:
        key = _bucket_key(dt, granularity)
        buckets[key]["total"] += 1
        if a.get("isCorrect"):
            buckets[key]["correct"] += 1
        buckets[key]["totalTimeSec"] += a.get("timeSpentSec", 0) or 0

    # แปลงเป็น series ที่พร้อมวาดกราฟ (เรียงตามเวลา)
    series = []
    for key in sorted(buckets.keys()):
        b = buckets[key]
        accuracy = round(b["correct"] / b["total"], 4) if b["total"] else 0
        series.append({
            "bucket": key,
            "totalAttempts": b["total"],
            "correctAttempts": b["correct"],
            "accuracyRate": accuracy,
            "totalMinutes": round(b["totalTimeSec"] / 60, 1)
        })

    # หา concept ที่อ่อนที่สุด 3 อันดับ (ต่ำกว่า 0.5)
    weakest_concepts = sorted(
        [(cid, m) for cid, m in mastery.items() if m < 0.7],
        key=lambda x: x[1]
    )[:5]

    # หา concept ที่ผิดบ่อยที่สุดในช่วงนี้
    concept_error_count = defaultdict(lambda: {"total": 0, "wrong": 0})
    questions_map = {q.get("questionId"): q for q in load_json("questions.json", [])}
    for _, a in filtered_attempts:
        q = questions_map.get(a.get("questionId"), {})
        cid = q.get("primaryConcept")
        if cid:
            concept_error_count[cid]["total"] += 1
            if not a.get("isCorrect"):
                concept_error_count[cid]["wrong"] += 1
    frequent_errors = sorted(
        [
            {"conceptId": cid, "totalAttempts": v["total"], "wrongAttempts": v["wrong"],
             "wrongRate": round(v["wrong"] / v["total"], 4) if v["total"] else 0}
            for cid, v in concept_error_count.items() if v["total"] >= 2
        ],
        key=lambda x: (-x["wrongRate"], -x["totalAttempts"])
    )[:5]

    # ยอดรวมของช่วงเวลาทั้งหมด
    total_attempts = sum(b["total"] for b in buckets.values())
    total_correct = sum(b["correct"] for b in buckets.values())
    total_minutes = round(sum(b["totalTimeSec"] for b in buckets.values()) / 60, 1)

    return {
        "granularity": granularity,
        "series": series,
        "totals": {
            "totalAttempts": total_attempts,
            "correctAttempts": total_correct,
            "accuracyRate": round(total_correct / total_attempts, 4) if total_attempts else None,
            "totalMinutes": total_minutes,
            "totalSessions": len([s for s in sessions if _parse_iso(s.get("startedAt")) and _parse_iso(s.get("startedAt")) >= cutoff])
        },
        "weakestConcepts": [{"conceptId": cid, "mastery": round(m, 4)} for cid, m in weakest_concepts],
        "frequentErrors": frequent_errors
    }

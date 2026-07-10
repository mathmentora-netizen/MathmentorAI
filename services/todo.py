"""
บริการ to-do list สำหรับหน้าตามหัวข้อ 14 และ 16 ของเอกสาร

todoType 2 แบบ (ตามที่ระบุในหัวข้อ 21):
- "auto"   ระบบสร้างเองจากกิจกรรมที่ผู้ใช้ทำแล้ววันนี้
- "user"   ผู้ใช้เพิ่มเอง (เช่น "อ่านสรุปบทฟังก์ชัน", "ทำข้อสอบย้อนหลัง")
"""

from datetime import datetime, date
import uuid

from services.storage import load_json, save_json


TODO_FILE = "todo_items.json"


def _today_iso():
    return date.today().isoformat()


def _load_all():
    return load_json(TODO_FILE, {})


def _save_all(data):
    save_json(TODO_FILE, data)


def _get_user_todos(user_id):
    return _load_all().get(user_id, [])


def _put_user_todos(user_id, items):
    data = _load_all()
    data[user_id] = items
    _save_all(data)


def build_auto_entries_for_today(user_id):
    """สรุปกิจกรรมของวันนี้เป็น auto todo (ไม่บันทึกซ้ำถ้ามีอยู่แล้ว)"""
    today = _today_iso()
    attempts = load_json("attempts.json", [])

    today_attempts = []
    for a in attempts:
        if a.get("userId") != user_id:
            continue
        answered = a.get("answeredAt", "")
        if answered.startswith(today):
            today_attempts.append(a)

    if not today_attempts:
        return []

    total = len(today_attempts)
    correct = sum(1 for a in today_attempts if a.get("isCorrect"))
    total_sec = sum(a.get("timeSpentSec", 0) or 0 for a in today_attempts)
    minutes = round(total_sec / 60, 1)

    # concept ที่ mastery เปลี่ยนวันนี้ (ไม่ต้องเป๊ะ ใช้ประมาณจาก attempts)
    from collections import Counter
    concept_touch = Counter()
    questions_map = {q.get("questionId"): q for q in load_json("questions.json", [])}
    for a in today_attempts:
        q = questions_map.get(a.get("questionId"), {})
        cid = q.get("primaryConcept")
        if cid:
            concept_touch[cid] += 1

    top_concepts = [cid for cid, _ in concept_touch.most_common(3)]

    summary = (
        f"วันนี้ ทำโจทย์ {total} ข้อ ตอบถูก {correct} ข้อ ใช้เวลา {minutes} นาที"
    )
    if top_concepts:
        summary += " · concept ที่แตะ: " + ", ".join(top_concepts)

    auto_entry = {
        "id": f"auto-{today}",
        "todoType": "auto",
        "text": summary,
        "createdAt": today,
        "done": True,  # auto entries เป็นการสรุปสิ่งที่ทำแล้ว จึงเป็น done เสมอ
        "stats": {
            "totalAttempts": total,
            "correctAttempts": correct,
            "minutes": minutes,
            "topConcepts": top_concepts
        }
    }

    # เขียนทับ auto entry ของวันนี้ ถ้ามี
    items = _get_user_todos(user_id)
    items = [it for it in items if it.get("id") != auto_entry["id"]]
    items.append(auto_entry)
    _put_user_todos(user_id, items)

    return items


def list_todos(user_id):
    # refresh auto entry ของวันนี้ทุกครั้งที่เรียกดู list เพื่อให้ตัวเลขล่าสุด
    build_auto_entries_for_today(user_id)
    items = _get_user_todos(user_id)
    # เรียง auto ก่อน (เพราะเป็นสรุปวันนี้) แล้วตามด้วย user items ล่าสุด
    items.sort(key=lambda x: (x.get("todoType") != "auto", x.get("createdAt", "")), reverse=False)
    items.reverse()  # ล่าสุดขึ้นก่อน แต่ auto อยู่บนสุดของวันนี้
    return items


def add_user_todo(user_id, text):
    text = (text or "").strip()
    if not text:
        return None
    item = {
        "id": f"user-{uuid.uuid4().hex[:8]}",
        "todoType": "user",
        "text": text,
        "createdAt": _today_iso(),
        "done": False
    }
    items = _get_user_todos(user_id)
    items.append(item)
    _put_user_todos(user_id, items)
    return item


def toggle_done(user_id, todo_id):
    items = _get_user_todos(user_id)
    for it in items:
        if it.get("id") == todo_id:
            it["done"] = not it.get("done", False)
            _put_user_todos(user_id, items)
            return it
    return None


def delete_todo(user_id, todo_id):
    items = _get_user_todos(user_id)
    remaining = [it for it in items if it.get("id") != todo_id]
    if len(remaining) == len(items):
        return False
    _put_user_todos(user_id, remaining)
    return True

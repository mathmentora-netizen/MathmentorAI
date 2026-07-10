from datetime import datetime, timezone
import uuid

from services.storage import load_json, save_json

DEFAULT_SCOPE_CHAPTERS = ["algebra", "function"]
DEFAULT_CONCEPTS = [
    "algebra.simplify",
    "algebra.linear_equation",
    "algebra.factor",
    "function.evaluation",
    "function.composition",
    "function.domain_range"
]

# จำนวนข้อคงที่สำหรับ session แรกของผู้ใช้ใหม่ (placement/เช็กพื้นฐาน)
# ต้องเหมือนกันทุกคน ไม่ผันตาม preferredSessionMinutes เหมือน session ปกติ
PLACEMENT_QUESTION_COUNT = 15

SESSION_TIME_OPTIONS = [
    {"label": "20 นาที", "value": 20, "minMinutes": 20, "maxMinutes": 20},
    {"label": "30 นาที", "value": 30, "minMinutes": 30, "maxMinutes": 30},
    {"label": "40 นาที", "value": 40, "minMinutes": 40, "maxMinutes": 40},
    {"label": "60+ นาที", "value": "60+", "minMinutes": 60, "maxMinutes": None}
]

DEFAULT_SESSION_MINUTES = 20
ALLOWED_FIXED_SESSION_MINUTES = {20, 30, 40, 60}

# ============================================================
# กลุ่มเป้าหมาย (targetScore) 40/60/80 กับความยากของโจทย์ที่ใช้
# ตามที่ตกลง: ez=โรงเรียน, med=NETSAT, hard=A-Level
# ============================================================

# กลุ่มไหนรับ difficultyBucket อะไรบ้าง
GROUP_DIFFICULTY_BUCKETS = {
    40: {"easy", "medium"},
    60: {"medium", "hard"},
    80: {"hard"},
}

# ค่าเฉลี่ยเวลาต่อข้อของแต่ละกลุ่ม (วินาที) สำหรับคำนวณจำนวนข้อต่อ session
# ez=60, med=180, hard=300 -> เฉลี่ยตามช่วงของกลุ่ม
AVG_TIME_PER_QUESTION_SEC = {
    40: 120,   # เฉลี่ย ez(60) + med(180)
    60: 240,   # เฉลี่ย med(180) + hard(300)
    80: 300,   # hard ล้วน
}

# เกณฑ์ overallMastery ที่ต้องถึงจึงจะพิจารณาเลื่อนกลุ่ม (ใช้เลขเดียวกับเกจสี)
PROMOTION_THRESHOLD = {40: 0.5, 60: 0.7}
NEXT_GROUP = {40: 60, 60: 80}

# ต้องแตะ concept ที่เกี่ยวข้องอย่างน้อยกี่ % ก่อนจึงพิจารณา promotion ได้
COVERAGE_GATE = 0.7

# เพดานกลุ่มตามเป้าหมายสอบ — เกินเพดานนี้ต้องถามผู้ใช้ก่อน (ไม่ auto)
EXAM_CEILING = {"NETSAT": 60, "A-Level": 80}

# ไม่ถามซ้ำหลังผู้ใช้ปฏิเสธ promotion (วัน)
PROMOTION_COOLDOWN_DAYS = 14

# ลดเวลาเป้าหมายต่อข้อลงกี่ % เมื่อผู้ใช้เลือก "ฝึกความไว" แทนการเลื่อนกลุ่ม
SPEED_MODE_TIME_REDUCTION = 0.20


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def today_date_utc():
    return datetime.now(timezone.utc).date().isoformat()


def get_session_time_options():
    return SESSION_TIME_OPTIONS


def normalize_minutes(value, default=DEFAULT_SESSION_MINUTES):
    """
    รับค่าเวลาจาก frontend ตาม preset 20/30/40/60+
    - 20, 30, 40 = ใช้ค่านั้นตรง ๆ
    - 60+ หรือค่าตัวเลข >= 60 = ใช้ตัวเลขนั้น แต่ขั้นต่ำ 60
    - ค่าอื่นที่ไม่ตรง preset จะ fallback เป็น default
    """
    if value is None or value == "":
        return int(default)

    if isinstance(value, str):
        cleaned = value.strip().lower()
        if cleaned in {"60+", "60 plus", "60_plus", "60min+"}:
            return 60
        cleaned = cleaned.replace("นาที", "").replace("min", "").replace("+", "").strip()
        try:
            minutes = int(float(cleaned))
        except ValueError:
            return int(default)
    else:
        try:
            minutes = int(value)
        except (TypeError, ValueError):
            return int(default)

    if minutes in {20, 30, 40}:
        return minutes

    if minutes >= 60:
        return minutes

    # ไม่รับ session ต่ำกว่า 20 นาทีใน UI ชุดนี้ เพื่อให้ตรง preset ที่กำหนด
    return int(default)


def get_session_time_preset(minutes):
    minutes = int(minutes or DEFAULT_SESSION_MINUTES)
    if minutes in {20, 30, 40}:
        return str(minutes)
    if minutes >= 60:
        return "60+"
    return str(DEFAULT_SESSION_MINUTES)


def get_default_learning_profile():
    return {
        "goal": {
            "targetExam": "A-Level",
            "targetScore": None
        },
        "weaknessStudy": {
            "dailyTargetMinutes": 30,
            "preferredSessionMinutes": DEFAULT_SESSION_MINUTES,
            "preferredSessionPreset": str(DEFAULT_SESSION_MINUTES),
            "allowMultipleSessionsPerDay": True,
            "sessionTimeOptions": SESSION_TIME_OPTIONS
        }
    }


def get_learning_profile(user_id):
    profiles = load_json("user_learning_profile.json", {})
    return profiles.get(user_id, get_default_learning_profile())


def save_learning_profile(user_id, payload):
    profiles = load_json("user_learning_profile.json", {})
    current = profiles.get(user_id, get_default_learning_profile())

    goal = current.get("goal", {})
    weakness_study = current.get("weaknessStudy", {})

    # รองรับชื่อ field หลายแบบ เพื่อให้ใช้ร่วมกับหน้า register ได้ง่าย
    # studyTimeMinutes / studyTimePreset = เวลาที่ผู้ใช้เลือกตอนสมัคร เช่น 20, 30, 40, "60+"
    study_time_value = (
        payload.get("studyTimeMinutes")
        if "studyTimeMinutes" in payload
        else payload.get("studyTimePreset")
    )

    if "targetExam" in payload:
        goal["targetExam"] = payload.get("targetExam")
    if "targetScore" in payload:
        goal["targetScore"] = payload.get("targetScore")
    daily_value = payload.get("dailyTargetMinutes") if "dailyTargetMinutes" in payload else study_time_value
    if daily_value is not None:
        # รับได้ทั้ง 20/30/40/"60+" และตัวเลขมากกว่า 60 เช่น 90
        daily_minutes = normalize_minutes(daily_value, 30)
        weakness_study["dailyTargetMinutes"] = daily_minutes
        weakness_study["dailyTargetPreset"] = get_session_time_preset(daily_minutes)

    preferred_value = None
    if "preferredSessionMinutes" in payload:
        preferred_value = payload.get("preferredSessionMinutes")
    elif "preferredSessionPreset" in payload:
        preferred_value = payload.get("preferredSessionPreset")
    elif study_time_value is not None:
        # ถ้าหน้า register ส่งเวลาเดียวมา ให้ใช้เป็นค่าเริ่มต้นของ session ด้วย
        preferred_value = study_time_value

    if preferred_value is not None:
        preferred_minutes = normalize_minutes(preferred_value, DEFAULT_SESSION_MINUTES)
        weakness_study["preferredSessionMinutes"] = preferred_minutes
        weakness_study["preferredSessionPreset"] = get_session_time_preset(preferred_minutes)

    weakness_study["sessionTimeOptions"] = SESSION_TIME_OPTIONS
    weakness_study["allowMultipleSessionsPerDay"] = bool(payload.get("allowMultipleSessionsPerDay", True))

    profiles[user_id] = {
        "goal": goal,
        "weaknessStudy": weakness_study,
        "updatedAt": now_iso()
    }
    save_json("user_learning_profile.json", profiles)
    return profiles[user_id]


def get_concept_chapter(concept_id):
    if concept_id.startswith("algebra."):
        return "algebra"
    if concept_id.startswith("function."):
        return "function"
    return "unknown"


def estimate_question_count(available_minutes, avg_estimated_time_sec=90):
    """
    แปลงเวลาที่ผู้ใช้มีใน session นี้เป็นจำนวนข้อโดยประมาณ
    เผื่อเวลาอ่าน feedback/เฉลยด้วย buffer 1.25 เท่า
    """
    available_minutes = normalize_minutes(available_minutes, DEFAULT_SESSION_MINUTES)
    total_sec = available_minutes * 60
    buffer_multiplier = 1.25
    sec_per_question = avg_estimated_time_sec * buffer_multiplier
    count = int(total_sec // sec_per_question)
    return max(3, min(40, count))


def get_completed_minutes_today(user_id):
    sessions = load_json("study_sessions.json", [])
    today = today_date_utc()
    total = 0

    for session in sessions:
        if session.get("userId") != user_id:
            continue
        started_at = session.get("startedAt", "")
        if not started_at.startswith(today):
            continue
        total += int(session.get("actualMinutes") or session.get("plannedMinutes") or 0)

    return total


def recommend_session_minutes(user_id, available_minutes=None):
    profile = get_learning_profile(user_id)
    weakness_study = profile.get("weaknessStudy", {})

    if available_minutes is not None:
        return normalize_minutes(available_minutes, DEFAULT_SESSION_MINUTES)

    daily_target = int(weakness_study.get("dailyTargetMinutes", 30))
    preferred = normalize_minutes(weakness_study.get("preferredSessionMinutes", DEFAULT_SESSION_MINUTES), DEFAULT_SESSION_MINUTES)
    completed_today = get_completed_minutes_today(user_id)

    remaining = daily_target - completed_today

    # ถ้าทำครบเป้ารายวันแล้ว ยังให้เริ่ม session ใหม่ได้ตาม preferredSessionMinutes
    if remaining <= 0:
        return preferred

    # ถ้าเหลือน้อยกว่า preset ขั้นต่ำ ให้ยังแนะนำ session ตาม preset ที่ผู้ใช้เลือก
    # เพราะระบบไม่ได้บังคับให้ทำแค่ครั้งเดียวต่อวัน
    if remaining < 20:
        return preferred
    return normalize_minutes(min(preferred, remaining), preferred)


def get_recent_wrong_rate(user_id, concept_id, limit=5):
    """
    Rolling window: เฉลี่ยผลถูก/ผิดของ attempt ล่าสุด `limit` ครั้งต่อ concept
    (moving average แบบง่าย ใช้ป้อนเข้า calculate_priority)
    """
    attempts = load_json("attempts.json", [])
    questions = load_json("questions.json", [])
    question_map = {q.get("questionId"): q for q in questions}

    related_attempts = []

    for attempt in reversed(attempts):
        if attempt.get("userId") != user_id:
            continue

        question = question_map.get(attempt.get("questionId"))
        if not question:
            continue

        concept_keys = question.get("conceptKeys", [])
        if question.get("primaryConcept") == concept_id or concept_id in concept_keys:
            related_attempts.append(attempt)

        if len(related_attempts) >= limit:
            break

    if not related_attempts:
        return 0.0

    wrong_count = sum(1 for attempt in related_attempts if not attempt.get("isCorrect"))
    return wrong_count / len(related_attempts)


def calculate_priority(concept_id, mastery, focus_chapters, recent_wrong_rate=0):
    weakness_score = 1 - mastery
    chapter = get_concept_chapter(concept_id)

    goal_weight = 1.25 if chapter in focus_chapters else 0.75
    priority = ((weakness_score * 0.70) + (recent_wrong_rate * 0.30)) * goal_weight

    return round(priority, 4)


def distribute_questions(total_question_count, concept_priorities):
    if not concept_priorities:
        return []

    total_priority = sum(item["priority"] for item in concept_priorities)
    if total_priority <= 0:
        return []

    plan = []
    for item in concept_priorities:
        raw_count = total_question_count * (item["priority"] / total_priority)
        count = round(raw_count)
        if count > 0:
            plan.append({
                "conceptId": item["conceptId"],
                "targetQuestionCount": count,
                "completedQuestionCount": 0,
                "priority": item["priority"],
                "mastery": item.get("mastery", 0.5),
                "recentWrongRate": item.get("recentWrongRate", 0)
            })

    if not plan:
        first = concept_priorities[0]
        plan.append({
            "conceptId": first["conceptId"],
            "targetQuestionCount": total_question_count,
            "completedQuestionCount": 0,
            "priority": first["priority"],
            "mastery": first.get("mastery", 0.5),
            "recentWrongRate": first.get("recentWrongRate", 0)
        })

    current_total = sum(item["targetQuestionCount"] for item in plan)

    plan.sort(key=lambda x: x["priority"], reverse=True)

    while current_total < total_question_count:
        plan[0]["targetQuestionCount"] += 1
        current_total += 1

    while current_total > total_question_count and len(plan) > 1:
        plan[-1]["targetQuestionCount"] -= 1
        current_total -= 1
        if plan[-1]["targetQuestionCount"] <= 0:
            plan.pop()

    return plan


def create_session_plan(user_id, session_id=None, mode="weakness_repair", available_minutes=None, allowed_chapters=None):
    session_id = session_id or f"s_{uuid.uuid4().hex[:10]}"
    profile = get_learning_profile(user_id)
    # ขอบเขตเนื้อหาตอนนี้ถูกกำหนดจากระบบ ไม่ให้ผู้ใช้เลือก focusChapters ตอน register
    focus_chapters = allowed_chapters or DEFAULT_SCOPE_CHAPTERS

    all_mastery = load_json("user_mastery.json", {})
    user_mastery = all_mastery.get(user_id, {})
    # ยังไม่มี user_mastery เลย = session แรกของผู้ใช้ใหม่ (placement/เช็กพื้นฐาน)
    is_first_session = not user_mastery

    planned_minutes = recommend_session_minutes(user_id, available_minutes)
    if is_first_session:
        # placement ต้องได้จำนวนข้อคงที่เท่ากันทุกคน ไม่ผันตามเวลาที่เลือกไว้ตอนสมัคร
        planned_question_count = PLACEMENT_QUESTION_COUNT 
    else:
        planned_question_count = estimate_question_count(planned_minutes)

    concept_priorities = []

    concept_pool = list(user_mastery.keys()) if user_mastery else DEFAULT_CONCEPTS
    for concept_id in concept_pool:
        chapter = get_concept_chapter(concept_id)
        if chapter not in focus_chapters:
            continue

        mastery = float(user_mastery.get(concept_id, 0.50))
        recent_wrong_rate = get_recent_wrong_rate(user_id, concept_id)
        priority = calculate_priority(concept_id, mastery, focus_chapters, recent_wrong_rate)
        concept_priorities.append({
            "conceptId": concept_id,
            "mastery": mastery,
            "recentWrongRate": recent_wrong_rate,
            "priority": priority
        })

    if not concept_priorities:
        for concept_id in DEFAULT_CONCEPTS:
            if get_concept_chapter(concept_id) in focus_chapters:
                concept_priorities.append({
                    "conceptId": concept_id,
                    "mastery": 0.50,
                    "recentWrongRate": 0,
                    "priority": calculate_priority(concept_id, 0.50, focus_chapters, 0)
                })

    concept_priorities.sort(key=lambda x: x["priority"], reverse=True)

    # session แรกของผู้ใช้ใหม่ (is_first_session คำนวณไว้แล้วด้านบน) = placement/เช็กพื้นฐาน
    # ต้องกระจายโจทย์ให้ครบทุก concept ใน DEFAULT_CONCEPTS เพื่อสร้าง baseline mastery
    # ของทุก concept ตั้งแต่ต้น ไม่ใช่แค่ 3 concept แรกที่ priority เท่ากันแล้วถูกเลือกซ้ำเดิมทุกครั้ง
    concepts_for_plan = concept_priorities if is_first_session else concept_priorities[:3]

    # ใช้ top 3 concept ต่อ session ปกติ เพื่อไม่ให้ session กระจายเกินไป
    target_concept_plan = distribute_questions(planned_question_count, concepts_for_plan)

    session_plan = {
        "sessionId": session_id,
        "userId": user_id,
        "mode": mode,
        "status": "active",
        "plannedMinutes": planned_minutes,
        "plannedSessionPreset": get_session_time_preset(planned_minutes),
        "sessionTimeOptions": SESSION_TIME_OPTIONS,
        "plannedQuestionCount": planned_question_count,
        "completedQuestionCount": 0,
        "targetConceptPlan": target_concept_plan,
        "recentQuestionIds": [],
        "allowedChapters": focus_chapters,
        "createdAt": now_iso(),
        "updatedAt": now_iso()
    }

    all_plans = load_json("session_plans.json", {})
    all_plans[session_id] = session_plan
    save_json("session_plans.json", all_plans)

    sessions = load_json("study_sessions.json", [])
    if not any(s.get("sessionId") == session_id for s in sessions):
        sessions.append({
            "sessionId": session_id,
            "userId": user_id,
            "mode": mode,
            "status": "active",
            "plannedMinutes": planned_minutes,
            "actualMinutes": None,
            "plannedQuestionCount": planned_question_count,
            "completedQuestionCount": 0,
            "startedAt": now_iso(),
            "endedAt": None
        })
        save_json("study_sessions.json", sessions)

    return session_plan


def get_session_plan(session_id):
    all_plans = load_json("session_plans.json", {})
    return all_plans.get(session_id)


def save_session_plan(session_plan):
    all_plans = load_json("session_plans.json", {})
    session_plan["updatedAt"] = now_iso()
    all_plans[session_plan["sessionId"]] = session_plan
    save_json("session_plans.json", all_plans)
    return session_plan


def choose_next_target_from_plan(session_plan):
    if not session_plan:
        return None

    target_plan = session_plan.get("targetConceptPlan", [])
    if not target_plan:
        return None

    remaining = []
    for item in target_plan:
        target = int(item.get("targetQuestionCount", 0))
        completed = int(item.get("completedQuestionCount", 0))
        if completed < target:
            remaining.append(item)

    if not remaining:
        return target_plan[0].get("conceptId")

    remaining.sort(
        key=lambda x: (
            int(x.get("targetQuestionCount", 0)) - int(x.get("completedQuestionCount", 0)),
            float(x.get("priority", 0))
        ),
        reverse=True
    )
    return remaining[0].get("conceptId")


def update_session_progress(session_id, question):
    session_plan = get_session_plan(session_id)
    if not session_plan:
        return None

    primary_concept = question.get("primaryConcept")
    concept_keys = question.get("conceptKeys", [])

    matched = False
    for item in session_plan.get("targetConceptPlan", []):
        concept_id = item.get("conceptId")
        if concept_id == primary_concept or concept_id in concept_keys:
            item["completedQuestionCount"] = int(item.get("completedQuestionCount", 0)) + 1
            matched = True
            break

    if not matched and session_plan.get("targetConceptPlan"):
        session_plan["targetConceptPlan"][0]["completedQuestionCount"] = int(
            session_plan["targetConceptPlan"][0].get("completedQuestionCount", 0)
        ) + 1

    session_plan["completedQuestionCount"] = int(session_plan.get("completedQuestionCount", 0)) + 1
    save_session_plan(session_plan)

    sessions = load_json("study_sessions.json", [])
    for session in sessions:
        if session.get("sessionId") == session_id:
            session["completedQuestionCount"] = session_plan["completedQuestionCount"]
            break
    save_json("study_sessions.json", sessions)

    return session_plan


def is_session_completed(session_plan):
    if not session_plan:
        return False
    return int(session_plan.get("completedQuestionCount", 0)) >= int(session_plan.get("plannedQuestionCount", 0))


def end_session(user_id, session_id, actual_minutes=None, completed_question_count=None):
    session_plan = get_session_plan(session_id)
    if not session_plan:
        return None
    if session_plan.get("userId") != user_id:
        return None

    if completed_question_count is not None:
        session_plan["completedQuestionCount"] = int(completed_question_count)
    session_plan["status"] = "completed"
    save_session_plan(session_plan)

    sessions = load_json("study_sessions.json", [])
    for session in sessions:
        if session.get("sessionId") == session_id and session.get("userId") == user_id:
            session["status"] = "completed"
            session["actualMinutes"] = int(actual_minutes or session.get("plannedMinutes") or 0)
            session["completedQuestionCount"] = int(session_plan.get("completedQuestionCount", 0))
            session["endedAt"] = now_iso()
            break
    else:
        sessions.append({
            "sessionId": session_id,
            "userId": user_id,
            "mode": session_plan.get("mode", "weakness_repair"),
            "status": "completed",
            "plannedMinutes": session_plan.get("plannedMinutes"),
            "actualMinutes": int(actual_minutes or session_plan.get("plannedMinutes") or 0),
            "plannedQuestionCount": session_plan.get("plannedQuestionCount"),
            "completedQuestionCount": int(session_plan.get("completedQuestionCount", 0)),
            "startedAt": session_plan.get("createdAt"),
            "endedAt": now_iso()
        })

    save_json("study_sessions.json", sessions)
    return session_plan


# ============================================================
# Coverage + Promotion (แบบที่ 2: coverage อิงโจทย์ที่มีจริง)
# ============================================================

def _current_group(user_id):
    """คืน targetScore ปัจจุบันของผู้ใช้ (40/60/80) default 40 ถ้ายังไม่ตั้ง"""
    profile = get_learning_profile(user_id)
    ts = (profile.get("goal") or {}).get("targetScore")
    if ts in (40, 60, 80):
        return ts
    return 40


def concepts_with_published_questions_for_group(group):
    """
    แบบที่ 2: หา concept ที่มีโจทย์ status='published' และ difficultyBucket
    ตรงกับกลุ่มที่กำหนด — ตัวส่วนของ coverage จะโตเองเมื่อคลังโจทย์โต
    """
    buckets = GROUP_DIFFICULTY_BUCKETS.get(group, set())
    questions = load_json("questions.json", [])
    concept_ids = set()
    for q in questions:
        if q.get("status") != "published":
            continue
        if q.get("difficultyBucket") not in buckets:
            continue
        primary = q.get("primaryConcept")
        if primary:
            concept_ids.add(primary)
    return concept_ids


def calculate_coverage(user_id, group=None):
    """
    coverage = (concept ที่ผู้ใช้เคยตอบ ∩ concept ที่มีโจทย์ของกลุ่มนี้)
               / (concept ที่มีโจทย์ของกลุ่มนี้ทั้งหมด)
    """
    if group is None:
        group = _current_group(user_id)

    relevant = concepts_with_published_questions_for_group(group)
    if not relevant:
        return {
            "coverage": 0.0,
            "attemptedRelevant": 0,
            "totalRelevant": 0,
            "group": group
        }

    all_mastery = load_json("user_mastery.json", {})
    attempted = set((all_mastery.get(user_id) or {}).keys())
    attempted_relevant = attempted & relevant

    return {
        "coverage": round(len(attempted_relevant) / len(relevant), 4),
        "attemptedRelevant": len(attempted_relevant),
        "totalRelevant": len(relevant),
        "group": group
    }


def evaluate_promotion(user_id):
    """
    ตรวจว่าผู้ใช้พร้อมเลื่อนกลุ่มหรือยัง และถ้าพร้อม ควร auto-promote หรือถามก่อน

    คืน dict:
      status: 'not_ready' | 'auto_promote' | 'ask_user' | 'max_group'
      currentGroup, nextGroup, overallMastery, coverage, reason
    """
    from services.mastery import calculate_overall_mastery

    group = _current_group(user_id)

    # กลุ่ม 80 คือสูงสุดแล้ว
    if group not in NEXT_GROUP:
        return {"status": "max_group", "currentGroup": group, "reason": "อยู่กลุ่มสูงสุดแล้ว"}

    all_mastery = load_json("user_mastery.json", {})
    user_mastery = all_mastery.get(user_id, {})
    overall_info = calculate_overall_mastery(user_mastery)
    overall = overall_info["overallMastery"]

    coverage_info = calculate_coverage(user_id, group)
    coverage = coverage_info["coverage"]

    next_group = NEXT_GROUP[group]
    threshold = PROMOTION_THRESHOLD[group]

    base = {
        "currentGroup": group,
        "nextGroup": next_group,
        "overallMastery": overall,
        "coverage": coverage,
        "threshold": threshold,
        "coverageGate": COVERAGE_GATE,
    }

    # ยังไม่ถึงเกณฑ์ mastery หรือ coverage
    if overall is None or overall < threshold:
        return {**base, "status": "not_ready",
                "reason": f"overallMastery ({overall}) ยังไม่ถึงเกณฑ์ {threshold}"}
    if coverage < COVERAGE_GATE:
        return {**base, "status": "not_ready",
                "reason": f"coverage ({coverage}) ยังไม่ถึงเกณฑ์ {COVERAGE_GATE}"}

    # ถึงเกณฑ์แล้ว — เช็คว่าเกินเพดานเป้าหมายไหม
    profile = get_learning_profile(user_id)
    target_exam = (profile.get("goal") or {}).get("targetExam", "A-Level")
    ceiling = EXAM_CEILING.get(target_exam, 80)

    if next_group <= ceiling:
        return {**base, "status": "auto_promote",
                "reason": f"nextGroup ({next_group}) ยังอยู่ในเป้าหมาย {target_exam} (เพดาน {ceiling})"}

    # เกินเพดาน — ต้องถามผู้ใช้ก่อน แต่เช็ค cooldown ด้วย
    if _promotion_in_cooldown(profile):
        return {**base, "status": "not_ready",
                "reason": "ผู้ใช้เพิ่งปฏิเสธ promotion ยังอยู่ในช่วง cooldown"}

    return {**base, "status": "ask_user", "targetExam": target_exam, "examCeiling": ceiling,
            "reason": f"เก่งเกินเป้าหมาย {target_exam} — ต้องถามก่อนเลื่อนไป {next_group}"}


def _promotion_in_cooldown(profile):
    declined_at = (profile.get("goal") or {}).get("promotionDeclinedAt")
    if not declined_at:
        return False
    try:
        declined_dt = datetime.fromisoformat(declined_at.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return False
    elapsed_days = (datetime.now(timezone.utc) - declined_dt).days
    return elapsed_days < PROMOTION_COOLDOWN_DAYS


def apply_promotion(user_id, new_group, new_target_exam=None):
    """เลื่อนกลุ่มจริง (ใช้ทั้ง auto_promote และเมื่อผู้ใช้ตอบ accept)"""
    profiles = load_json("user_learning_profile.json", {})
    current = profiles.get(user_id, get_default_learning_profile())
    goal = current.get("goal", {})
    goal["targetScore"] = new_group
    if new_target_exam:
        goal["targetExam"] = new_target_exam
    goal.pop("promotionDeclinedAt", None)  # เลื่อนแล้วล้าง cooldown
    current["goal"] = goal
    current["updatedAt"] = now_iso()
    profiles[user_id] = current
    save_json("user_learning_profile.json", profiles)
    return current


def decline_promotion(user_id):
    """ผู้ใช้ปฏิเสธการเลื่อนกลุ่ม — ตั้ง cooldown + เปิดโหมดฝึกความไว"""
    profiles = load_json("user_learning_profile.json", {})
    current = profiles.get(user_id, get_default_learning_profile())
    goal = current.get("goal", {})
    goal["promotionDeclinedAt"] = now_iso()
    goal["speedMode"] = True   # ฝึกความไวที่ระดับเดิม แทนการเพิ่มความยาก
    current["goal"] = goal
    current["updatedAt"] = now_iso()
    profiles[user_id] = current
    save_json("user_learning_profile.json", profiles)
    return current


def question_count_for_group(group, minutes):
    """
    จำนวนข้อต่อ session ตามกลุ่ม + เวลาที่เลือก
    (ทางเลือก B: ใช้ค่าคงที่เฉลี่ยตามกลุ่ม ไม่พึ่ง estimatedTimeSec รายข้อ)
    """
    avg_sec = AVG_TIME_PER_QUESTION_SEC.get(group, 120)
    count = int((minutes * 60) // avg_sec)
    return max(1, count)

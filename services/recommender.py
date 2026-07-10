from services.storage import load_json, save_json

DEFAULT_CONCEPTS = [
    "algebra.simplify",
    "algebra.linear_equation",
    "algebra.factor",
    "function.evaluation",
    "function.composition",
    "function.domain_range"
]


def get_question_by_id(question_id):
    questions = load_json("questions.json", [])

    for question in questions:
        if question["questionId"] == question_id:
            return question

    return None


def get_choice(question, choice_id):
    for choice in question.get("choices", []):
        if choice["choiceId"] == choice_id:
            return choice

    return None


def build_question_index():
    questions = load_json("questions.json", [])
    index = []

    for q in questions:
        if q.get("status") != "published":
            continue

        index.append({
            "questionId": q["questionId"],
            "chapter": q.get("chapter"),
            "primaryConcept": q["primaryConcept"],
            "conceptKeys": q.get("conceptKeys", []),
            "mistakeKeys": q.get("mistakeKeys", []),
            "probeType": q.get("probeType", "main_assessment"),
            "difficulty": q.get("difficulty", 0.5),
            "difficultyBucket": q.get("difficultyBucket", "medium"),
            "estimatedTimeSec": q.get("estimatedTimeSec", 90)
        })

    return index


def get_mistake_by_id(mistake_id):
    if not mistake_id:
        return None

    mistakes = load_json("mistakes.json", [])

    for mistake in mistakes:
        if mistake["id"] == mistake_id:
            return mistake

    return None


def get_plan_concepts(session_plan):
    if not session_plan:
        return []
    return [item.get("conceptId") for item in session_plan.get("targetConceptPlan", []) if item.get("conceptId")]


def get_next_plan_target(session_plan):
    """
    ใช้เลือก concept ที่ session plan ยังทำไม่ครบก่อน
    ทำให้ recommender ไม่เลือกข้อแบบลอย ๆ แต่ยึดตามเวลาและเป้าหมายของ session ด้วย
    """
    if not session_plan:
        return None

    target_plan = session_plan.get("targetConceptPlan", [])
    if not target_plan:
        return None

    remaining = []
    for item in target_plan:
        target_count = int(item.get("targetQuestionCount", 0))
        completed_count = int(item.get("completedQuestionCount", 0))
        if completed_count < target_count:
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


def choose_target_from_mistake(mistake, user_mastery):
    """
    เลือก targetConcept จาก mistake.route
    - prerequisite mastery ต่ำกว่า 0.60 ให้ย้อนกลับไป prerequisite ก่อน
    - ถ้า prerequisite พอได้แล้ว ให้ไป repair concept หลัก
    """
    route = mistake.get("route", [])

    for step in route:
        concept = step["targetConcept"]
        mastery = user_mastery.get(concept, 0.5)

        if mastery < 0.6:
            return {
                "targetConcept": concept,
                "probeType": step["probeType"]
            }

    return {
        "targetConcept": mistake["directDiagnosisConcept"],
        "probeType": "repair_probe"
    }


def score_question(
    question_index_item,
    target_concept,
    probe_type,
    current_question_id,
    recent_question_ids,
    user_mastery,
    difficulty_policy="adaptive",
    session_plan=None
):
    score = 0

    if question_index_item["questionId"] == current_question_id:
        return -999

    if question_index_item["questionId"] in recent_question_ids:
        return -999

    if question_index_item["primaryConcept"] == target_concept:
        score += 55

    if target_concept in question_index_item["conceptKeys"]:
        score += 30

    if question_index_item["probeType"] == probe_type:
        score += 22

    # bonus จาก session plan: ถ้าข้อนี้อยู่ใน concept ที่แผนกำหนดไว้ จะถูกเลือกง่ายขึ้น
    plan_concepts = get_plan_concepts(session_plan)
    if plan_concepts:
        if question_index_item["primaryConcept"] in plan_concepts:
            score += 14
        for concept_id in plan_concepts:
            if concept_id in question_index_item["conceptKeys"]:
                score += 6
                break

    mastery = user_mastery.get(target_concept, 0.5)
    difficulty = question_index_item["difficulty"]

    if difficulty_policy == "same_or_easier":
        # ใช้หลังตอบผิด: ไม่ควรยากเกิน mastery ปัจจุบัน
        if difficulty > mastery + 0.10:
            score -= 35
        difficulty_gap = abs(difficulty - min(mastery, 0.65))
    elif difficulty_policy == "slightly_harder":
        # ใช้หลังตอบถูก: ให้ยากขึ้นนิดเดียว
        target_difficulty = min(0.90, mastery + 0.10)
        difficulty_gap = abs(difficulty - target_difficulty)
    else:
        difficulty_gap = abs(difficulty - mastery)

    score -= difficulty_gap * 25

    if mastery < 0.45 and difficulty > 0.60:
        score -= 35

    allowed_chapters = []
    if session_plan:
        allowed_chapters = session_plan.get("allowedChapters", [])
    if allowed_chapters and question_index_item.get("chapter") not in allowed_chapters:
        score -= 80

    return score


def select_next_question(
    target_concept,
    probe_type,
    current_question_id,
    recent_question_ids,
    user_mastery,
    difficulty_policy="adaptive",
    session_plan=None
):
    question_index = build_question_index()
    scored_questions = []

    for item in question_index:
        score = score_question(
            question_index_item=item,
            target_concept=target_concept,
            probe_type=probe_type,
            current_question_id=current_question_id,
            recent_question_ids=recent_question_ids,
            user_mastery=user_mastery,
            difficulty_policy=difficulty_policy,
            session_plan=session_plan
        )

        scored_questions.append({
            "questionId": item["questionId"],
            "score": score
        })

    scored_questions.sort(key=lambda x: x["score"], reverse=True)

    if not scored_questions or scored_questions[0]["score"] < 0:
        return None

    return scored_questions[0]["questionId"]


def build_branch_for_choice(
    current_question,
    choice,
    user_mastery,
    recent_question_ids,
    session_plan=None
):
    current_question_id = current_question["questionId"]
    choice_id = choice["choiceId"]

    if choice.get("isCorrect"):
        condition_value = "correct"
        # ถ้ามี session plan ให้ไปตาม concept ที่ยังเหลือในแผนก่อน
        target_concept = get_next_plan_target(session_plan) or current_question["primaryConcept"]
        probe_type = "main_assessment"
        difficulty_policy = "slightly_harder"
        mistake_id = None
    else:
        mistake_id = choice.get("mistakeId")
        mistake = get_mistake_by_id(mistake_id)
        difficulty_policy = "same_or_easier"

        if mistake is None:
            condition_value = mistake_id
            target_concept = current_question["primaryConcept"]
            probe_type = "repair_probe"
        else:
            target_info = choose_target_from_mistake(mistake, user_mastery)
            condition_value = mistake_id
            target_concept = target_info["targetConcept"]
            probe_type = target_info["probeType"]

    next_question_id = select_next_question(
        target_concept=target_concept,
        probe_type=probe_type,
        current_question_id=current_question_id,
        recent_question_ids=recent_question_ids,
        user_mastery=user_mastery,
        difficulty_policy=difficulty_policy,
        session_plan=session_plan
    )

    return {
        "conditionValue": condition_value,
        "choiceId": choice_id,
        "mistakeId": mistake_id,
        "nextQuestionId": next_question_id,
        "targetConcept": target_concept,
        "probeType": probe_type,
        "difficultyPolicy": difficulty_policy
    }


def prepare_recommendation_queue(
    user_id,
    session_id,
    current_question_id,
    recent_question_ids,
    session_plan=None
):
    current_question = get_question_by_id(current_question_id)

    if current_question is None:
        return None

    all_mastery = load_json("user_mastery.json", {})
    user_mastery = all_mastery.get(user_id, {})

    branches = []

    for choice in current_question.get("choices", []):
        branches.append(
            build_branch_for_choice(
                current_question=current_question,
                choice=choice,
                user_mastery=user_mastery,
                recent_question_ids=recent_question_ids,
                session_plan=session_plan
            )
        )

    queue_id = f"rq_{session_id}_{current_question_id}"

    queue_data = {
        "queueId": queue_id,
        "sessionId": session_id,
        "userId": user_id,
        "currentQuestionId": current_question_id,
        "masterySnapshot": user_mastery,
        "sessionPlanSnapshot": session_plan,
        "branches": branches
    }

    all_queues = load_json("recommendation_queue.json", {})
    all_queues[queue_id] = queue_data
    save_json("recommendation_queue.json", all_queues)

    return queue_data


def recompute_branch_for_choice(
    user_id,
    session_id,
    current_question_id,
    selected_choice_id,
    recent_question_ids,
    session_plan=None
):
    """
    ใช้แก้ปัญหา queue ที่เตรียมไว้ด้วย mastery เก่า
    หลังตอบเสร็จ ถ้า mastery เปลี่ยนเยอะ จะ recompute เฉพาะ branch ที่ผู้ใช้เลือกจริง
    """
    current_question = get_question_by_id(current_question_id)
    if current_question is None:
        return None

    choice = get_choice(current_question, selected_choice_id)
    if choice is None:
        return None

    all_mastery = load_json("user_mastery.json", {})
    user_mastery = all_mastery.get(user_id, {})

    new_branch = build_branch_for_choice(
        current_question=current_question,
        choice=choice,
        user_mastery=user_mastery,
        recent_question_ids=recent_question_ids,
        session_plan=session_plan
    )

    queue_id = f"rq_{session_id}_{current_question_id}"
    all_queues = load_json("recommendation_queue.json", {})
    queue = all_queues.get(queue_id, {
        "queueId": queue_id,
        "sessionId": session_id,
        "userId": user_id,
        "currentQuestionId": current_question_id,
        "branches": []
    })

    updated = False
    for index, branch in enumerate(queue.get("branches", [])):
        if branch.get("choiceId") == selected_choice_id:
            queue["branches"][index] = new_branch
            updated = True
            break

    if not updated:
        queue.setdefault("branches", []).append(new_branch)

    queue["masterySnapshot"] = user_mastery
    queue["sessionPlanSnapshot"] = session_plan
    all_queues[queue_id] = queue
    save_json("recommendation_queue.json", all_queues)

    return new_branch


def get_prepared_next_question(
    session_id,
    current_question_id,
    selected_choice_id
):
    queue_id = f"rq_{session_id}_{current_question_id}"
    all_queues = load_json("recommendation_queue.json", {})

    queue = all_queues.get(queue_id)

    if queue is None:
        return None

    for branch in queue.get("branches", []):
        if branch["choiceId"] == selected_choice_id:
            return branch

    return None


def select_first_question(user_id, recent_question_ids=None, allowed_chapters=None):
    """
    เลือกข้อแรกของ session แบบเดิม:
    - user ใหม่: เลือก main_assessment ระดับง่าย-กลาง
    - user เดิม: เลือก concept ที่ mastery ต่ำสุด แล้วหาโจทย์ที่ตรง concept
    """
    recent_question_ids = recent_question_ids or []
    allowed_chapters = allowed_chapters or ["algebra", "function"]

    all_mastery = load_json("user_mastery.json", {})
    user_mastery = all_mastery.get(user_id, {})

    question_index = build_question_index()
    question_index = [
        q for q in question_index
        if q.get("chapter") in allowed_chapters and q["questionId"] not in recent_question_ids
    ]

    if not question_index:
        return None

    if not user_mastery:
        candidates = [q for q in question_index if q["probeType"] == "main_assessment"] or question_index
        candidates.sort(key=lambda q: abs(q["difficulty"] - 0.45))
        return candidates[0]["questionId"]

    concept_scores = []
    for concept in DEFAULT_CONCEPTS:
        concept_scores.append({
            "concept": concept,
            "mastery": user_mastery.get(concept, 0.50)
        })
    concept_scores.sort(key=lambda x: x["mastery"])

    for item in concept_scores:
        question_id = select_next_question(
            target_concept=item["concept"],
            probe_type="main_assessment",
            current_question_id="",
            recent_question_ids=recent_question_ids,
            user_mastery=user_mastery,
            difficulty_policy="adaptive"
        )
        if question_id:
            q = get_question_by_id(question_id)
            if q and q.get("chapter") in allowed_chapters:
                return question_id

    question_index.sort(key=lambda q: abs(q["difficulty"] - 0.50))
    return question_index[0]["questionId"]


def select_first_question_for_session_plan(user_id, session_plan, recent_question_ids=None):
    """
    เลือกข้อแรกโดยอิง session plan ที่สร้างจากเป้าหมายและเวลาของผู้ใช้
    """
    recent_question_ids = recent_question_ids or []
    allowed_chapters = session_plan.get("allowedChapters", ["algebra", "function"]) if session_plan else ["algebra", "function"]

    all_mastery = load_json("user_mastery.json", {})
    user_mastery = all_mastery.get(user_id, {})
    target_concept = get_next_plan_target(session_plan)

    if target_concept:
        question_id = select_next_question(
            target_concept=target_concept,
            probe_type="main_assessment",
            current_question_id="",
            recent_question_ids=recent_question_ids,
            user_mastery=user_mastery,
            difficulty_policy="adaptive",
            session_plan=session_plan
        )
        if question_id:
            question = get_question_by_id(question_id)
            if question and question.get("chapter") in allowed_chapters:
                return question_id

    return select_first_question(
        user_id=user_id,
        recent_question_ids=recent_question_ids,
        allowed_chapters=allowed_chapters
    )

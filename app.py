from flask import Flask, request, jsonify, render_template
from datetime import datetime, timezone
from threading import Thread
import uuid

from database import init_db
from login.registor import register_bp
from login.login import login_bp

from services.auth import require_user_id
from services.storage import load_json, save_json
from services.mastery import update_user_mastery_for_attempt
from services.dashboard import build_dashboard_data
from services.analytics import build_analytics
from services.todo import list_todos, add_user_todo, toggle_done, delete_todo
from services.content import list_chapters, get_concept
from services.history import list_past_sessions, get_session_detail
from services.session_planner import (
    save_learning_profile,
    get_learning_profile,
    get_session_time_options,
    create_session_plan,
    get_session_plan,
    update_session_progress,
    is_session_completed,
    end_session,
    evaluate_promotion,
    apply_promotion,
    decline_promotion,
    calculate_coverage,
    question_count_for_group
)
from services.recommender import (
    get_question_by_id,
    get_choice,
    get_mistake_by_id,
    prepare_recommendation_queue,
    recompute_branch_for_choice,
    get_prepared_next_question,
    select_first_question_for_session_plan,
    select_first_question
)

app = Flask(__name__)

app.register_blueprint(register_bp)
app.register_blueprint(login_bp)

RECOMPUTE_BRANCH_THRESHOLD = 0.05


@app.route("/", methods=["GET"])
def page_login():
    return render_template("login.html")


@app.route("/register", methods=["GET"])
def page_register():
    return render_template("register.html")


@app.route("/welcome", methods=["GET"])
def page_welcome():
    return render_template("welcome.html")


@app.route("/netsat", methods=["GET"])
def page_netsat():
    return render_template("netsat.html")


@app.route("/practice", methods=["GET"])
def page_practice():
    return render_template("practice.html")


@app.route("/dashboard", methods=["GET"])
def page_dashboard():
    return render_template("dashboard.html")


@app.route("/api/dashboard", methods=["GET"])
@require_user_id
def read_dashboard(user_id):
    return jsonify(build_dashboard_data(user_id)), 200


# ==================== Promotion (เลื่อนกลุ่มเป้าหมาย 40->60->80) ====================

@app.route("/api/promotion/status", methods=["GET"])
@require_user_id
def api_promotion_status(user_id):
    """
    ตรวจว่าผู้ใช้พร้อมเลื่อนกลุ่มไหม + auto-promote ให้เลยถ้าอยู่ในเป้าหมาย
    frontend เรียก endpoint นี้ (เช่นตอนเปิด dashboard) เพื่อรู้ว่าต้องขึ้น popup ถามไหม
    """
    result = evaluate_promotion(user_id)

    # ถ้า auto ได้ (ยังอยู่ในเป้าหมาย) ให้เลื่อนเลยแล้วรายงานกลับ
    if result.get("status") == "auto_promote":
        apply_promotion(user_id, result["nextGroup"])
        result["promoted"] = True

    return jsonify(result), 200


@app.route("/api/promotion/respond", methods=["POST"])
@require_user_id
def api_promotion_respond(user_id):
    """
    รับคำตอบจากผู้ใช้เมื่อระบบถามว่าจะเลื่อนเกินเป้าหมายไหม
    body: { "accept": true/false, "newTargetExam": "A-Level" (optional เมื่อ accept) }
    """
    data = request.get_json(silent=True) or {}
    accept = bool(data.get("accept"))

    # ตรวจสถานะปัจจุบันก่อน กันการยิงมั่ว
    status = evaluate_promotion(user_id)
    if status.get("status") != "ask_user":
        return jsonify({"message": "ตอนนี้ยังไม่มีการถามเลื่อนกลุ่มที่ค้างอยู่", "current": status}), 409

    if accept:
        new_exam = data.get("newTargetExam")  # เช่นเปลี่ยนเป้าจาก NETSAT เป็น A-Level
        profile = apply_promotion(user_id, status["nextGroup"], new_target_exam=new_exam)
        return jsonify({"accepted": True, "newGroup": status["nextGroup"], "profile": profile}), 200
    else:
        profile = decline_promotion(user_id)
        return jsonify({"accepted": False, "cooldownDays": 14, "speedMode": True, "profile": profile}), 200


@app.route("/api/promotion/coverage", methods=["GET"])
@require_user_id
def api_promotion_coverage(user_id):
    """ดู coverage ปัจจุบัน (สำหรับ debug / แสดงความคืบหน้าสู่การเลื่อนกลุ่ม)"""
    return jsonify(calculate_coverage(user_id)), 200


# ==================== หน้าใหม่: เช็กพื้นฐาน / สรุป / ข้อสอบย้อนหลัง / โหมดแก้จุดอ่อน / วิเคราะห์ / to-do ====================

@app.route("/placement", methods=["GET"])
def page_placement():
    return render_template("placement.html")


@app.route("/review", methods=["GET"])
def page_review():
    return render_template("review.html")


@app.route("/past-exams", methods=["GET"])
def page_past_exams():
    return render_template("past_exams.html")


@app.route("/weakness", methods=["GET"])
def page_weakness():
    return render_template("weakness.html")


@app.route("/analytics", methods=["GET"])
def page_analytics():
    # หน้าวิเคราะห์รวมอยู่ในหน้า weakness (ใช้ /api/analytics เป็นแหล่งข้อมูล)
    return render_template("weakness.html")


@app.route("/todo", methods=["GET"])
def page_todo():
    return render_template("todo.html")


# ==================== JSON API ที่หน้าเว็บใหม่ใช้ ====================

@app.route("/api/content/chapters", methods=["GET"])
def api_content_chapters():
    return jsonify({"chapters": list_chapters()}), 200


@app.route("/api/content/concept/<concept_id>", methods=["GET"])
def api_content_concept(concept_id):
    concept = get_concept(concept_id)
    if not concept:
        return jsonify({"message": "ไม่พบเนื้อหาของ concept นี้"}), 404
    return jsonify(concept), 200


@app.route("/api/history/sessions", methods=["GET"])
@require_user_id
def api_history_sessions(user_id):
    return jsonify({"sessions": list_past_sessions(user_id)}), 200


@app.route("/api/history/session/<session_id>", methods=["GET"])
@require_user_id
def api_history_session_detail(user_id, session_id):
    detail = get_session_detail(user_id, session_id)
    if not detail:
        return jsonify({"message": "ไม่พบ session นี้"}), 404
    return jsonify(detail), 200


@app.route("/api/analytics", methods=["GET"])
@require_user_id
def api_analytics(user_id):
    granularity = request.args.get("granularity", "week")
    return jsonify(build_analytics(user_id, granularity)), 200


@app.route("/api/todo", methods=["GET"])
@require_user_id
def api_todo_list(user_id):
    return jsonify({"items": list_todos(user_id)}), 200


@app.route("/api/todo", methods=["POST"])
@require_user_id
def api_todo_add(user_id):
    data = request.get_json(silent=True) or {}
    item = add_user_todo(user_id, data.get("text"))
    if not item:
        return jsonify({"message": "ข้อความว่าง"}), 400
    return jsonify(item), 201


@app.route("/api/todo/<todo_id>/toggle", methods=["POST"])
@require_user_id
def api_todo_toggle(user_id, todo_id):
    item = toggle_done(user_id, todo_id)
    if not item:
        return jsonify({"message": "ไม่พบรายการ"}), 404
    return jsonify(item), 200


@app.route("/api/todo/<todo_id>", methods=["DELETE"])
@require_user_id
def api_todo_delete(user_id, todo_id):
    if not delete_todo(user_id, todo_id):
        return jsonify({"message": "ไม่พบรายการ"}), 404
    return jsonify({"deleted": True}), 200


def hide_answer(question):
    if question is None:
        return None

    safe_question = question.copy()
    safe_question.pop("hints", None)
    safe_choices = []

    for choice in question.get("choices", []):
        safe_choices.append({
            "choiceId": choice["choiceId"],
            "text": choice["text"]
        })

    safe_question["choices"] = safe_choices
    return safe_question


def prepare_queue_background(user_id, session_id, question_id, recent_question_ids, session_plan=None):
    thread = Thread(
        target=prepare_recommendation_queue,
        args=(user_id, session_id, question_id, recent_question_ids, session_plan),
        daemon=True
    )
    thread.start()


@app.route("/profile/learning-goal", methods=["GET"])
@require_user_id
def read_learning_goal(user_id):
    return jsonify({
        "message": "โหลด learning profile สำเร็จ",
        "profile": get_learning_profile(user_id)
    }), 200


@app.route("/profile/session-time-options", methods=["GET"])
@require_user_id
def read_session_time_options(user_id):
    return jsonify({
        "message": "โหลดตัวเลือกเวลา session สำเร็จ",
        "options": get_session_time_options(),
        "note": "60+ หมายถึงอย่างน้อย 60 นาที ถ้าต้องการมากกว่า 60 ให้ส่ง availableMinutes เป็นตัวเลข เช่น 75 หรือ 90"
    }), 200


@app.route("/profile/learning-goal", methods=["POST"])
@require_user_id
def update_learning_goal(user_id):
    """
    ตั้งเป้าหมายและเวลาที่มีสำหรับแก้จุดอ่อน
    ตัวอย่าง body:
    {
      "targetExam": "A-Level",
      "targetScore": 70,
      "dailyTargetMinutes": 30,
      "preferredSessionMinutes": 20,
      "preferredSessionPreset": "20",
      "allowMultipleSessionsPerDay": true
    }
    """
    data = request.get_json() or {}
    profile = save_learning_profile(user_id, data)

    return jsonify({
        "message": "บันทึกเป้าหมายการเรียนสำเร็จ",
        "profile": profile
    }), 200


@app.route("/session/start", methods=["POST"])
@require_user_id
def start_session(user_id):
    """
    เริ่มรอบฝึกแก้จุดอ่อน
    - ถ้าส่ง availableMinutes มา จะใช้เวลานั้นสำหรับ session นี้ โดยรองรับ 20/30/40/60+
    - ถ้าไม่ส่ง จะใช้ preferredSessionMinutes / เวลาที่เหลือจาก dailyTargetMinutes
    - ผู้ใช้เริ่มได้หลาย session ต่อวัน ไม่ถูกบังคับให้ทำแค่วันละครั้ง
    """
    data = request.get_json() or {}

    session_id = data.get("sessionId")
    recent_question_ids = data.get("recentQuestionIds", [])
    allowed_chapters = data.get("allowedChapters")
    available_minutes = data.get("availableMinutes")
    mode = data.get("mode", "weakness_repair")

    session_plan = create_session_plan(
        user_id=user_id,
        session_id=session_id,
        mode=mode,
        available_minutes=available_minutes,
        allowed_chapters=allowed_chapters
    )

    first_question_id = select_first_question_for_session_plan(
        user_id=user_id,
        session_plan=session_plan,
        recent_question_ids=recent_question_ids
    )

    if not first_question_id:
        return jsonify({
            "message": "ไม่พบโจทย์แรกที่เหมาะสม",
            "sessionPlan": session_plan
        }), 404

    question = get_question_by_id(first_question_id)

    session_plan["recentQuestionIds"] = recent_question_ids

    prepare_queue_background(
        user_id=user_id,
        session_id=session_plan["sessionId"],
        question_id=first_question_id,
        recent_question_ids=recent_question_ids,
        session_plan=session_plan
    )

    return jsonify({
        "message": "เริ่ม session สำเร็จ",
        "sessionTimeOptions": get_session_time_options(),
        "sessionId": session_plan["sessionId"],
        "sessionPlan": session_plan,
        "question": hide_answer(question)
    }), 200


@app.route("/session/end", methods=["POST"])
@require_user_id
def finish_session(user_id):
    data = request.get_json() or {}
    session_id = data.get("sessionId")
    actual_minutes = data.get("actualMinutes")
    completed_question_count = data.get("completedQuestionCount")

    if not session_id:
        return jsonify({"message": "กรุณาส่ง sessionId"}), 400

    session_plan = end_session(
        user_id=user_id,
        session_id=session_id,
        actual_minutes=actual_minutes,
        completed_question_count=completed_question_count
    )

    if session_plan is None:
        return jsonify({"message": "ไม่พบ session หรือ session ไม่ใช่ของผู้ใช้นี้"}), 404

    return jsonify({
        "message": "จบ session สำเร็จ",
        "sessionPlan": session_plan
    }), 200


@app.route("/question/start", methods=["POST"])
@require_user_id
def start_question(user_id):
    """
    ใช้กรณีต้องการเริ่มจาก questionId ที่ระบุเอง เช่น ทดสอบ manual
    ระบบจะเตรียม queue A/B/C/D ระหว่างผู้ใช้ทำโจทย์
    """
    data = request.get_json() or {}

    session_id = data.get("sessionId")
    question_id = data.get("questionId")
    recent_question_ids = data.get("recentQuestionIds", [])

    if not session_id or not question_id:
        return jsonify({"message": "ข้อมูลไม่ครบ"}), 400

    question = get_question_by_id(question_id)

    if question is None:
        return jsonify({"message": "ไม่พบโจทย์"}), 404

    session_plan = get_session_plan(session_id)

    prepare_queue_background(
        user_id=user_id,
        session_id=session_id,
        question_id=question_id,
        recent_question_ids=recent_question_ids,
        session_plan=session_plan
    )

    return jsonify({
        "message": "โหลดโจทย์สำเร็จ",
        "sessionPlan": session_plan,
        "question": hide_answer(question)
    }), 200


@app.route("/answer", methods=["POST"])
@require_user_id
def submit_answer(user_id):
    data = request.get_json() or {}

    session_id = data.get("sessionId")
    current_question_id = data.get("questionId")
    selected_choice_id = data.get("selectedChoiceId")
    time_spent_sec = data.get("timeSpentSec", 0)
    recent_question_ids = data.get("recentQuestionIds", [])
    continue_after_planned = bool(data.get("continueAfterPlanned", False))

    if not session_id or not current_question_id or not selected_choice_id:
        return jsonify({"message": "ข้อมูลไม่ครบ"}), 400

    # ตรวจว่า session เป็นของผู้ใช้คนนี้จริงก่อนทำอย่างอื่น
    existing_plan = get_session_plan(session_id)
    if existing_plan and existing_plan.get("userId") != user_id:
        return jsonify({"message": "session นี้ไม่ใช่ของผู้ใช้นี้"}), 403

    question = get_question_by_id(current_question_id)

    if question is None:
        return jsonify({"message": "ไม่พบโจทย์"}), 404

    choice = get_choice(question, selected_choice_id)

    if choice is None:
        return jsonify({"message": "ไม่พบตัวเลือก"}), 404

    is_correct = bool(choice.get("isCorrect"))
    mistake_id = choice.get("mistakeId")
    mistake = get_mistake_by_id(mistake_id)

    attempts = load_json("attempts.json", [])

    attempt = {
        "attemptId": f"att-{uuid.uuid4().hex[:12]}",
        "userId": user_id,
        "sessionId": session_id,
        "questionId": current_question_id,
        "selectedChoiceId": selected_choice_id,
        "isCorrect": is_correct,
        "mistakeId": mistake_id,
        "timeSpentSec": time_spent_sec,
        "answeredAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    }

    attempts.append(attempt)
    save_json("attempts.json", attempts)

    # update mastery หลาย concept ตาม primaryConcept / requiredConcepts / mistake root causes
    all_mastery = load_json("user_mastery.json", {})

    if user_id not in all_mastery:
        all_mastery[user_id] = {}

    user_mastery = all_mastery[user_id]

    mastery_result = update_user_mastery_for_attempt(
        user_mastery=user_mastery,
        question=question,
        choice=choice,
        mistake=mistake,
        time_spent_sec=time_spent_sec
    )

    save_json("user_mastery.json", all_mastery)

    # update session plan ว่าข้อนี้นับเข้า target concept ไหน และครบจำนวนข้อของ session หรือยัง
    session_plan = update_session_progress(session_id, question)
    session_completed = is_session_completed(session_plan) and not continue_after_planned

    branch = None
    branch_recomputed = False
    next_question = None

    if not session_completed:
        # ใช้ queue ที่เตรียมไว้ก่อน แต่ถ้า mastery เปลี่ยนเยอะ ให้ recompute branch ที่ผู้ใช้เลือกจริง
        branch = get_prepared_next_question(
            session_id=session_id,
            current_question_id=current_question_id,
            selected_choice_id=selected_choice_id
        )

        should_recompute = mastery_result["maxAbsDelta"] >= RECOMPUTE_BRANCH_THRESHOLD

        if branch is None or should_recompute:
            branch = recompute_branch_for_choice(
                user_id=user_id,
                session_id=session_id,
                current_question_id=current_question_id,
                selected_choice_id=selected_choice_id,
                recent_question_ids=recent_question_ids,
                session_plan=session_plan
            )
            branch_recomputed = True

        if branch is None or branch.get("nextQuestionId") is None:
            # fallback สุดท้าย: สร้าง queue ใหม่ทั้งก้อน แล้วหยิบ branch ที่ตรง choice
            queue = prepare_recommendation_queue(
                user_id=user_id,
                session_id=session_id,
                current_question_id=current_question_id,
                recent_question_ids=recent_question_ids,
                session_plan=session_plan
            )

            branch = None
            if queue:
                for b in queue.get("branches", []):
                    if b.get("choiceId") == selected_choice_id:
                        branch = b
                        break

        if branch and branch.get("nextQuestionId"):
            next_question = get_question_by_id(branch["nextQuestionId"])

        # เตรียม queue ของ nextQuestion ต่อทันที เพื่อให้ข้อถัดไปลื่นเหมือนเดิม
        if next_question is not None:
            next_recent_question_ids = recent_question_ids + [current_question_id]

            prepare_queue_background(
                user_id=user_id,
                session_id=session_id,
                question_id=next_question["questionId"],
                recent_question_ids=next_recent_question_ids,
                session_plan=session_plan
            )

    return jsonify({
        "message": "ตรวจคำตอบสำเร็จ",
        "attempt": attempt,
        "isCorrect": is_correct,
        "mistakeId": mistake_id,
        "feedback": mistake.get("feedback") if mistake else None,
        "masteryUpdate": mastery_result,
        "sessionPlan": session_plan,
        "sessionCompleted": session_completed,
        "nextDecision": branch,
        "branchRecomputed": branch_recomputed,
        "nextQuestion": hide_answer(next_question)
    }), 200


if __name__ == "__main__":
    init_db()
    app.run(debug=True)

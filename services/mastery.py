import math


def clamp(value, min_value=0.05, max_value=0.98):
    return max(min_value, min(max_value, value))


def update_mastery(
    mastery_old,
    difficulty,
    is_correct,
    time_spent_sec,
    estimated_time_sec,
    choice_count=4,
    concept_weight=1.0,
    k=5,
    learning_rate=0.10
):
    """
    Logistic/Elo-style mastery update สำหรับ prototype adaptive learning

    สิ่งที่เพิ่มจากสูตรเดิม:
    - ตอบเร็วเกินไปไม่บวกแรง เพราะอาจเดา
    - ข้อปรนัยมี guess penalty เวลาตอบถูก
    - concept_weight ใช้กระจายผลไปหลาย concept ตาม mistake/root cause
    """
    expected_correct = 1 / (1 + math.exp(-k * (mastery_old - difficulty)))

    if is_correct:
        delta = learning_rate * (1 - expected_correct)
    else:
        delta = -learning_rate * expected_correct

    if estimated_time_sec <= 0:
        time_ratio = 1.0
    else:
        time_ratio = time_spent_sec / estimated_time_sec

    # ตอบเร็วมากอาจเป็นการเดา โดยเฉพาะถ้าตอบถูกเร็วผิดปกติ
    if time_ratio < 0.2:
        confidence_multiplier = 0.60 if is_correct else 1.10
    elif time_ratio < 0.5:
        confidence_multiplier = 1.05 if is_correct else 1.00
    elif time_ratio > 1.5:
        confidence_multiplier = 0.70 if is_correct else 0.85
    else:
        confidence_multiplier = 1.00

    # Multiple-choice guess penalty: ถ้าตอบถูกในข้อ 4 ตัวเลือก โอกาสเดามี 25%
    # จึงลดแรงบวกลงเล็กน้อย แต่ไม่ลงโทษถ้าตอบผิด
    if is_correct and choice_count > 1:
        guess_probability = 1 / choice_count
        guess_multiplier = 1 - (0.50 * guess_probability)
    else:
        guess_probability = 0
        guess_multiplier = 1.00

    weighted_delta = (
        delta
        * confidence_multiplier
        * guess_multiplier
        * concept_weight
    )

    mastery_new = clamp(mastery_old + weighted_delta)

    return {
        "masteryOld": mastery_old,
        "difficulty": difficulty,
        "expectedCorrect": expected_correct,
        "baseDelta": delta,
        "timeRatio": time_ratio,
        "confidenceMultiplier": confidence_multiplier,
        "guessProbability": guess_probability,
        "guessMultiplier": guess_multiplier,
        "conceptWeight": concept_weight,
        "finalDelta": weighted_delta,
        "masteryNew": mastery_new
    }


def _add_weight(targets, concept_id, weight):
    if not concept_id:
        return
    targets[concept_id] = max(targets.get(concept_id, 0), weight)


def get_target_concept_weights(question, choice, mistake=None):
    """
    ตอบถูก: เพิ่ม primaryConcept เต็ม และ requiredConcepts เบา ๆ
    ตอบผิด: ลด concept ที่วินิจฉัยจาก mistake และ possibleRootCauses ตาม weight
    """
    targets = {}

    if choice.get("isCorrect"):
        _add_weight(targets, question.get("primaryConcept"), 1.00)
        for concept_id in question.get("requiredConcepts", []):
            if concept_id != question.get("primaryConcept"):
                _add_weight(targets, concept_id, 0.35)
        return targets

    if mistake:
        _add_weight(targets, mistake.get("directDiagnosisConcept"), 1.00)
        for root in mistake.get("possibleRootCauses", []):
            _add_weight(targets, root.get("conceptId"), float(root.get("weight", 0.50)))

        # primaryConcept ยังได้รับผลเล็กน้อย เพราะโจทย์หลักผิด แต่ไม่หนักเท่า diagnosis concept
        _add_weight(targets, question.get("primaryConcept"), 0.35)
        return targets

    _add_weight(targets, question.get("primaryConcept"), 1.00)
    return targets


def update_user_mastery_for_attempt(
    user_mastery,
    question,
    choice,
    mistake=None,
    time_spent_sec=0
):
    choice_count = len(question.get("choices", [])) or 1
    is_correct = bool(choice.get("isCorrect"))
    target_weights = get_target_concept_weights(question, choice, mistake)

    updates = []
    max_abs_delta = 0

    for concept_id, concept_weight in target_weights.items():
        mastery_old = user_mastery.get(concept_id, 0.50)

        result = update_mastery(
            mastery_old=mastery_old,
            difficulty=question.get("difficulty", 0.50),
            is_correct=is_correct,
            time_spent_sec=time_spent_sec,
            estimated_time_sec=question.get("estimatedTimeSec", 60),
            choice_count=choice_count,
            concept_weight=concept_weight
        )

        user_mastery[concept_id] = result["masteryNew"]
        max_abs_delta = max(max_abs_delta, abs(result["finalDelta"]))

        updates.append({
            "concept": concept_id,
            **result
        })

    return {
        "updates": updates,
        "maxAbsDelta": max_abs_delta
    }


# ============================================================
# Overall mastery — ใช้สำหรับตัดสินใจ promotion (A3 + B2)
# A3: เฉลี่ยเฉพาะ concept ที่ผู้ใช้เคยตอบแล้ว (ไม่รวม default 0.5 ของ concept ที่ยังไม่แตะ)
# B2: concept พื้นฐาน (layer <= 1) ถ่วงน้ำหนักมากกว่า (1.5 vs 1.0)
# ============================================================

def calculate_overall_mastery(user_mastery):
    """
    user_mastery: dict {concept_id: mastery_value} ของผู้ใช้คนเดียว
                  (เฉพาะ concept ที่มี key = concept ที่เคยตอบแล้ว เพราะระบบ
                   เขียนค่าเข้า user_mastery.json เฉพาะตอนมี attempt จริง)

    คืน dict:
      overallMastery: float | None  (None ถ้ายังไม่เคยตอบอะไรเลย)
      attemptedConceptCount: int
    """
    from services.concept_meta import get_concept_weight

    if not user_mastery:
        return {"overallMastery": None, "attemptedConceptCount": 0}

    weighted_sum = 0.0
    weight_total = 0.0
    for concept_id, mastery_value in user_mastery.items():
        w = get_concept_weight(concept_id)
        weighted_sum += mastery_value * w
        weight_total += w

    if weight_total == 0:
        return {"overallMastery": None, "attemptedConceptCount": 0}

    overall = weighted_sum / weight_total
    return {
        "overallMastery": round(overall, 4),
        "attemptedConceptCount": len(user_mastery)
    }

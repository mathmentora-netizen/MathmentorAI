"""
ตารางเทียบ concept -> layer + chapter

layer มาจากการคำนวณ topological ของ knowledge graph (28 prerequisite edges)
ตอนสร้าง knowledge graph — layer 0 = พื้นฐานสุด (ไม่มี prerequisite),
layer สูง = ต้องพึ่ง concept อื่นก่อน

ระบบไม่ traverse กราฟ prerequisite แบบ live จึงเก็บแค่ "ผลลัพธ์" (layer number)
มาใช้ ไม่ต้องแบก edge ทั้ง 28 เส้นมาเป็น data structure ในระบบจริง

ใช้ที่ไหน:
- mastery.calculate_overall_mastery() -> foundational weighting (layer <= 1 ถ่วง 1.5)
"""

CONCEPT_META = {
    "algebra.simplify": {"layer": 0, "chapter": "algebra"},
    "algebra.exponent": {"layer": 1, "chapter": "algebra"},
    "algebra.radical": {"layer": 2, "chapter": "algebra"},
    "algebra.factor": {"layer": 1, "chapter": "algebra"},
    "algebra.fraction": {"layer": 2, "chapter": "algebra"},
    "algebra.linear_equation": {"layer": 1, "chapter": "algebra"},
    "algebra.quadratic_equation": {"layer": 2, "chapter": "algebra"},
    "algebra.system_of_equations": {"layer": 2, "chapter": "algebra"},
    "algebra.linear_inequality": {"layer": 2, "chapter": "algebra"},
    "algebra.quadratic_inequality": {"layer": 3, "chapter": "algebra"},
    "algebra.absolute_value": {"layer": 2, "chapter": "algebra"},
    "function.relation": {"layer": 1, "chapter": "function"},
    "function.evaluation": {"layer": 2, "chapter": "function"},
    "function.domain_range": {"layer": 3, "chapter": "function"},
    "function.graph": {"layer": 3, "chapter": "function"},
    "function.linear": {"layer": 4, "chapter": "function"},
    "function.quadratic": {"layer": 4, "chapter": "function"},
    "function.absolute_value": {"layer": 4, "chapter": "function"},
    "function.composition": {"layer": 3, "chapter": "function"},
    "function.inverse": {"layer": 4, "chapter": "function"},
    "function.piecewise": {"layer": 4, "chapter": "function"},
}

# concept ที่ layer <= FOUNDATIONAL_LAYER_MAX ถือเป็นพื้นฐาน ถ่วงน้ำหนักมากกว่า
FOUNDATIONAL_LAYER_MAX = 1
FOUNDATIONAL_WEIGHT = 1.5
NORMAL_WEIGHT = 1.0


def get_concept_layer(concept_id):
    meta = CONCEPT_META.get(concept_id)
    return meta["layer"] if meta else None


def get_concept_weight(concept_id):
    """คืนน้ำหนักสำหรับใช้ใน weighted average ของ overallMastery"""
    layer = get_concept_layer(concept_id)
    if layer is None:
        return NORMAL_WEIGHT
    return FOUNDATIONAL_WEIGHT if layer <= FOUNDATIONAL_LAYER_MAX else NORMAL_WEIGHT


def all_concept_ids():
    return list(CONCEPT_META.keys())

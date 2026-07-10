# CHANGELOG: Remove hint system from mastery formula

ปรับตามผลวิเคราะห์ SteelMan / Pre-Mortem / Red Team / SWOT: เอาระบบ hint
(hintUsedCount + hintMultiplier) ออกจากทั้ง backend เพราะไม่มีฟีเจอร์ hint
จริงในระบบ และ `hintMultiplier` เป็นค่าคงที่ตั้งเองล้วน ๆ (0.50, 0.15) ที่ไม่
ถูกรวมอยู่ในส่วน "ที่มาของสูตร" ของเอกสารโครงการอยู่แล้ว — การเอาออกทำให้ทุก
multiplier ที่เหลือใน mastery formula มีที่มาที่อธิบายได้ครบ (Elo/IRT,
heuristic ที่ถูกระบุไว้ตรง ๆ, หรือ design decision ที่มีเหตุผลรองรับ)

> พบเพิ่มระหว่างตรวจ: `data/questions.json` มี field `hints` (ข้อความ hint
> ระดับ 1/2 จริง ๆ) อยู่ใน 4 ข้อ ซึ่งไม่มี endpoint ใดอ่านหรือใช้งานเลย
> แต่ `hide_answer()` ใน `app.py` ใช้วิธี blacklist (copy ทั้งก้อนแล้วเอา
> เฉพาะ choices ออกมา sanitize) จึงปล่อย field `hints` นี้หลุดไปให้ frontend
> เห็นตรง ๆ ทุกครั้งที่เรียก `/session/start`, `/question/start`, หรือ
> `nextQuestion` ใน `/answer` — แก้ไปด้วยทั้งสองจุด

## เปลี่ยนแปลงหลัก

- `services/mastery.py`
  - ลบพารามิเตอร์ `hint_used_count` จาก `update_mastery()` และ
    `update_user_mastery_for_attempt()`
  - ลบการคำนวณ `hint_multiplier` และเอาออกจาก `weighted_delta`
  - ลบ key `"hintMultiplier"` จาก return dict
- `app.py`
  - `/answer` ไม่อ่าน `hintUsedCount` จาก request body แล้ว
  - ไม่บันทึก `hintUsedCount` ลง `attempts.json` อีกต่อไป
  - ไม่ส่ง `hint_used_count` เข้า `update_user_mastery_for_attempt()`
  - `hide_answer()` เพิ่ม `safe_question.pop("hints", None)` ป้องกันไม่ให้
    field `hints` หลุดไปกับ response ของโจทย์ (defense-in-depth เผื่อมีคน
    เพิ่ม field นี้กลับมาใน data ในอนาคตโดยไม่ตั้งใจ)
- `data/questions.json`
  - ลบ field `hints` ออกจากทั้ง 4 ข้อที่มี (เนื้อหา hint จริงที่ไม่มี
    endpoint ใดใช้งาน)

## ผลกระทบต่อ field เดิม

- `attempts.json` ที่มีอยู่เป็น `[]` (ยังไม่มี attempt จริง) จึงไม่ต้อง
  migrate ข้อมูลเก่า
- ถ้า frontend เดิมยังส่ง `hintUsedCount` มาใน body ของ `/answer` ระบบจะไม่
  error เพราะ Flask ไม่ validate field ที่ไม่ได้ใช้ — backend จะเฉย ๆ
  กับ field นี้โดยอัตโนมัติ (ไม่ต้องแก้ frontend พร้อมกัน)
- ถ้า frontend เคยอ่าน `question.hints` จาก response มาแสดงผล ต้องปรับ UI
  ฝั่ง frontend ให้ไม่พึ่ง field นี้แล้ว (เพราะ backend จะไม่ส่งมาอีก)

## สูตร mastery ใหม่ (หลังเอา hint ออก)

```python
weighted_delta = (
    delta
    * confidence_multiplier
    * guess_multiplier
    * concept_weight
)
```

ลดจาก 5 ตัวคูณ (delta, confidence, hint, guess, concept_weight) เหลือ 4 ตัว


# MathMentor AI — เวอร์ชันครบทุกหน้าตามหัวข้อ 14 (fullstack v2)

Flask backend + หน้าเว็บครบทุกหน้าที่ระบุในหัวข้อ 14 และ 16 ของเอกสารโครงการ
รันได้จริงในเครื่องเดียว ไม่ต้องตั้ง frontend server แยก

## วิธีรัน

```bash
pip install -r requirements.txt
python app.py
```

เปิดเบราว์เซอร์ไปที่ `http://127.0.0.1:5000/`

## หน้าเว็บทั้งหมด (9 หน้า)

| Path | หน้า | สอดคล้องกับ |
|---|---|---|
| `/` | เข้าสู่ระบบ / สมัครสมาชิก | หัวข้อ 14 |
| `/placement` | เช็กพื้นฐาน 15 ข้อ | หัวข้อ 14 |
| `/dashboard` | ศูนย์กลาง — สถิติ + เมนู + mastery + attempts | หัวข้อ 14 |
| `/review` | สรุปอ่านทบทวน 21 concept | หัวข้อ 14 |
| `/past-exams` | ข้อสอบย้อนหลัง + รายละเอียด | หัวข้อ 14 |
| `/weakness` | โหมดแก้จุดอ่อน | หัวข้อ 14 |
| `/practice` | ฝึกโจทย์แบบ adaptive | หัวข้อ 12, 13 |
| `/analytics` | วิเคราะห์รายสัปดาห์/เดือน/ปี | หัวข้อ 14 |
| `/todo` | To-do list (auto + user) | หัวข้อ 14, 16 |

## API endpoints

Auth: POST /register, POST /login
Session: POST /session/start, POST /answer, POST /session/end, GET /profile/session-time-options
Dashboard: GET /api/dashboard
Analytics: GET /api/analytics?granularity=week|month|year
History: GET /api/history/sessions, GET /api/history/session/<id>
Content: GET /api/content/chapters, GET /api/content/concept/<id>
Todo: GET/POST /api/todo, POST /api/todo/<id>/toggle, DELETE /api/todo/<id>

## ทดสอบแล้ว

ผ่าน headless Chromium จริง (Playwright) จำลอง register -> placement 15 ข้อ ->
dashboard -> review -> past-exams -> weakness -> practice -> analytics
(สลับ week/month/year) -> todo (เพิ่มรายการ) — 0 JS error, ทุก endpoint 200/201

## Disclaimer

- เนื้อหาสรุปใน services/content.py ยังไม่ได้ตรวจกับหลักสูตร สสวท. โดยตรง
  (เป็น disclaimer เดียวกับหัวข้อ 27 ของรายงาน)
- Analytics/dashboard จะดูเบาบางเพราะข้อมูลของผู้ใช้ใหม่ยังน้อย
- คลังโจทย์ปัจจุบันมีแค่ 4 ข้อ placement จะเลือกเท่าที่มี ไม่บังคับครบ 15

---

## อัปเดต: ระบบเลื่อนกลุ่มเป้าหมาย (Promotion) + overallMastery

เพิ่ม backend logic สำหรับจัดกลุ่มผู้ใช้ 40/60/80 และแก้ปัญหาความขัดแย้ง
"เก่งเกินเป้าหมาย" (เช่น เป้า NETSAT แต่เก่งพอจะไป A-Level)

### ไฟล์ที่เพิ่ม/แก้
- `services/concept_meta.py` (ใหม่) — ตาราง 21 concept -> layer + chapter (ดึง layer จาก knowledge graph)
- `services/mastery.py` — เพิ่ม `calculate_overall_mastery()` (A3: เฉลี่ยเฉพาะ concept ที่แตะแล้ว, B2: foundational layer<=1 ถ่วง 1.5)
- `services/session_planner.py` — เพิ่ม coverage (แบบที่ 2: อิงโจทย์ published จริง), promotion logic, cooldown, question-count

### แนวคิดหลัก
- แยก `overallMastery` (ระบบคำนวณ ไม่มีเพดาน) ออกจาก `targetScore` (ผู้ใช้เลือก 40/60/80)
- promotion เกิดเมื่อ overallMastery >= เกณฑ์ (40->60 ที่ 0.5, 60->80 ที่ 0.7) AND coverage >= 0.7
- ถ้า nextGroup ยังอยู่ในเป้าหมายสอบ -> auto-promote เงียบ ๆ
- ถ้า nextGroup เกินเพดาน (เช่น NETSAT ceiling=60, จะไป 80) -> ถามผู้ใช้ก่อน (ไม่ auto)
- ปฏิเสธแล้วติด cooldown 14 วัน + เปิด speedMode (ฝึกความไวแทนเพิ่มความยาก)

### coverage แบบที่ 2
ตัวส่วน = concept ที่มีโจทย์ status=published + difficultyBucket ตรงกับกลุ่ม
ตัวส่วนโตเองเมื่อคลังโจทย์โต ไม่ต้องแก้โค้ด

### จำนวนข้อต่อ session (ทางเลือก B: ค่าคงที่ตามกลุ่ม)
AVG_TIME_PER_QUESTION_SEC = {40: 120, 60: 240, 80: 300}
questionCount = floor(minutes * 60 / avg)

### Endpoint ใหม่
- `GET /api/promotion/status` — เช็คสถานะ + auto-promote ให้ถ้าอยู่ในเป้า
- `POST /api/promotion/respond` {accept, newTargetExam?} — ตอบรับ/ปฏิเสธเมื่อระบบถาม
- `GET /api/promotion/coverage` — ดู coverage ปัจจุบัน

### ทดสอบ
8 unit tests (coverage, promotion ทุก path, cooldown, question-count) + live HTTP
test ทั้ง ask_user / decline / auto_promote — ผ่านหมด รวมถึงเคสหลัก
"NETSAT เก่งเกิน 60 -> ต้องถามก่อน"

### ยังไม่ทำ (รอบถัดไป)
- Popup UI ในหน้า dashboard (รอบนี้ทำแค่ backend ตามที่ตกลง)

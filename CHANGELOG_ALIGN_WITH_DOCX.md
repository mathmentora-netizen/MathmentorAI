# CHANGELOG: Align code กับเอกสารโครงการ (docx)

หลังเทียบโค้ดกับภาคผนวกในเอกสารโครงการทั้งฉบับ พบจุดที่ codebase ไม่ตรงกับ
คำอธิบาย 5 จุด — เลือกแก้ "โค้ดให้ตรงกับ docx" ทั้งหมด (ไม่แก้ตัวเอกสาร)

## 1. `targetScore` ไม่ถูกอ่านตอน register

docx บอกว่า `/register` อ่าน `targetScore` ด้วย แต่โค้ดเดิมอ่านแค่
username/password/gmail/gradeLevel/targetExam/studyTime — `targetScore`
ตั้งได้แค่ทีหลังผ่าน `/profile/learning-goal`

**แก้:** `login/registor.py`
- อ่าน `targetScore = data.get("targetScore")` (เป็น optional ไม่บังคับ
  กรอก ไม่กระทบ validation เดิม)
- ส่งต่อเข้า `save_learning_profile(...)` เป็น `"targetScore": targetScore`
  ทำให้ตั้งแต่ register เสร็จ `learningProfile.goal.targetScore` มีค่าทันที
  ถ้า frontend ส่งมา

## 2. ชื่อไฟล์ฐานข้อมูลไม่ตรง docx

docx อธิบายไฟล์ `database.py` ที่ root แต่ของจริงคือ `login/DatabaseLogin.py`

**แก้:** ย้าย `login/DatabaseLogin.py` → `database.py` (root) แล้วแก้ import
ในไฟล์ที่ใช้ทั้งหมด:
- `app.py`: `from login.DatabaseLogin import init_db` → `from database import init_db`
- `login/login.py`: `from login.DatabaseLogin import get_db_connection` → `from database import get_db_connection`
- `login/registor.py`: เช่นเดียวกัน

## 3. ชื่อฟังก์ชัน `normalize_minutes`

docx เรียกฟังก์ชันนี้ว่า `normalize_minutes(...)` แต่โค้ดเดิมชื่อ
`normalize_session_minutes(...)`

**แก้:** rename เป็น `normalize_minutes` ใน `services/session_planner.py`
และที่เรียกใช้ใน `login/registor.py` (รวม import statement)

## 4. ชื่อฟังก์ชัน `update_session_progress`

docx เรียกฟังก์ชันนี้ว่า `update_session_progress(...)` แต่โค้ดเดิมชื่อ
`update_session_plan_after_answer(...)`

**แก้:** rename เป็น `update_session_progress` ใน
`services/session_planner.py` และที่เรียกใช้/import ใน `app.py`

## 5. Rolling window ไม่ตรงตัวเลขที่อ้างถึง

docx ระบุไว้ในส่วน "ที่มาของสูตร" ว่ามี "Rolling window (เฉลี่ย 5 attempt)
— มาจาก Moving Average" แต่โค้ดเดิมของ `get_recent_wrong_rate()` ใช้
`limit=30` ไม่ใช่ 5 และไม่มี comment อธิบายว่าเป็น moving average

**แก้:** `services/session_planner.py`
- เปลี่ยน default `limit=30` → `limit=5`
- เพิ่ม docstring อธิบายชัดว่าเป็น rolling window / moving average แบบง่าย
  ของ attempt ล่าสุด 5 ครั้งต่อ concept ตามที่ระบุใน docx

ผลที่ตามมา: `recent_wrong_rate` ที่ป้อนเข้า `calculate_priority()` จะ
sensitive ต่อ attempt ล่าสุดมากขึ้น (volatile ขึ้น) เพราะใช้ค่าเฉลี่ยจาก
แค่ 5 ครั้งล่าสุดแทน 30 ครั้ง — เป็น trade-off ที่ตรงกับเจตนาของ "rolling
window" ตามเอกสาร (ตอบสนองเร็วกว่า) แต่ผันผวนกว่าเดิม

## ทดสอบ

รัน end-to-end ผ่าน Flask test client: `/register` (พร้อม targetScore) →
`/session/start` → `/answer` ผ่านทั้งหมด, `learningProfile.goal.targetScore`
เก็บค่าได้ถูกต้อง, ไม่มี field `hints`/`hintUsedCount` หลุดออกมา, import
จาก `database.py` ใหม่ทำงานได้ปกติ

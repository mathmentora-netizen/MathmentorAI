# Session Planner Update

เพิ่มระบบวางแผน session ตามเป้าหมายและเวลาที่ผู้ใช้มี โดยยังคงใช้ recommender เดิมเป็นตัวเลือกโจทย์รายข้อ

## เพิ่มไฟล์

- `services/session_planner.py`
  - สร้าง learning profile เริ่มต้น
  - บันทึกเป้าหมายการเรียนของผู้ใช้
  - คำนวณเวลาที่แนะนำต่อ session
  - แปลงเวลาที่ผู้ใช้มีเป็นจำนวนข้อ
  - สร้าง session plan จาก mastery + recent wrong rate + focus chapters
  - อัปเดต session plan หลังผู้ใช้ตอบแต่ละข้อ
  - จบ session และบันทึกเวลาที่ใช้จริง

- `data/user_learning_profile.json`
  - เก็บเป้าหมายผู้ใช้ เช่น targetExam, targetScore
  - เก็บเวลาที่ใช้แก้จุดอ่อน เช่น dailyTargetMinutes, preferredSessionMinutes

- `data/study_sessions.json`
  - เก็บประวัติ session แต่ละรอบ
  - รองรับหลาย session ต่อวัน

- `data/session_plans.json`
  - เก็บแผนของแต่ละ session ว่าควรทำกี่ข้อและเน้น concept ไหน

## ปรับไฟล์เดิม

- `app.py`
  - เพิ่ม `GET /profile/learning-goal`
  - เพิ่ม `POST /profile/learning-goal`
  - ปรับ `POST /session/start` ให้สร้าง session plan จากเป้าหมายและเวลาที่มี
  - เพิ่ม `POST /session/end`
  - ปรับ `POST /answer` ให้อัปเดต session plan และหยุดส่งข้อถัดไปเมื่อครบจำนวนข้อที่วางไว้
  - เพิ่ม `continueAfterPlanned` ใน `/answer` ถ้าต้องการให้ทำต่อแม้ครบ plannedQuestionCount แล้ว

- `services/recommender.py`
  - เพิ่มการรับ `session_plan`
  - เพิ่ม bonus ให้โจทย์ที่ตรงกับ concept ใน session plan
  - เพิ่ม `select_first_question_for_session_plan()`
  - recommendation queue จะเก็บ snapshot ของ session plan ด้วย

## Flow ใหม่

1. Login/Register เพื่อรับ token
2. ตั้งเป้าหมายด้วย `POST /profile/learning-goal`
3. เริ่ม session ด้วย `POST /session/start`
4. ส่งคำตอบด้วย `POST /answer`
5. ถ้า `sessionCompleted = true` ให้ frontend ชวนผู้ใช้เริ่ม session ใหม่ได้
6. จบ session ด้วย `POST /session/end`

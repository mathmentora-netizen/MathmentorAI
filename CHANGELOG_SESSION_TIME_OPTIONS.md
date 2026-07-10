# Session Time Options Update

เพิ่มตัวเลือกเวลาสำหรับ session แก้จุดอ่อนให้ผู้ใช้เลือกได้เป็น preset:

- 20 นาที
- 30 นาที
- 40 นาที
- 60+ นาที

## ไฟล์ที่แก้

- `services/session_planner.py`
  - เพิ่ม `SESSION_TIME_OPTIONS`
  - เพิ่ม `normalize_session_minutes()` เพื่อแปลงค่า `20`, `30`, `40`, `60+` ให้เป็นนาทีจริง
  - เพิ่ม `preferredSessionPreset`
  - ปรับ `estimate_question_count()` ให้รองรับ session 60+ นาที และเพิ่มเพดานจำนวนข้อเป็น 40 ข้อต่อ session

- `app.py`
  - เพิ่ม endpoint `GET /profile/session-time-options`
  - ปรับตัวอย่าง `/profile/learning-goal` ให้ใช้ `preferredSessionMinutes: 20`
  - ให้ `/session/start` ส่ง `sessionTimeOptions` กลับไปด้วย

## วิธีส่งค่าจาก frontend

ตั้งค่า profile:

```json
{
  "targetExam": "A-Level",
  "targetScore": 70,
  "dailyTargetMinutes": 30,
  "preferredSessionMinutes": 20,
  "allowMultipleSessionsPerDay": true
}
```

เริ่ม session 40 นาที:

```json
{
  "mode": "weakness_repair",
  "availableMinutes": 40
}
```

เริ่ม session แบบ 60+:

```json
{
  "mode": "weakness_repair",
  "availableMinutes": "60+"
}
```

ถ้าต้องการมากกว่า 60 นาที ให้ส่งตัวเลขจริง เช่น:

```json
{
  "mode": "weakness_repair",
  "availableMinutes": 90
}
```

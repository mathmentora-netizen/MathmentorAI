# CHANGELOG_REGISTER_STUDY_TIME

## เปลี่ยนแปลงหลัก

- ปรับ `POST /register` ให้รับเวลาแก้จุดอ่อนตั้งแต่ตอนสมัครสมาชิก
- ไม่ต้องเรียก `POST /profile/learning-goal` หลังสมัครเพื่อบันทึกเวลาอีกครั้ง ยกเว้นต้องการแก้ไขภายหลัง
- เมื่อสมัครสำเร็จ ระบบจะสร้าง `learningProfile` ใน `data/user_learning_profile.json` อัตโนมัติ
- `POST /session/start` จะใช้เวลาจาก profile ที่สร้างตอน register เป็นค่าเริ่มต้น ถ้าไม่ได้ส่ง `availableMinutes` มา

## Field เวลาที่ register รองรับ

ส่งอย่างใดอย่างหนึ่งต่อไปนี้ได้:

```json
{
  "studyTimeMinutes": 20
}
```

```json
{
  "studyTimePreset": "60+"
}
```

```json
{
  "dailyTargetMinutes": 30
}
```

```json
{
  "preferredSessionMinutes": 40
}
```

ค่าที่รองรับหลัก:

- `20`
- `30`
- `40`
- `"60+"`
- ตัวเลขมากกว่า 60 เช่น `75`, `90`

## ตัวอย่าง register ใหม่

```json
{
  "username": "napat",
  "password": "123456",
  "gmail": "napat@example.com",
  "gradeLevel": "M5",
  "targetExam": "A-Level",
  "studyTimeMinutes": 30
}
```

## Response ใหม่

`POST /register` จะส่ง `learningProfile` กลับมาด้วย:

```json
{
  "message": "User registered successfully",
  "token": "...",
  "tokenType": "Bearer",
  "user": { "...": "..." },
  "learningProfile": {
    "goal": {
      "targetExam": "A-Level"
    },
    "weaknessStudy": {
      "dailyTargetMinutes": 30,
      "dailyTargetPreset": "30",
      "preferredSessionMinutes": 30,
      "preferredSessionPreset": "30",
      "allowMultipleSessionsPerDay": true
    }
  }
}
```

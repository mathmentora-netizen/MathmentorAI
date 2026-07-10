# CHANGELOG: Remove focusChapters from user registration

ปรับตาม request ล่าสุด: ไม่ให้ผู้ใช้ต้องกรอก `focusChapters` ตอนสมัครสมาชิก

## เปลี่ยนแปลงหลัก

- `/register` ไม่รับและไม่บันทึก `focusChapters` แล้ว
- `user_learning_profile.json` จะเก็บเฉพาะเป้าหมายหลัก เช่น `targetExam`, `targetScore` และเวลาเรียน
- ขอบเขตเนื้อหาที่ใช้ตอนนี้ถูกกำหนดภายในระบบเป็น `algebra` และ `function` ผ่าน `DEFAULT_SCOPE_CHAPTERS`
- `/session/start` ไม่ต้องส่ง `allowedChapters` หรือ `focusChapters`
- `/profile/learning-goal` ยังใช้แก้เวลา/เป้าหมายได้ แต่ไม่จำเป็นต้องส่ง `focusChapters`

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

หรือถ้าเลือก 60+ นาที:

```json
{
  "username": "napat",
  "password": "123456",
  "gmail": "napat@example.com",
  "gradeLevel": "M5",
  "targetExam": "A-Level",
  "studyTimePreset": "60+"
}
```

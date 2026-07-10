# สิ่งที่แก้ในเวอร์ชันนี้

1. Update mastery หลาย concept ตาม `primaryConcept`, `requiredConcepts`, `mistake.directDiagnosisConcept`, และ `possibleRootCauses` ไม่ใช่แค่ `primaryConcept` อย่างเดียว
2. เพิ่มการ recompute branch เฉพาะตัวเลือกที่ผู้ใช้ตอบจริง ถ้า mastery เปลี่ยนเกิน threshold หลังตอบ
3. เพิ่ม endpoint `/session/start` เพื่อเลือกข้อแรกอัตโนมัติ
4. Login/Register ส่ง `token` กลับมา และ endpoint โจทย์อ่าน `userId` จาก `Authorization: Bearer <token>`
5. ปรับสูตร mastery:
   - ตอบเร็วเกินไปไม่บวกแรง เพราะอาจเดา
   - `hintUsedCount` ลด confidence
   - multiple choice มี guess penalty เมื่อตอบถูก
6. reset `recommendation_queue.json` เป็น `{}` เพื่อให้ระบบสร้าง queue ระหว่าง session จริง

## Flow แนะนำ

1. `POST /register` หรือ `POST /login` เพื่อรับ token
2. `POST /session/start` พร้อม header `Authorization: Bearer <token>` เพื่อเริ่มข้อแรก
3. `POST /answer` พร้อม header token เพื่อส่งคำตอบและรับข้อถัดไป

ช่วง prototype ยัง fallback รับ `userId` ใน body ได้ เพื่อทดสอบผ่าน Postman ง่ายขึ้น

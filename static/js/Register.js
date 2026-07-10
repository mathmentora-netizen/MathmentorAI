/* หน้า Register — เชื่อมกับ POST /register */

var startPlacement = null;

document.querySelectorAll('#placementToggle label').forEach(function (label) {
  label.addEventListener('click', function () {
    var group = label.closest('.toggle-row');
    group.querySelectorAll('.toggle-btn').forEach(function (b) { b.classList.remove('active'); });
    var btn = label.querySelector('.toggle-btn');
    btn.classList.add('active');
    startPlacement = btn.dataset.value === 'yes';
  });
});

document.getElementById('registerForm').addEventListener('submit', async function (e) {
  e.preventDefault();

  var err = document.getElementById('regError');
  var btn = document.getElementById('regBtn');
  err.style.display = 'none';

  var firstName = document.getElementById('regFirstName').value.trim();
  var lastName = document.getElementById('regLastName').value.trim();
  var gmail = document.getElementById('regGmail').value.trim();
  var password = document.getElementById('regPassword').value;
  var password2 = document.getElementById('regPassword2').value;
  var targetExam = document.getElementById('regTargetExam').value;
  var gradeLevel = document.getElementById('regGradeLevel').value;
  var studyTime = document.getElementById('regStudyTime').value;

  function fail(msg) {
    err.textContent = msg;
    err.style.display = 'block';
    btn.disabled = false;
    btn.textContent = 'สมัครสมาชิก';
  }

  if (password !== password2) return fail('รหัสผ่านทั้งสองช่องไม่ตรงกัน');
  if (password.length < 6) return fail('รหัสผ่านต้องยาวอย่างน้อย 6 ตัวอักษร');

  btn.disabled = true;
  btn.textContent = 'กำลังสมัคร...';

  var r = await MM.api('/register', {
    method: 'POST',
    body: {
      username: (firstName + ' ' + lastName).trim(),
      password: password,
      gmail: gmail,
      gradeLevel: gradeLevel,
      targetExam: targetExam,
      studyTimeMinutes: parseInt(studyTime, 10)
    }
  });

  if (r.ok && r.data && r.data.token) {
    MM.saveAuth(r.data.token, r.data.user);
    location.href = startPlacement ? '/practice' : '/dashboard';
  } else {
    fail((r.data && r.data.message) || 'สมัครไม่สำเร็จ กรุณาลองใหม่');
  }
});

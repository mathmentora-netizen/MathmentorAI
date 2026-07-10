/* หน้าฝึกทำโจทย์ — เชื่อมกับ /session/start และ /answer (adaptive: ระบบเลือกข้อถัดไปให้)
   หมายเหตุ: ระบบเป็นแบบ adaptive จึงย้อนกลับไปแก้ข้อเก่าไม่ได้ */

if (!MM.requireLogin()) throw new Error('not logged in');

var sessionId = null;
var sessionPlan = null;
var currentQuestion = null;
var recentQuestionIds = [];
var answeredCount = 0;
var correctCount = 0;
var plannedTotal = 0;
var selectedChoiceId = null;
var questionStartAt = Date.now();
var sessionStartAt = Date.now();
var finished = false;

var navStrip = document.getElementById('navStrip');
var questionText = document.getElementById('questionText');
var choicesWrap = document.getElementById('choicesWrap');
var qCurrent = document.getElementById('qCurrent');
var qTotal = document.getElementById('qTotal');
var progressFill = document.getElementById('progressFill');
var progressPct = document.getElementById('progressPct');
var backBtn = document.getElementById('backBtn');
var skipBtn = document.getElementById('skipBtn');
var clock = document.getElementById('clock');
var chapterName = document.getElementById('chapterName');
var levelName = document.getElementById('levelName');

// adaptive: ไม่มีย้อนกลับ — ใช้ปุ่มซ้ายเป็นปุ่มจบ session แทน
backBtn.textContent = 'จบ session';
skipBtn.textContent = 'ส่งคำตอบ';

function buildNavStrip() {
  navStrip.innerHTML = '';
  var total = Math.max(plannedTotal, answeredCount + 1);
  for (var i = 0; i < total; i++) {
    var el = document.createElement('div');
    el.className = 'qnum' + (i === answeredCount && !finished ? ' current' : '') + (i < answeredCount ? ' answered' : '');
    el.textContent = i + 1;
    navStrip.appendChild(el);
  }
}

function renderQuestion() {
  if (!currentQuestion) return;
  selectedChoiceId = null;
  questionStartAt = Date.now();

  qCurrent.textContent = answeredCount + 1;
  qTotal.textContent = plannedTotal || '?';
  questionText.textContent = currentQuestion.stem || '(ไม่มีโจทย์)';
  chapterName.textContent = currentQuestion.chapter || '-';
  levelName.textContent = currentQuestion.difficultyBucket || currentQuestion.difficulty || '-';

  choicesWrap.innerHTML = '';
  var labels = ['A', 'B', 'C', 'D', 'E'];
  (currentQuestion.choices || []).forEach(function (c, i) {
    var el = document.createElement('div');
    el.className = 'choice';
    el.dataset.choiceId = c.choiceId;
    el.innerHTML = '<span class="tag">' + (labels[i] || i + 1) + ')</span><span>' + c.text + '</span>';
    el.addEventListener('click', function () {
      if (finished) return;
      selectedChoiceId = c.choiceId;
      choicesWrap.querySelectorAll('.choice').forEach(function (x) { x.classList.remove('selected'); });
      el.classList.add('selected');
    });
    choicesWrap.appendChild(el);
  });

  var pct = plannedTotal ? Math.round((answeredCount / plannedTotal) * 100) : 0;
  progressFill.style.width = pct + '%';
  progressPct.textContent = pct + '%';
  buildNavStrip();
}

function showFeedback(isCorrect, feedback) {
  var box = document.createElement('div');
  box.style.cssText = 'margin-top:14px; padding:13px 16px; border-radius:12px; font-size:14px; line-height:1.6;' +
    (isCorrect
      ? 'background:#E7F3EE; color:#2F8F72; border:1px solid #bfe3d4;'
      : 'background:#F8E7E2; color:#C1543F; border:1px solid #f0c9bf;');
  box.textContent = (isCorrect ? '✔ ถูกต้อง!' : '✘ ยังไม่ถูก') + (feedback ? ' — ' + feedback : '');
  choicesWrap.appendChild(box);
}

async function startSession() {
  questionText.textContent = 'กำลังเตรียมโจทย์...';
  var r = await MM.api('/session/start', { method: 'POST', body: { recentQuestionIds: [] } });

  if (!r.ok || !r.data || !r.data.question) {
    questionText.textContent = (r.data && r.data.message) || 'เริ่ม session ไม่สำเร็จ';
    skipBtn.disabled = true;
    return;
  }

  sessionId = r.data.sessionId;
  sessionPlan = r.data.sessionPlan || {};
  plannedTotal = sessionPlan.plannedQuestionCount || 0;
  currentQuestion = r.data.question;
  renderQuestion();
}

async function submitAnswer() {
  if (finished) return;
  if (!selectedChoiceId) { alert('กรุณาเลือกคำตอบก่อน'); return; }

  skipBtn.disabled = true;
  var timeSpentSec = Math.max(1, Math.round((Date.now() - questionStartAt) / 1000));

  var r = await MM.api('/answer', {
    method: 'POST',
    body: {
      sessionId: sessionId,
      questionId: currentQuestion.questionId,
      selectedChoiceId: selectedChoiceId,
      timeSpentSec: timeSpentSec,
      recentQuestionIds: recentQuestionIds
    }
  });

  if (!r.ok || !r.data) {
    alert((r.data && r.data.message) || 'ส่งคำตอบไม่สำเร็จ');
    skipBtn.disabled = false;
    return;
  }

  var d = r.data;
  recentQuestionIds.push(currentQuestion.questionId);
  answeredCount++;
  if (d.isCorrect) correctCount++;

  // แสดงผลลัพธ์ของข้อนี้ก่อน แล้วค่อยไปข้อถัดไป
  choicesWrap.querySelectorAll('.choice').forEach(function (x) {
    x.style.pointerEvents = 'none';
    if (x.dataset.choiceId === selectedChoiceId) {
      x.style.borderColor = d.isCorrect ? '#2F8F72' : '#C1543F';
    }
  });
  showFeedback(d.isCorrect, d.feedback);

  if (d.sessionCompleted || !d.nextQuestion) {
    finished = true;
    skipBtn.textContent = 'ดูสรุปผล';
    skipBtn.disabled = false;
    skipBtn.onclick = endSessionAndSummarize;
    return;
  }

  var next = d.nextQuestion;
  skipBtn.textContent = 'ข้อถัดไป →';
  skipBtn.disabled = false;
  skipBtn.onclick = function () {
    currentQuestion = next;
    skipBtn.textContent = 'ส่งคำตอบ';
    skipBtn.onclick = submitAnswer;
    renderQuestion();
  };
}

async function endSessionAndSummarize() {
  var actualMinutes = Math.max(1, Math.round((Date.now() - sessionStartAt) / 60000));
  await MM.api('/session/end', {
    method: 'POST',
    body: { sessionId: sessionId, actualMinutes: actualMinutes, completedQuestionCount: answeredCount }
  });
  alert('จบ session แล้ว!\nทำไป ' + answeredCount + ' ข้อ ตอบถูก ' + correctCount + ' ข้อ ใช้เวลา ' + actualMinutes + ' นาที');
  location.href = '/dashboard';
}

skipBtn.onclick = submitAnswer;
backBtn.onclick = function () {
  if (answeredCount === 0 && !confirm('ยังไม่ได้ตอบสักข้อ ต้องการออกเลยหรือไม่?')) return;
  endSessionAndSummarize();
};

var seconds = 0;
setInterval(function () {
  seconds++;
  var m = String(Math.floor(seconds / 60)).padStart(2, '0');
  var s = String(seconds % 60).padStart(2, '0');
  clock.textContent = m + ':' + s;
}, 1000);

startSession();

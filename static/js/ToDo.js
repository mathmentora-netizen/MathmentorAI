/* หน้า To Do List — เชื่อมกับ /api/todo (GET/POST/toggle/DELETE) */

if (!MM.requireLogin()) throw new Error('not logged in');

// ---------- Date helpers ----------
var THAI_MONTHS = ["มกราคม","กุมภาพันธ์","มีนาคม","เมษายน","พฤษภาคม","มิถุนายน","กรกฎาคม","สิงหาคม","กันยายน","ตุลาคม","พฤศจิกายน","ธันวาคม"];
var THAI_WEEKDAYS_FULL = ["อาทิตย์","จันทร์","อังคาร","พุธ","พฤหัสบดี","ศุกร์","เสาร์"];

function pad(n){ return n<10 ? "0"+n : ""+n; }
function keyOf(y,m,d){ return y+"-"+pad(m+1)+"-"+pad(d); }

var today = new Date();
var todayKey = keyOf(today.getFullYear(), today.getMonth(), today.getDate());

var viewYear = today.getFullYear();
var viewMonth = today.getMonth();
var selectedKey = todayKey;

// ---------- Data: โหลดจาก API จริง จัดกลุ่มตามวันที่สร้าง ----------
var tasksByDate = {};

async function loadTasks(){
  var r = await MM.api('/api/todo');
  tasksByDate = {};
  if (r.ok && r.data && r.data.items) {
    r.data.items.forEach(function(it){
      var k = it.createdAt || todayKey;
      if (!tasksByDate[k]) tasksByDate[k] = [];
      tasksByDate[k].push(it);
    });
  }
  renderCalendar();
  renderTaskPanel();
}

// ---------- User box ----------
(function(){
  var u = MM.user() || {};
  var name = u.username || 'ผู้ใช้';
  document.getElementById('userName').textContent = name;
  document.getElementById('userAvatar').textContent = name.charAt(0).toUpperCase();
  var bits = [];
  if (u.gradeLevel) bits.push(u.gradeLevel);
  if (u.targetExam) bits.push('เป้าหมาย ' + u.targetExam);
  document.getElementById('userGoal').textContent = bits.join(' · ') || '-';
})();

// ---------- AI insight (จาก /api/dashboard) ----------
async function loadInsight(){
  var r = await MM.api('/api/dashboard');
  var grid = document.getElementById('insightGrid');
  if (!r.ok || !r.data) { grid.innerHTML = '<div class="insight-row">โหลดข้อมูลไม่สำเร็จ</div>'; return; }

  var d = r.data, s = d.stats || {};
  var rows = [];

  if (s.totalAttempts) {
    var acc = Math.round((s.accuracyRate || 0) * 100);
    rows.push('<div class="insight-row"><b>' + acc + '%</b> ความแม่นยำจากโจทย์ ' + s.totalAttempts + ' ข้อที่เคยทำ</div>');
  } else {
    rows.push('<div class="insight-row"><b>ยังไม่มีข้อมูล</b> เริ่มทำโจทย์เพื่อให้ระบบวิเคราะห์</div>');
  }

  rows.push('<div class="insight-row"><b>' + (s.studyMinutesToday || 0) + ' นาที</b> เวลาเรียนที่ทำไปแล้ววันนี้</div>');

  var mastery = d.mastery || {};
  var entries = Object.keys(mastery).map(function(c){ return {cid:c, val:mastery[c]}; }).sort(function(a,b){ return a.val-b.val; });
  if (entries.length) {
    rows.push('<div class="insight-row"><b>จุดอ่อน</b> ' + MM.conceptName(entries[0].cid) + ' (mastery ' + Math.round(entries[0].val*100) + '%)</div>');
    rows.push('<div class="insight-row"><b>คำแนะนำ</b> ควรฝึก ' + MM.conceptName(entries[0].cid) + ' เพิ่มในโหมดแก้จุดอ่อน</div>');
  }
  grid.innerHTML = rows.join('');
}

// ---------- Calendar ----------
function renderCalendar(){
  document.getElementById('calTitle').textContent = THAI_MONTHS[viewMonth] + " " + viewYear;
  var grid = document.getElementById('calGrid');
  grid.innerHTML = "";

  var firstDow = new Date(viewYear, viewMonth, 1).getDay();
  var daysInMonth = new Date(viewYear, viewMonth+1, 0).getDate();

  for(var i=0; i<firstDow; i++){
    var blank = document.createElement('div');
    blank.className = "cal-cell empty";
    grid.appendChild(blank);
  }

  for(var d=1; d<=daysInMonth; d++){
    var k = keyOf(viewYear, viewMonth, d);
    var cell = document.createElement('div');
    cell.className = "cal-cell";
    if(k === todayKey) cell.className += " today";
    if(k === selectedKey) cell.className += " selected";

    var btn = document.createElement('button');
    btn.type = "button";
    btn.onclick = (function(key){ return function(){ selectDate(key); }; })(k);

    var num = document.createElement('span');
    num.textContent = d;
    btn.appendChild(num);

    var tasks = tasksByDate[k];
    if(tasks && tasks.length){
      var doneCount = tasks.filter(function(t){ return t.done; }).length;
      var allDone = doneCount === tasks.length;
      cell.className += allDone ? " done" : " partial";

      var indicator = document.createElement('span');
      if(allDone){
        indicator.className = "cal-check";
        indicator.textContent = "✓";
      } else {
        indicator.className = "cal-dot";
        indicator.style.background = "var(--review)";
      }
      btn.appendChild(indicator);
    }

    cell.appendChild(btn);
    grid.appendChild(cell);
  }
}

function changeMonth(delta){
  viewMonth += delta;
  if(viewMonth < 0){ viewMonth = 11; viewYear--; }
  if(viewMonth > 11){ viewMonth = 0; viewYear++; }
  renderCalendar();
}

function selectDate(k){
  selectedKey = k;
  renderCalendar();
  renderTaskPanel();
}

function labelForKey(k){
  var parts = k.split("-");
  var y = parseInt(parts[0],10), m = parseInt(parts[1],10)-1, d = parseInt(parts[2],10);
  var dow = new Date(y,m,d).getDay();
  return THAI_WEEKDAYS_FULL[dow] + "ที่ " + d + " " + THAI_MONTHS[m] + " " + y;
}

// ---------- Task panel ----------
function renderTaskPanel(){
  var isToday = selectedKey === todayKey;
  document.getElementById('taskDayTitle').textContent = isToday ? "งานของวันนี้" : "งานของวันที่เลือก";
  document.getElementById('taskDateLabel').textContent = labelForKey(selectedKey);

  var tasks = tasksByDate[selectedKey] || [];
  var list = document.getElementById('taskList');
  list.innerHTML = "";

  if(tasks.length === 0){
    var empty = document.createElement('div');
    empty.className = "task-empty";
    empty.textContent = isToday ? "ยังไม่มีงานสำหรับวันนี้ — เพิ่มงานแรกของคุณด้านล่าง" : "ไม่มีงานในวันนี้";
    list.appendChild(empty);
  } else {
    tasks.forEach(function(task){
      var row = document.createElement('div');
      row.className = "task-row";

      var cb = document.createElement('input');
      cb.type = "checkbox";
      cb.checked = !!task.done;
      if (task.todoType === 'auto') cb.disabled = true; // สรุปอัตโนมัติ แก้ไม่ได้
      cb.onchange = function(){ toggleTask(task); };

      var span = document.createElement('span');
      span.textContent = (task.todoType === 'auto' ? '🤖 ' : '') + task.text;

      row.appendChild(cb);
      row.appendChild(span);

      if (task.todoType !== 'auto') {
        var del = document.createElement('button');
        del.className = "task-del";
        del.setAttribute('aria-label','ลบงาน');
        del.textContent = "✕";
        del.onclick = function(){ deleteTask(task); };
        row.appendChild(del);
      }
      list.appendChild(row);
    });
  }

  var doneCount = tasks.filter(function(t){ return t.done; }).length;
  document.getElementById('taskCountPill').textContent = doneCount + "/" + tasks.length;

  updateProgressToday();
}

async function toggleTask(task){
  await MM.api('/api/todo/' + encodeURIComponent(task.id) + '/toggle', { method: 'POST' });
  loadTasks();
}

async function deleteTask(task){
  await MM.api('/api/todo/' + encodeURIComponent(task.id), { method: 'DELETE' });
  loadTasks();
}

async function addTask(){
  var input = document.getElementById('taskInput');
  var val = input.value.trim();
  if(!val) return;
  if(selectedKey !== todayKey){
    alert('เพิ่มงานได้เฉพาะวันนี้ (ระบบบันทึกตามวันที่สร้าง)');
    return;
  }
  await MM.api('/api/todo', { method: 'POST', body: { text: val } });
  input.value = "";
  loadTasks();
}

function updateProgressToday(){
  var tasks = tasksByDate[todayKey] || [];
  var doneCount = tasks.filter(function(t){ return t.done; }).length;
  var pct = tasks.length ? Math.round((doneCount/tasks.length)*100) : 0;
  document.getElementById('progressPct').textContent = pct;
  document.getElementById('progressBar').style.width = pct + "%";
  document.getElementById('progressLabel').textContent = doneCount + "/" + tasks.length + " งานของวันนี้เสร็จแล้ว";
}

loadTasks();
loadInsight();

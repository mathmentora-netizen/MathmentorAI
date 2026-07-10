/* MathMentor AI — shared API helpers (token + fetch wrapper) */
window.MM = {
  token: function () { return localStorage.getItem('mm_token'); },

  user: function () {
    try { return JSON.parse(localStorage.getItem('mm_user') || 'null'); }
    catch (e) { return null; }
  },

  saveAuth: function (token, user) {
    localStorage.setItem('mm_token', token);
    localStorage.setItem('mm_user', JSON.stringify(user || null));
  },

  logout: function () {
    localStorage.removeItem('mm_token');
    localStorage.removeItem('mm_user');
    location.href = '/';
  },

  /* เรียกก่อนโหลดหน้า ที่ต้อง login: ถ้าไม่มี token จะเด้งกลับหน้า login */
  requireLogin: function () {
    if (!MM.token()) { location.href = '/'; return false; }
    return true;
  },

  /* fetch wrapper: แนบ Bearer token อัตโนมัติ, แปลง JSON ให้ */
  api: async function (path, opts) {
    opts = opts || {};
    var headers = Object.assign({ 'Content-Type': 'application/json' }, opts.headers || {});
    var t = MM.token();
    if (t) headers['Authorization'] = 'Bearer ' + t;

    var res = await fetch(path, {
      method: opts.method || 'GET',
      headers: headers,
      body: opts.body ? JSON.stringify(opts.body) : undefined
    });

    var data = null;
    try { data = await res.json(); } catch (e) { /* no body */ }

    if (res.status === 401 && location.pathname !== '/' && location.pathname !== '/register') {
      MM.logout();
      return { ok: false, status: 401, data: data };
    }
    return { ok: res.ok, status: res.status, data: data };
  },

  /* ชื่อ concept แบบอ่านง่าย */
  conceptName: function (cid) {
    if (!cid) return '-';
    var last = cid.split('.').pop() || cid;
    return last.replace(/_/g, ' ');
  }
};

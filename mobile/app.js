/* SmartShuffle – ứng dụng chấm bài trên điện thoại.
 * Dữ liệu lưu trên máy: bài thi + đáp án, kết quả (localStorage), ảnh bài đã chấm (IndexedDB).
 * Chấm hoàn toàn offline; chỉ cần mạng khi tải bộ đề từ web / gửi kết quả về tài khoản. */
(function () {
  "use strict";
  const APP_VERSION = "1.3.0";
  const $ = s => document.querySelector(s);
  const $$ = s => Array.from(document.querySelectorAll(s));
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = x => (x ?? 0).toLocaleString("vi-VN", { maximumFractionDigits: 2 });
  const IC = (n, s) => SSIcons.icon(n, s);
  const store = {
    get: (k, d) => { try { return JSON.parse(localStorage.getItem("ss_" + k)) ?? d; } catch { return d; } },
    set: (k, v) => localStorage.setItem("ss_" + k, JSON.stringify(v)),
  };
  let exams = store.get("exams", {});       // id -> bài thi {id,title,subject,versions[{code,key}],local?,form?}
  let results = store.get("results", {});   // id -> [kết quả]
  let conn = store.get("conn", { server: "", pin: "" });
  let prefs = Object.assign({ autoSend: true, keepImg: true }, store.get("prefs", {}));
  let curId = store.get("lastExam", "");
  const isNative = !!window.Capacitor;
  const servedByWeb = !isNative && /^https?:$/.test(location.protocol) && location.pathname.startsWith("/m");
  const TF_DEFAULT = [0.1, 0.25, 0.5, 1];

  // Cấu trúc đề tốt nghiệp THPT từ 2025 (GDPT 2018) – giống smartshuffle/subjects.py
  const SUBJ = [
    ["toan", "Toán", 12, 4, 6, 0.25, 0.5], ["vatli", "Vật lí", 18, 4, 6, 0.25, 0.25], ["hoahoc", "Hóa học", 18, 4, 6, 0.25, 0.25],
    ["sinhhoc", "Sinh học", 18, 4, 6, 0.25, 0.25], ["lichsu", "Lịch sử", 24, 4, 0, 0.25, 0], ["diali", "Địa lí", 24, 4, 0, 0.25, 0],
    ["gdktpl", "Giáo dục kinh tế và pháp luật", 24, 4, 0, 0.25, 0], ["tinhoc", "Tin học", 24, 4, 0, 0.25, 0],
    ["congnghe_cn", "Công nghệ (Công nghiệp)", 24, 4, 0, 0.25, 0], ["congnghe_nn", "Công nghệ (Nông nghiệp)", 24, 4, 0, 0.25, 0],
    ["tienganh", "Tiếng Anh", 40, 0, 0, 0.25, 0], ["custom", "Khác", 20, 4, 4, 0.25, 0.5],
  ].map(([code, name, n_mcq, n_tf, n_short, mcq_point, short_point]) => ({ code, name, n_mcq, n_tf, n_short, mcq_point, short_point }));
  const SHORT = { gdktpl: "KT & PL", congnghe_cn: "CN công nghiệp", congnghe_nn: "CN nông nghiệp", tienganh: "Tiếng Anh" };
  const FORMS = { tx: "Thường xuyên", gk: "Giữa kì", ck: "Cuối kì", tn: "Tốt nghiệp" };
  const style = code => SSIcons.SUBJECT_STYLE[code] || ["#475569", "•"];
  const badge = e => { const [c, l] = style(e && e.subject.code); return `<div class="badge" style="--c:${c}">${l}</div>`; };
  const sameCode = (a, b) => a === b || (/^\d+$/.test(a) && /^\d+$/.test(b) && +a === +b);
  const tfPoints = s => (Array.isArray(s.tf_points) && s.tf_points.length === 4 ? s.tf_points : TF_DEFAULT);
  const maxScore = s => s.n_mcq * s.mcq_point + s.n_tf * tfPoints(s)[3] + s.n_short * s.short_point;
  const structTxt = s => [s.n_mcq && `I·${s.n_mcq}`, s.n_tf && `II·${s.n_tf}`, s.n_short && `III·${s.n_short}`].filter(Boolean).join("  ");
  const saveExams = () => store.set("exams", exams);
  const saveResults = () => store.set("results", results);
  const cur = () => exams[curId];

  // ---------------------------------------------------------------- ảnh bài đã chấm (IndexedDB)
  const idb = (() => {
    let p = null;
    const open = () => p || (p = new Promise((res, rej) => {
      const r = indexedDB.open("ss-img", 1);
      r.onupgradeneeded = () => r.result.createObjectStore("img");
      r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error);
    }));
    const tx = (mode, fn) => open().then(db => new Promise((res, rej) => {
      const t = db.transaction("img", mode), st = t.objectStore("img"), r = fn(st);
      t.oncomplete = () => res(r && r.result); t.onerror = () => rej(t.error);
    })).catch(() => null);
    return { put: (k, v) => tx("readwrite", s => s.put(v, k)), get: k => tx("readonly", s => s.get(k)),
             del: k => tx("readwrite", s => s.delete(k)), clear: () => tx("readwrite", s => s.clear()) };
  })();

  // ---------------------------------------------------------------- điều hướng
  const TITLES = { home: "", cfg: "Cấu hình bài thi", edit: "Bài thi", key: "Nhập đáp án", grade: "Chấm bài",
                   graded: "Bài đã chấm", detail: "Chi tiết bài làm", kq: "Kết quả", set: "Cài đặt" };
  let view = "home";
  function go(v, push = true) {
    if (push && v !== view) history.pushState({ v }, "");
    view = v;
    $$(".toast").forEach(t => t.remove());
    $$("main > section").forEach(s => s.classList.toggle("hidden", s.id !== "v-" + v));
    $("#bar").classList.toggle("hidden", v === "home");
    $("#barTitle").textContent = TITLES[v];
    ({ home: renderHome, cfg: renderExamList, key: renderKey, grade: renderPick, graded: renderGraded, kq: renderStats, set: renderSettings })[v]?.();
    window.scrollTo(0, 0);
  }
  history.replaceState({ v: "home" }, "");
  window.addEventListener("popstate", e => go((e.state && e.state.v) || "home", false));
  $("#back").onclick = () => history.back();
  $$("[data-go]").forEach(b => (b.onclick = () => go(b.dataset.go)));

  function toast(text, kind) {
    $$(".toast").forEach(t => t.remove());
    const d = document.createElement("div"); d.className = "msg toast " + (kind || "info");
    d.style.cssText = "position:fixed;left:12px;right:12px;bottom:calc(16px + env(safe-area-inset-bottom));z-index:9;box-shadow:0 6px 20px rgba(0,0,0,.18);max-width:616px;margin:0 auto";
    d.textContent = text; document.body.appendChild(d); setTimeout(() => d.remove(), 3500);
  }

  // ---------------------------------------------------------------- trang chính & ô chọn bài thi
  function renderHome() {
    const e = cur();
    $("#curCard").innerHTML = e
      ? `${badge(e)}<div class="t"><b>${esc(e.title)}</b><small>${esc(e.subject.name)} · ${structTxt(e.subject)} · ${e.versions.length} mã đề</small></div><button data-go="cfg">Đổi</button>`
      : `<div class="t"><b>Chưa có bài thi</b><small>Tạo bài thi hoặc tải bộ đề từ web</small></div><button data-go="cfg">Bắt đầu</button>`;
    $("#curCard button").onclick = () => go("cfg");
    const n = e ? (results[e.id] || []).length : 0;
    $("#tGraded").textContent = n ? `${n} bài` : "Xem lại từng phiếu";
  }
  function renderPick() {
    const e = cur();
    for (const id of ["#keyExam", "#gradeExam", "#gradedExam", "#kqExam"]) {
      $(id).innerHTML = e ? `${badge(e)}<div class="t"><b>${esc(e.title)}</b><small>${esc(e.subject.name)} · ${e.versions.map(v => esc(v.code)).join(", ")}</small></div><button class="btn ghost sm">Đổi</button>`
        : `<div class="t"><b>Chưa chọn bài thi</b><small>Chạm để chọn hoặc tạo bài thi</small></div><button class="btn sm">Chọn</button>`;
      $(id).onclick = () => go("cfg");
    }
  }
  function setCur(id) { curId = id; store.set("lastExam", id); }

  // ---------------------------------------------------------------- bài thi: chuẩn hoá & kiểm tra
  function blankKey(s) { return { mcq: Array(s.n_mcq).fill(""), tf: Array(s.n_tf).fill("----"), short: Array(s.n_short).fill("") }; }
  function fitKey(k, s) {
    const fit = (a, n, f) => { a = (a || []).slice(0, n); while (a.length < n) a.push(f); return a; };
    return { mcq: fit(k.mcq, s.n_mcq, ""), tf: fit(k.tf, s.n_tf, "----"), short: fit(k.short, s.n_short, "") };
  }
  const keyFull = k => k.mcq.every(x => /^[ABCD]$/.test(x)) && k.tf.every(x => /^[ĐS]{4}$/.test(x)) && k.short.every(x => String(x).trim());
  function validExam(e) { return e && e.id && e.subject && Array.isArray(e.versions) && e.versions.every(v => v.code && v.key); }
  function mergeExams(list) {
    let n = 0;
    for (const e of list) if (validExam(e)) { exams[e.id] = e; n++; }
    saveExams();
    if (!cur() && list.length) setCur(list[0].id);
    return n;
  }

  // ---------------------------------------------------------------- 1. CẤU HÌNH BÀI THI
  function renderExamList() {
    const list = Object.values(exams).sort((a, b) => (b.created || "").localeCompare(a.created || ""));
    $("#syncExams").disabled = !(conn.server && conn.pin);
    $("#examList").innerHTML = list.length ? list.map(e => `<div class="card exam ${e.id === curId ? "on" : ""}" data-id="${esc(e.id)}"><div class="item" style="padding:0">
        ${badge(e)}<div class="t"><b>${esc(e.title)}</b><small>${esc(e.subject.name)} · ${structTxt(e.subject)} · ${e.versions.length} mã đề · ${(results[e.id] || []).length} bài</small>
        <div style="margin-top:4px">${e.local ? `<span class="tag">${FORMS[e.form] || "Trên máy"}</span>` : `<span class="tag blue">Từ web</span>`}
        ${e.versions.every(v => keyFull(v.key)) ? "" : `<span class="tag warn">Thiếu đáp án</span>`} ${e.id === curId ? `<span class="tag ok">Đang dùng</span>` : ""}</div></div>
        ${IC("edit", 20)}</div></div>`).join("")
      : `<div class="card empty">${IC("sliders", 40)}<div>Chưa có bài thi.<br>Tạo mới hoặc tải bộ đề đã xáo từ web.</div></div>`;
    $$("#examList .exam").forEach(c => (c.onclick = () => { setCur(c.dataset.id); openEdit(c.dataset.id); }));
  }
  $("#newExam").onclick = () => {
    const s = SUBJ[0];
    const subject = { code: s.code, name: s.name, n_mcq: s.n_mcq, n_tf: s.n_tf, n_short: s.n_short, mcq_point: s.mcq_point, short_point: s.short_point, tf_points: TF_DEFAULT.slice() };
    openEdit(null, { id: "L" + Date.now().toString(36), local: true, form: "gk", title: "", created: new Date().toISOString().slice(0, 19).replace("T", " "),
                     subject, versions: ["101", "102", "103", "104"].map(code => ({ code, key: blankKey(subject) })) });
  };
  $("#syncExams").onclick = async () => {
    const b = $("#syncExams"); b.disabled = true;
    try { const n = mergeExams(await call("/api/m/exams")); toast(`Đã tải ${n} bộ đề từ web.`, "ok"); } catch (e) { toast(e.message, "err"); }
    b.disabled = false; renderExamList();
  };
  $("#importKey").onchange = async ev => {
    const f = ev.target.files[0]; if (!f) return;
    try {
      // Tệp Excel tải từ web; tệp .json của bản cũ vẫn nạp được
      const xlsx = /\.xlsx$/i.test(f.name) || /spreadsheetml/.test(f.type);
      const d = xlsx ? examFromSheets(await readXlsx(await f.arrayBuffer(), true)) : JSON.parse(await f.text());
      const n = mergeExams(Array.isArray(d) ? d : [d]);
      toast(n ? `Đã nhập ${n} bộ đề.` : "Tệp không đúng định dạng đáp án SmartShuffle.", n ? "ok" : "err");
    } catch (e) { toast(e instanceof SyntaxError ? "Không đọc được tệp đáp án." : e.message || "Không đọc được tệp đáp án.", "err"); }
    ev.target.value = ""; renderExamList();
  };

  let ed = null;   // bản nháp đang sửa
  function openEdit(id, draft) {
    ed = draft || JSON.parse(JSON.stringify(exams[id]));
    if (!ed.subject.tf_points) ed.subject.tf_points = TF_DEFAULT.slice();
    const ro = !ed.local;
    $("#webNote").classList.toggle("hidden", !ro);
    $("#e_title").value = ed.title;
    $("#e_subj").innerHTML = SUBJ.map(s => { const [c, l] = style(s.code); return `<button data-c="${s.code}" style="--c:${c}"><div class="badge">${l}</div>${esc(SHORT[s.code] || s.name)}</button>`; }).join("");
    $$("#e_subj button").forEach(b => (b.onclick = () => { if (!ro) { ed.subject.code = b.dataset.c; applyPreset(); } }));
    $$("#e_form button").forEach(b => (b.onclick = () => { if (!ro) { ed.form = b.dataset.f; applyPreset(); } }));
    $("#e_codes").value = ed.versions.map(v => v.code).join(", ");
    $$("#v-edit input").forEach(i => (i.disabled = ro));
    $("#e_save").innerHTML = ro ? `${IC("key")}Xem đáp án` : `${IC("check")}Lưu và nhập đáp án`;
    $("#e_fit").classList.toggle("hidden", ro);
    $("#e_del").disabled = false;
    $("#e_del").classList.toggle("hidden", !exams[ed.id]);
    $("#e_use").classList.toggle("hidden", !exams[ed.id]);
    TITLES.edit = exams[ed.id] ? "Bài thi" : "Bài thi mới";
    fillEdit(); go("edit");
  }
  function fillEdit() {
    const s = ed.subject, tp = tfPoints(s);
    $$("#e_form button").forEach(b => b.classList.toggle("on", b.dataset.f === ed.form));
    $("#e_form").classList.toggle("hidden", !ed.local);
    $$("#e_subj button").forEach(b => b.classList.toggle("on", b.dataset.c === s.code));
    const n = [s.n_mcq, s.n_tf, s.n_short];
    [1, 2, 3].forEach(i => { $("#e_on" + i).checked = n[i - 1] > 0; if (n[i - 1]) setv("#e_n" + i, n[i - 1]); $(`#v-edit .part[data-p="${i}"]`).classList.toggle("off", !n[i - 1]); });
    $("#tfRow").classList.toggle("hidden", !s.n_tf);
    setv("#e_p1", s.mcq_point); setv("#e_p3", s.short_point);
    [1, 2, 3, 4].forEach(i => setv("#e_tf" + i, tp[i - 1]));
    updTotal();
  }
  // không ghi đè ô đang gõ (VD đang gõ "0," của "0,25")
  function setv(id, v) { const el = $(id); if (el !== document.activeElement) el.value = v; }
  function updTotal() {
    const t = maxScore(ed.subject);
    $("#e_total").textContent = fmt(t);
    $("#e_totalTag").innerHTML = Math.abs(t - 10) < 0.01 ? `<span class="tag ok">Thang 10</span>` : `<span class="tag warn">Chưa đủ 10</span>`;
  }
  function readEdit() {
    const s = ed.subject, num = id => Math.max(0, parseFloat(String($(id).value).replace(",", ".")) || 0);
    const cnt = (i, max, def) => ($("#e_on" + i).checked ? Math.max(1, Math.min(max, parseInt($("#e_n" + i).value, 10) || def)) : 0);
    s.n_mcq = cnt(1, 40, 12); s.n_tf = cnt(2, 8, 4); s.n_short = cnt(3, 6, 6);
    if (!s.n_mcq && !s.n_tf && !s.n_short) s.n_mcq = 12;
    s.mcq_point = num("#e_p1"); s.short_point = num("#e_p3");
    s.tf_points = [1, 2, 3, 4].map(i => num("#e_tf" + i));
    ed.title = $("#e_title").value.trim();
  }
  $$("#v-edit input").forEach(i => i.addEventListener("input", () => { if (ed && ed.local && i.id !== "e_codes" && i.id !== "e_title") { readEdit(); fillEdit(); } }));
  function applyPreset() {
    const p = SUBJ.find(x => x.code === ed.subject.code), s = ed.subject;
    let d = [p.n_mcq, p.n_tf, p.n_short];
    if (ed.form === "tx") d = p.code === "custom" ? [10, 0, 0] : d.map(n => Math.ceil(n / 2));
    Object.assign(s, { name: p.name, n_mcq: d[0], n_tf: d[1], n_short: d[2], mcq_point: p.mcq_point, short_point: p.short_point || 0.5, tf_points: TF_DEFAULT.slice() });
    if (ed.form === "tx") fit10(); else fillEdit();
  }
  function fit10() {
    const s = ed.subject, rest = 10 - s.n_tf * tfPoints(s)[3], n = s.n_mcq + s.n_short;
    if (n && rest > 0) s.mcq_point = s.short_point = Math.round(rest / n * 1000) / 1000;
    fillEdit();
  }
  $("#e_fit").onclick = () => { readEdit(); fit10(); };
  $("#e_save").onclick = () => {
    if (!ed.local) { go("key"); return; }
    readEdit();
    const codes = [...new Set($("#e_codes").value.split(/[\s,;]+/).map(x => x.trim()).filter(x => /^\d{1,4}$/.test(x)))];
    if (!codes.length) { toast("Nhập ít nhất một mã đề (chữ số).", "err"); return; }
    const old = Object.fromEntries(ed.versions.map(v => [v.code, v.key]));
    ed.versions = codes.map(code => ({ code, key: fitKey(old[code] || blankKey(ed.subject), ed.subject) }));
    if (!ed.title) ed.title = `${FORMS[ed.form]} – ${ed.subject.name}`;
    exams[ed.id] = ed; saveExams(); setCur(ed.id);
    toast("Đã lưu cấu hình bài thi.", "ok");
    history.replaceState({ v: "key" }, ""); go("key", false);
  };
  $("#e_use").onclick = () => { setCur(ed.id); toast("Đã chọn bài thi.", "ok"); history.go(-2); };
  $("#e_del").onclick = async () => {
    if (!confirm("Xóa bài thi này cùng toàn bộ bài đã chấm trên điện thoại?")) return;
    for (const r of results[ed.id] || []) if (r.rid) await idb.del(r.rid);
    delete exams[ed.id]; delete results[ed.id]; saveExams(); saveResults();
    if (curId === ed.id) setCur(Object.keys(exams)[0] || "");
    history.back();
  };

  // ---------------------------------------------------------------- 2. NHẬP ĐÁP ÁN
  let keyCode = null;
  function renderKey() {
    renderPick();
    const e = cur();
    if (!e) { $("#keyCodes").innerHTML = ""; $("#keyGrid").innerHTML = `<div class="card empty">${IC("key", 40)}<div>Hãy tạo bài thi trước.</div></div>`; $("#keyTools").classList.add("hidden"); return; }
    const ro = !e.local;
    $("#keyRO").classList.toggle("hidden", !ro); $("#keyTools").classList.toggle("hidden", ro); $("#keyHint").classList.toggle("hidden", ro);
    if (!e.versions.some(v => v.code === keyCode)) keyCode = e.versions[0].code;
    $("#keyCodes").innerHTML = e.versions.map(v => `<button data-c="${esc(v.code)}" class="${v.code === keyCode ? "on" : ""}"><i class="${keyFull(v.key) ? "full" : ""}"></i>${esc(v.code)}</button>`).join("");
    $$("#keyCodes button").forEach(b => (b.onclick = () => { keyCode = b.dataset.c; renderKey(); }));
    const k = e.versions.find(v => v.code === keyCode).key;
    let h = "";
    if (k.mcq.length) h += `<div class="card"><h3>Phần I <span class="tag">${k.mcq.filter(Boolean).length}/${k.mcq.length}</span></h3><div class="kp1">` +
      k.mcq.map((a, i) => `<div class="kq1"><span>${i + 1}</span>${"ABCD".split("").map(c => `<button class="o ${a === c ? "on" : ""}" data-q="${i}" data-a="${c}">${c}</button>`).join("")}</div>`).join("") + `</div></div>`;
    if (k.tf.length) h += `<div class="card"><h3>Phần II <span class="hint" style="margin:0;font-weight:400">chạm để đổi Đ / S</span></h3>` +
      k.tf.map((s, i) => `<div class="kq2"><span>${i + 1}</span>${"abcd".split("").map((l, j) => { const c = s[j]; return `<button class="tf ${c === "Đ" ? "d" : c === "S" ? "s" : ""}" data-q="${i}" data-j="${j}">${l})<em>${c === "Đ" || c === "S" ? c : ""}</em></button>`; }).join("")}</div>`).join("") + `</div>`;
    if (k.short.length) h += `<div class="card"><h3>Phần III</h3><div class="kp3">` +
      k.short.map((a, i) => `<div><label>Câu ${i + 1}</label><input data-q="${i}" value="${esc(a)}" maxlength="4" inputmode="decimal" placeholder="VD: -1,5"></div>`).join("") + `</div></div>`;
    $("#keyGrid").innerHTML = h;
    const saved = () => { saveExams(); const full = keyFull(k); const dot = $(`#keyCodes button.on i`); if (dot) dot.className = full ? "full" : ""; };
    $$("#keyGrid .o").forEach(b => (b.onclick = () => {
      if (ro) return; k.mcq[+b.dataset.q] = b.dataset.a;
      b.parentNode.querySelectorAll(".o").forEach(o => o.classList.toggle("on", o === b)); saved();
      b.closest(".card").querySelector(".tag").textContent = `${k.mcq.filter(Boolean).length}/${k.mcq.length}`;
    }));
    $$("#keyGrid .tf").forEach(b => (b.onclick = () => {
      if (ro) return; const i = +b.dataset.q, j = +b.dataset.j, s = k.tf[i].split("");
      s[j] = s[j] === "Đ" ? "S" : s[j] === "S" ? "-" : "Đ"; k.tf[i] = s.join("");
      b.className = "tf " + (s[j] === "Đ" ? "d" : s[j] === "S" ? "s" : ""); b.querySelector("em").textContent = s[j] === "-" ? "" : s[j]; saved();
    }));
    $$("#keyGrid .kp3 input").forEach(inp => { inp.disabled = ro; inp.oninput = () => { k.short[+inp.dataset.q] = normShort(inp.value); saved(); }; });
  }
  const normShort = v => String(v ?? "").trim().replace(/\s+/g, "").replace(".", ",").replace(/[–−]/g, "-").slice(0, 4);
  const normTF = v => String(v ?? "").toUpperCase().replace(/[^ĐDSTF]/g, "").replace(/[DT]/g, "Đ").replace(/F/g, "S").slice(0, 4).padEnd(4, "-");

  // Đọc tệp Excel (.xlsx) không cần thư viện ngoài: giải nén ZIP bằng DecompressionStream
  async function readXlsx(buf, allSheets) {
    const dv = new DataView(buf), u8 = new Uint8Array(buf);
    let eocd = -1;
    for (let i = buf.byteLength - 22; i >= Math.max(0, buf.byteLength - 66000); i--) if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
    if (eocd < 0) throw new Error("Tệp Excel bị hỏng.");
    const files = {}, dec = new TextDecoder();
    let p = dv.getUint32(eocd + 16, true);
    for (let n = dv.getUint16(eocd + 10, true); n > 0; n--) {
      const method = dv.getUint16(p + 10, true), size = dv.getUint32(p + 20, true), nl = dv.getUint16(p + 28, true);
      const el = dv.getUint16(p + 30, true), cl = dv.getUint16(p + 32, true), off = dv.getUint32(p + 42, true);
      files[dec.decode(u8.subarray(p + 46, p + 46 + nl))] = { method, size, off };
      p += 46 + nl + el + cl;
    }
    async function text(name) {
      const f = files[name]; if (!f) return null;
      const start = f.off + 30 + dv.getUint16(f.off + 26, true) + dv.getUint16(f.off + 28, true), data = u8.subarray(start, start + f.size);
      if (f.method === 0) return dec.decode(data);
      return new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).text();
    }
    const xml = s => new DOMParser().parseFromString(s, "application/xml");
    const ssx = await text("xl/sharedStrings.xml");
    const shared = ssx ? Array.from(xml(ssx).getElementsByTagName("si")).map(si => Array.from(si.getElementsByTagName("t")).map(t => t.textContent).join("")) : [];
    const sheets = Object.keys(files).filter(n => /^xl\/worksheets\/sheet\d+\.xml$/.test(n)).sort((a, b) => parseInt(a.match(/\d+/)) - parseInt(b.match(/\d+/)));
    if (!sheets.length) throw new Error("Không thấy trang tính trong tệp Excel.");
    const out = [];
    for (const name of allSheets ? sheets : sheets.slice(0, 1)) out.push(await sheetRows(name));
    return allSheets ? out : out[0];
    async function sheetRows(name) {
    const rows = [];
    for (const c of xml(await text(name)).getElementsByTagName("c")) {
      const ref = c.getAttribute("r") || "", m = ref.match(/^([A-Z]+)(\d+)$/); if (!m) continue;
      const col = m[1].split("").reduce((s, ch) => s * 26 + ch.charCodeAt(0) - 64, 0) - 1, row = +m[2] - 1;
      const t = c.getAttribute("t"), v = c.getElementsByTagName("v")[0];
      let val = t === "s" ? shared[+v?.textContent] : t === "inlineStr" ? Array.from(c.getElementsByTagName("t")).map(x => x.textContent).join("") : v ? v.textContent : "";
      if (!t || t === "n") { const x = parseFloat(val); if (!isNaN(x)) val = String(Math.round(x * 1e6) / 1e6); }
      (rows[row] = rows[row] || [])[col] = val ?? "";
    }
    return Array.from(rows, r => Array.from(r || [], x => x ?? ""));
    }
  }
  /** Tệp "Đáp án cho điện thoại (Excel)" của web: bảng đáp án + trang thông tin (cột C = tên trường) → bài thi */
  function examFromSheets(sheets) {
    const info = sheets.find(rows => rows.some(r => r[2] === "format" && r[1] === "smartshuffle-key/1"));
    if (!info) throw new Error("Tệp Excel không có trang “Thong tin”. Tải lại bằng nút “Đáp án cho điện thoại” trên web, hoặc tạo bài thi mới rồi chọn Nhập Excel.");
    const e = { subject: {} };
    for (const r of info.slice(1)) {
      const f = String(r[2] || "").trim(), v = String(r[1] ?? "").trim(); if (!f) continue;
      if (f.startsWith("subject.")) { const n = f.slice(8); e.subject[n] = /^n_|_point$/.test(n) ? Number(v.replace(",", ".")) : v; }
      else e[f] = v;
    }
    const s = e.subject, nums = [s.n_mcq, s.n_tf, s.n_short, s.mcq_point, s.short_point];
    if (!e.id || !s.code || !nums.every(Number.isFinite)) throw new Error("Trang “Thong tin” trong tệp Excel bị thiếu dữ liệu.");
    const table = parseKeyTable(sheets.find(rows => rows !== info) || []);
    e.versions = Object.entries(table).map(([code, k]) => ({ code, key: fitKey({
      mcq: Array.from(k.mcq, x => x || ""), tf: Array.from(k.tf, x => x || "----"), short: Array.from(k.short, x => x || "") }, s) }));
    return e;
  }
  function readCsv(t) {
    t = t.replace(/^\ufeff/, "");
    const first = t.split(/\r?\n/)[0], d = [";", "\t", ","].sort((a, b) => first.split(b).length - first.split(a).length)[0];
    return t.split(/\r?\n/).filter(l => l.trim()).map(l => {
      const out = []; let cell = "", q = false;
      for (let i = 0; i < l.length; i++) {
        const ch = l[i];
        if (q) { if (ch === '"' && l[i + 1] === '"') { cell += '"'; i++; } else if (ch === '"') q = false; else cell += ch; }
        else if (ch === '"') q = true; else if (ch === d) { out.push(cell); cell = ""; } else cell += ch;
      }
      out.push(cell); return out;
    });
  }
  /** Bảng "Mã đề | I.1 … | II.1 … | III.1 …" (giống Bang_dap_an.xlsx của web) → {code: {mcq,tf,short}} */
  function parseKeyTable(rows) {
    const hi = rows.findIndex(r => r && /m[ãa]\s*đ?d?[ềe]|^code$/i.test(String(r[0] || "").trim()));
    if (hi < 0) throw new Error("Không thấy dòng tiêu đề có cột “Mã đề”.");
    const cols = rows[hi].map(h => {
      h = String(h).trim().replace(/^câu\s*/i, "");
      let m = h.match(/^(III|II|I)\s*[.\-_ ]\s*(\d+)$/i);
      if (m) return [{ I: "mcq", II: "tf", III: "short" }[m[1].toUpperCase()], +m[2] - 1];
      m = h.match(/^(\d+)$/); return m ? ["mcq", +m[1] - 1] : null;
    });
    const out = {};
    for (const r of rows.slice(hi + 1)) {
      const code = String(r[0] || "").trim().replace(/\.0+$/, ""); if (!/^\d{1,4}$/.test(code)) continue;
      const k = { mcq: [], tf: [], short: [] };
      cols.forEach((c, j) => {
        if (!c || j === 0) return;
        const v = r[j] ?? "";
        if (c[0] === "mcq") k.mcq[c[1]] = String(v).trim().toUpperCase().replace(/[^ABCD]/g, "").slice(0, 1);
        else if (c[0] === "tf") k.tf[c[1]] = normTF(v);
        else k.short[c[1]] = normShort(v);
      });
      out[code] = k;
    }
    if (!Object.keys(out).length) throw new Error("Không có dòng đáp án nào (cột đầu là mã đề).");
    return out;
  }
  $("#keyFile").onchange = async ev => {
    const f = ev.target.files[0]; ev.target.value = ""; const e = cur(); if (!f || !e || !e.local) return;
    try {
      const rows = /\.csv$/i.test(f.name) ? readCsv(await f.text()) : await readXlsx(await f.arrayBuffer());
      const table = parseKeyTable(rows), s = e.subject;
      const len = part => Math.max(0, ...Object.values(table).map(k => k[part].length));
      s.n_mcq = Math.min(40, Math.max(s.n_mcq, len("mcq"))); s.n_tf = Math.min(8, Math.max(s.n_tf, len("tf"))); s.n_short = Math.min(6, Math.max(s.n_short, len("short")));
      let n = 0;
      for (const [code, k] of Object.entries(table)) {
        let v = e.versions.find(x => sameCode(x.code, code));
        if (!v) { v = { code, key: blankKey(s) }; e.versions.push(v); }
        v.key = fitKey({ mcq: Array.from(k.mcq, x => x || ""), tf: Array.from(k.tf, x => x || "----"), short: Array.from(k.short, x => x || "") }, s); n++;
      }
      e.versions.forEach(v => (v.key = fitKey(v.key, s)));
      saveExams(); keyCode = e.versions.find(v => sameCode(v.code, Object.keys(table)[0])).code;
      toast(`Đã nhập đáp án ${n} mã đề.`, "ok"); renderKey();
    } catch (err) { toast(err.message || "Không đọc được tệp.", "err"); }
  };
  $("#keyTpl").onclick = () => {
    const e = cur(); if (!e) return; const s = e.subject;
    const head = ["Mã đề", ...Array.from({ length: s.n_mcq }, (_, i) => `I.${i + 1}`), ...Array.from({ length: s.n_tf }, (_, i) => `II.${i + 1}`), ...Array.from({ length: s.n_short }, (_, i) => `III.${i + 1}`)];
    const rows = e.versions.map(v => [v.code, ...v.key.mcq, ...v.key.tf.map(x => x.replace(/-/g, "")), ...v.key.short]);
    saveFile(`DapAn_${slug(e.title)}.csv`, toCsv([head, ...rows]));
  };

  // ---------------------------------------------------------------- 3. CHẤM BÀI
  $("#cam").onchange = ev => gradeFiles(ev.target.files);
  $("#pick").onchange = ev => gradeFiles(ev.target.files);
  async function gradeFiles(files) {
    const e = cur();
    if (!e) { toast("Hãy chọn bài thi trước.", "err"); return; }
    for (const file of Array.from(files)) {
      $("#busy").classList.remove("hidden");
      await new Promise(r => setTimeout(r, 30));
      try { await gradeOne(e, file); }
      catch (err) { $("#out").insertAdjacentHTML("afterbegin", `<div class="msg err">${esc(file.name || "Ảnh")}: ${esc(err.message)}</div>`); }
      $("#busy").classList.add("hidden");
    }
    $("#cam").value = ""; $("#pick").value = "";
  }
  async function gradeOne(e, file) {
    const out = SSOMR.read(await SSOMR.loadImage(file)), ans = out.result;
    const code = $("#forceCode").value.trim() || ans.made;
    let v = e.versions.find(x => sameCode(x.code, code)), warn = [];
    if (!v && e.versions.length === 1) { v = e.versions[0]; if (!/^\?+$/.test(ans.made)) warn.push(`Mã đề trên phiếu “${ans.made}” khác ${v.code}; đã chấm theo mã ${v.code}.`); }
    if (!v) {
      const img = SSOMR.annotate(out, null, null);
      showCard({ warn: `Mã đề đọc được “${ans.made}” không có trong bài thi (${e.versions.map(x => x.code).join(", ")}). Nhập mã đề ở ô bên trên rồi chụp lại.`, ans, img });
      return;
    }
    const k = v.key, [s1, s2, s3] = ans.sheet;
    if (k.mcq.length > s1 || k.tf.length > s2 || k.short.length > s3)
      warn.push(`Phiếu chỉ có ${s1}-${s2}-${s3} câu, bài thi có ${k.mcq.length}-${k.tf.length}-${k.short.length} câu: các câu thiếu bị tính sai.`);
    if (!keyFull(k)) warn.push(`Đáp án mã ${v.code} chưa nhập đủ.`);
    const detail = SSOMR.score(ans, k, e.subject), img = SSOMR.annotate(out, k, detail);
    const rec = { ok: true, rid: Date.now().toString(36) + Math.random().toString(36).slice(2, 6), sbd: ans.sbd, made: ans.made, code_used: v.code, answers: ans, ...detail,
                  warning: warn.join(" "), time: new Date().toLocaleString("sv-SE"), file: file.name || "camera", device: "điện thoại", synced: false };
    const arr = results[e.id] || [];
    const dup = /[?*]/.test(rec.sbd) ? [] : arr.filter(r => r.sbd === rec.sbd);
    for (const r of dup) if (r.rid) idb.del(r.rid);
    results[e.id] = arr.filter(r => !dup.includes(r)).concat(rec); saveResults();
    if (prefs.keepImg) {
      const blob = await new Promise(r => img.toBlob(r, "image/jpeg", 0.72));
      const t = document.createElement("canvas"); t.width = 92; t.height = Math.round(92 * img.height / img.width);
      t.getContext("2d").drawImage(img, 0, 0, t.width, t.height);
      await idb.put(rec.rid, { full: blob, thumb: t.toDataURL("image/jpeg", 0.6) });
    }
    showCard({ rec, exam: e, img });
    if (prefs.autoSend && !e.local) sendResults(e.id, true);
  }
  function resultHtml(rec, e) {
    const k = (e.versions.find(v => v.code === rec.code_used) || e.versions[0]).key, a = rec.answers;
    const p1 = k.mcq.map((x, i) => `<span class="pill ${a.p1[i] === x ? "ok" : "bad"}">${i + 1}${a.p1[i] || "–"}</span>`).join("");
    const p2 = k.tf.map((x, i) => `<span class="pill ${rec.p2_counts[i] === 4 ? "ok" : rec.p2_counts[i] ? "" : "bad"}">${i + 1}:${(a.p2[i] || []).map(c => c || "–").join("")}</span>`).join("");
    const p3 = k.short.map((x, i) => `<span class="pill ${rec.p3_ok[i] ? "ok" : "bad"}">${i + 1}: ${esc(a.p3[i] || "–")}</span>`).join("");
    return `<div class="sub">SBD <b>${esc(rec.sbd)}</b> · Mã đề <b>${esc(rec.code_used)}</b></div>
      <div class="score">${fmt(rec.total)} <small>/ ${fmt(maxScore(e.subject))} điểm</small></div>
      <div class="parts3"><div><b>${fmt(rec.score_p1)}</b>Phần I</div><div><b>${fmt(rec.score_p2)}</b>Phần II</div><div><b>${fmt(rec.score_p3)}</b>Phần III</div></div>
      ${rec.warning ? `<div class="msg warn">${esc(rec.warning)}</div>` : ""}
      ${/[?*]/.test(rec.sbd) ? `<div class="msg warn">Số báo danh tô thiếu (?) hoặc tô nhiều ô (*).</div>` : ""}
      ${k.mcq.length ? `<div style="margin-top:6px"><b>Phần I</b><br>${p1}</div>` : ""}
      ${k.tf.length ? `<div style="margin-top:6px"><b>Phần II</b><br>${p2}</div>` : ""}
      ${k.short.length ? `<div style="margin-top:6px"><b>Phần III</b><br>${p3}</div>` : ""}`;
  }
  function showCard({ rec, exam, img, warn, ans }) {
    const w = document.createElement("div"); w.className = "card res";
    w.innerHTML = warn ? `<div class="msg warn">${esc(warn)}</div><div class="sub">SBD đọc được: ${esc(ans.sbd)}</div>` : resultHtml(rec, exam);
    const im = new Image(); im.src = img.toDataURL("image/jpeg", 0.75); w.appendChild(im);
    const out = $("#out"); out.insertBefore(w, out.firstChild);
    while (out.children.length > 5) out.removeChild(out.lastChild);
  }

  // ---------------------------------------------------------------- 4. BÀI ĐÃ CHẤM
  $("#q").oninput = () => renderGraded();
  function renderGraded() {
    renderPick();
    const e = cur(), q = $("#q").value.trim();
    const rs = e ? (results[e.id] || []).filter(r => !q || r.sbd.includes(q)).sort((a, b) => b.time.localeCompare(a.time)) : [];
    if (!rs.length) { $("#glist").innerHTML = `<div class="card empty">${IC("image", 40)}<div>${q ? "Không tìm thấy." : "Chưa có bài nào được chấm."}</div></div>`; return; }
    $("#glist").innerHTML = `<div class="card">` + rs.map(r => `<div class="item" data-rid="${esc(r.rid || "")}" data-sbd="${esc(r.sbd)}"><img alt="">
      <div class="t"><b>SBD ${esc(r.sbd)}</b><small>Mã ${esc(r.code_used)} · ${esc(r.time.slice(5, 16))}${e.local ? "" : r.synced ? " · đã gửi" : " · chưa gửi"}</small>
      ${r.warning ? `<div><span class="tag warn">Cần xem lại</span></div>` : ""}</div><div class="sc">${fmt(r.total)}</div></div>`).join("") + `</div>`;
    $$("#glist .item").forEach(it => {
      it.onclick = () => openDetail(it.dataset.sbd, it.dataset.rid);
      if (it.dataset.rid) idb.get(it.dataset.rid).then(x => { if (x) it.querySelector("img").src = x.thumb; });
    });
  }
  async function openDetail(sbd, rid) {
    const e = cur(), r = (results[e.id] || []).find(x => (rid ? x.rid === rid : x.sbd === sbd)); if (!r) return;
    const img = r.rid ? await idb.get(r.rid) : null;
    $("#detail").innerHTML = `<div class="card res">${resultHtml(r, e)}${img ? `<img src="${URL.createObjectURL(img.full)}" alt="Ảnh phiếu đã chấm">` : `<p class="hint">Không lưu ảnh của bài này.</p>`}</div>
      <button class="btn danger full" id="delRes">${IC("trash")}Xóa bài này</button>`;
    $("#delRes").onclick = () => {
      if (!confirm(`Xóa kết quả SBD ${r.sbd}?`)) return;
      results[e.id] = results[e.id].filter(x => x !== r); saveResults(); if (r.rid) idb.del(r.rid); history.back();
    };
    go("detail");
  }

  // ---------------------------------------------------------------- 5. KẾT QUẢ
  function renderStats() {
    renderPick();
    const e = cur(), rs = e ? results[e.id] || [] : [];
    $("#sendResults").classList.toggle("hidden", !e || e.local);
    $("#exportCsv").disabled = !rs.length;
    if (!rs.length) { $("#kq").innerHTML = `<div class="card empty">${IC("chart", 40)}<div>Chưa có kết quả.</div></div>`; return; }
    const tot = rs.map(r => r.total || 0), max = maxScore(e.subject) || 10, avg = tot.reduce((a, b) => a + b, 0) / rs.length;
    const pct = f => Math.round(rs.filter(f).length / rs.length * 100);
    const bins = Array(10).fill(0); tot.forEach(t => bins[Math.min(9, Math.floor(t / max * 10))]++);
    const top = Math.max(...bins), unsent = rs.filter(r => !r.synced).length;
    const rate = (arr, fn) => arr.map((_, i) => { const xs = rs.map(r => fn(r, i)).filter(x => x !== null); return xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0; });
    const col = p => (p >= 0.7 ? "#16a34a" : p >= 0.4 ? "#f59e0b" : "#dc2626");
    const s = e.subject, any = Array.from;
    const r1 = rate(any({ length: s.n_mcq }), (r, i) => (r.p1_ok && i < r.p1_ok.length ? +r.p1_ok[i] : null));
    const r2 = rate(any({ length: s.n_tf }), (r, i) => (r.p2_counts && i < r.p2_counts.length ? r.p2_counts[i] / 4 : null));
    const r3 = rate(any({ length: s.n_short }), (r, i) => (r.p3_ok && i < r.p3_ok.length ? +r.p3_ok[i] : null));
    const grid = (arr, lab) => arr.length ? `<h3 style="margin-top:14px">${lab}</h3><div class="qrate">${arr.map((p, i) => `<div style="background:${col(p)}"><b>${Math.round(p * 100)}%</b>Câu ${i + 1}</div>`).join("")}</div>` : "";
    $("#kq").innerHTML = `<div class="kpis"><div><b>${rs.length}</b>bài</div><div><b>${fmt(avg)}</b>điểm TB</div><div><b>${fmt(Math.max(...tot))}</b>cao nhất</div>
        <div><b>${fmt(Math.min(...tot))}</b>thấp nhất</div><div><b>${pct(r => r.total >= max / 2)}%</b>đạt ≥ 5</div><div><b>${e.local ? pct(r => r.total >= max * 0.8) + "%" : unsent}</b>${e.local ? "từ 8 điểm" : "chưa gửi"}</div></div>
      <div class="card"><h3>Phổ điểm</h3><div class="hist">${bins.map(b => `<div>${b ? `<em>${b}</em>` : ""}<i style="height:${top ? b / top * 100 : 0}%"></i></div>`).join("")}</div>
        <div class="hx">${bins.map((_, i) => `<span>${i}</span>`).join("")}</div></div>
      <div class="card"><h3>Tỉ lệ làm đúng theo câu</h3><p class="hint" style="margin-top:-6px">Theo số câu trên phiếu (Phần II: tỉ lệ ý đúng).</p>
        ${grid(r1, "Phần I")}${grid(r2, "Phần II")}${grid(r3, "Phần III")}</div>`;
  }
  const slug = t => String(t || "baithi").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D").replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, "");
  const toCsv = rows => "\ufeff" + rows.map(r => r.map(v => `"${String(v ?? "").replace(/"/g, '""')}"`).join(";")).join("\r\n");
  async function saveFile(name, text) {
    const blob = new Blob([text], { type: "text/csv" }), file = new File([blob], name, { type: "text/csv" });
    if (navigator.canShare && navigator.canShare({ files: [file] })) { try { await navigator.share({ files: [file], title: name }); return; } catch {} }
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click();
  }
  $("#exportCsv").onclick = () => {
    const e = cur(), rs = (results[e.id] || []).slice().sort((a, b) => a.sbd.localeCompare(b.sbd)), s = e.subject;
    const n = x => String(x ?? "").replace(".", ",");
    const head = ["STT", "SBD", "Mã đề", "Điểm P.I", "Điểm P.II", "Điểm P.III", "Tổng", "Phần I", "Phần II", "Phần III", "Thời gian"];
    const rows = rs.map((r, i) => [i + 1, r.sbd, r.code_used, n(r.score_p1), n(r.score_p2), n(r.score_p3), n(r.total),
      r.answers.p1.slice(0, s.n_mcq).map(x => x || "_").join(" "), r.answers.p2.slice(0, s.n_tf).map(x => x.map(c => c || "_").join("")).join(" | "),
      r.answers.p3.slice(0, s.n_short).map(x => x || "_").join(" | "), r.time]);
    saveFile(`KetQua_${slug(e.title)}.csv`, toCsv([head, ...rows]));
  };
  async function sendResults(id, quiet) {
    const rs = (results[id] || []).filter(r => !r.synced);
    if (!rs.length) { if (!quiet) toast("Không có kết quả mới cần gửi.", "ok"); return; }
    try {
      await call(`/api/m/results/${encodeURIComponent(id)}`, { method: "POST", body: JSON.stringify(rs.map(({ synced, rid, warning, ...r }) => r)) });
      rs.forEach(r => (r.synced = true)); saveResults();
      if (!quiet) toast(`Đã gửi ${rs.length} kết quả về web.`, "ok");
    } catch (e) { if (!quiet) toast(e.message, "err"); }
    if (view === "kq") renderStats();
  }
  $("#sendResults").onclick = () => cur() && sendResults(curId, false);

  // ---------------------------------------------------------------- 6. CÀI ĐẶT & kết nối
  async function call(path, opts = {}) {
    if (!conn.server) throw new Error("Chưa kết nối tài khoản (mục Cài đặt).");
    const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 8000);
    try {
      const r = await fetch(conn.server.replace(/\/+$/, "") + path, { ...opts, signal: ctl.signal,
        headers: { "X-SS-Token": conn.pin, "Content-Type": "application/json", ...(opts.headers || {}) } });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `Lỗi ${r.status}`);
      return data;
    } catch (e) {
      if (e.name === "AbortError" || e instanceof TypeError) throw new Error("Không kết nối được máy chủ. Kiểm tra mạng và địa chỉ.");
      throw e;
    } finally { clearTimeout(t); }
  }
  async function checkConn(silent) {
    const el = $("#conn");
    try {
      await call("/api/m/ping"); mergeExams(await call("/api/m/exams"));
      el.textContent = "● Đã kết nối"; el.className = "conn on"; if (view === "home") renderHome();
      return true;
    } catch (e) { el.textContent = "Ngoại tuyến"; el.className = "conn"; if (!silent) throw e; return false; }
  }
  function renderSettings() {
    $("#server").value = conn.server; $("#pin").value = conn.pin;
    $("#autoSend").checked = prefs.autoSend; $("#keepImg").checked = prefs.keepImg;
    const nr = Object.values(results).reduce((s, a) => s + a.length, 0);
    $("#storage").innerHTML = `${Object.keys(exams).length} bài thi · ${nr} bài đã chấm`;
  }
  $("#autoSend").onchange = () => { prefs.autoSend = $("#autoSend").checked; store.set("prefs", prefs); };
  $("#keepImg").onchange = () => { prefs.keepImg = $("#keepImg").checked; store.set("prefs", prefs); };
  $("#saveConn").onclick = async () => {
    let s = $("#server").value.trim(), pin = $("#pin").value.trim().toUpperCase();
    const link = s.match(/^(https?:\/\/[^/#]+)(?:\/m\/?)?#pair=([A-Za-z0-9]{6,8})/);   // dán cả đường dẫn ghép nối
    if (link) { s = link[1]; pin = link[2].toUpperCase(); }
    s = s.replace(/\/m\/?$/, "").replace(/\/+$/, "");
    if (s && !/^https?:\/\//.test(s)) s = (/^(\d+\.){3}\d+(:\d+)?$/.test(s) ? "http://" : "https://") + s;
    if (/^http:\/\/(\d+\.){3}\d+$/.test(s)) s += ":8765";      // bản máy tính trong mạng Wi-Fi
    conn = { server: s, pin }; store.set("conn", conn);
    $("#server").value = s; $("#pin").value = pin;
    $("#connMsg").innerHTML = `<div class="msg info" style="margin-top:10px"><span class="spin"></span> Đang kiểm tra…</div>`;
    try { await checkConn(false); $("#connMsg").innerHTML = `<div class="msg ok" style="margin-top:10px">Đã kết nối · ${Object.values(exams).filter(e => !e.local).length} bộ đề từ web</div>`; }
    catch (e) { $("#connMsg").innerHTML = `<div class="msg err" style="margin-top:10px">${esc(e.message)}</div>`; }
  };
  $("#wipe").onclick = async () => {
    if (!confirm("Xóa toàn bộ bài thi, đáp án, kết quả, ảnh và thông tin kết nối trên điện thoại này?")) return;
    ["exams", "results", "conn", "lastExam", "prefs"].forEach(k => localStorage.removeItem("ss_" + k));
    await idb.clear(); location.reload();
  };

  // ---------------------------------------------------------------- khởi động
  if (servedByWeb && !conn.server) conn.server = location.origin;
  const pairMatch = location.hash.match(/pair=([A-Za-z0-9]{6,8})/);
  if (pairMatch) {
    conn = { server: servedByWeb ? location.origin : conn.server, pin: pairMatch[1].toUpperCase() };
    store.set("conn", conn); history.replaceState({ v: "home" }, "", location.pathname);
  }
  $("#ver").textContent = `SmartShuffle Chấm bài · phiên bản ${APP_VERSION}` + (isNative ? " (Android)" : "");
  if ("serviceWorker" in navigator && window.isSecureContext && !isNative) navigator.serviceWorker.register("sw.js").catch(() => {});
  let installEvt = null;
  window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); installEvt = e; $("#installBtn").classList.remove("hidden"); });
  $("#installBtn").onclick = async () => { if (!installEvt) return; installEvt.prompt(); await installEvt.userChoice; installEvt = null; $("#installBtn").classList.add("hidden"); };
  const standalone = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone;
  if (!isNative && !standalone && /iPhone|iPad/.test(navigator.userAgent)) $("#iosHint").classList.remove("hidden");
  for (const e of Object.values(exams)) if (e.local) e.versions.forEach(v => (v.key = fitKey(v.key, e.subject)));
  if (!cur()) setCur(Object.keys(exams)[0] || "");
  SSIcons.hydrate();
  go("home", false);
  if (conn.server && conn.pin) checkConn(true);
})();

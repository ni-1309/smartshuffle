/* SmartShuffle – ứng dụng chấm bài trên điện thoại.
 * Dữ liệu lưu trên máy (localStorage): bộ đáp án, kết quả chấm, thông tin kết nối.
 * Chấm hoàn toàn offline; chỉ cần mạng khi tải đáp án / gửi kết quả về máy tính. */
(function () {
  "use strict";
  const APP_VERSION = "1.2.0";
  const $ = s => document.querySelector(s);
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = x => (x ?? 0).toLocaleString("vi-VN", { maximumFractionDigits: 2 });
  const store = {
    get: (k, d) => { try { return JSON.parse(localStorage.getItem("ss_" + k)) ?? d; } catch { return d; } },
    set: (k, v) => localStorage.setItem("ss_" + k, JSON.stringify(v)),
  };
  let exams = store.get("exams", {});       // id -> gói đáp án
  let results = store.get("results", {});   // id -> [kết quả]
  let conn = store.get("conn", { server: "", pin: "" });
  const isNative = !!window.Capacitor;
  const servedByDesktop = !isNative && /^https?:$/.test(location.protocol) && location.pathname.startsWith("/m");

  // ---------------------------------------------------------------- khởi động
  if (servedByDesktop && !conn.server) conn.server = location.origin;
  const pairMatch = location.hash.match(/pair=([A-Za-z0-9]{6,8})/);
  if (pairMatch) {
    conn = { server: servedByDesktop ? location.origin : conn.server, pin: pairMatch[1].toUpperCase() };
    store.set("conn", conn);
    history.replaceState(null, "", location.pathname);
  }
  $("#ver").textContent = `Phiên bản ${APP_VERSION}` + (isNative ? " (ứng dụng Android)" : "");
  if ("serviceWorker" in navigator && window.isSecureContext && !isNative) navigator.serviceWorker.register("sw.js").catch(() => {});

  document.querySelectorAll("nav button").forEach(b => (b.onclick = () => show(b.dataset.v)));
  function show(v) {
    document.querySelectorAll("nav button").forEach(b => b.classList.toggle("on", b.dataset.v === v));
    document.querySelectorAll("main > section").forEach(s => s.classList.toggle("hidden", s.id !== "v-" + v));
    if (v === "de") renderExams();
    if (v === "kq") renderResults();
    if (v === "kn") { $("#server").value = conn.server; $("#pin").value = conn.pin; }
    window.scrollTo(0, 0);
  }

  // ---------------------------------------------------------------- kết nối máy tính
  async function call(path, opts = {}) {
    if (!conn.server) throw new Error("Chưa kết nối tài khoản (tab Kết nối).");
    const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 8000);
    try {
      const r = await fetch(conn.server.replace(/\/+$/, "") + path, {
        ...opts, signal: ctl.signal, headers: { "X-SS-Token": conn.pin, "Content-Type": "application/json", ...(opts.headers || {}) },
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || `Lỗi ${r.status}`);
      return data;
    } catch (e) {
      if (e.name === "AbortError" || e instanceof TypeError) throw new Error("Không kết nối được máy chủ. Kiểm tra mạng và địa chỉ (bản máy tính: cùng Wi-Fi và phần mềm đang mở).");
      throw e;
    } finally { clearTimeout(t); }
  }
  async function checkConn(silent) {
    const el = $("#conn");
    try {
      await call("/api/m/ping");
      await call("/api/m/exams").then(list => { mergeExams(list); });
      el.textContent = "● Đã kết nối"; el.className = "conn on";
      return true;
    } catch (e) {
      el.textContent = "● Chưa kết nối"; el.className = "conn off";
      if (!silent) throw e;
      return false;
    }
  }
  $("#saveConn").onclick = async () => {
    let s = $("#server").value.trim(), pin = $("#pin").value.trim().toUpperCase();
    const link = s.match(/^(https?:\/\/[^/#]+)(?:\/m\/?)?#pair=([A-Za-z0-9]{6,8})/);   // dán cả đường dẫn ghép nối
    if (link) { s = link[1]; pin = link[2].toUpperCase(); }
    s = s.replace(/\/m\/?$/, "").replace(/\/+$/, "");
    if (s && !/^https?:\/\//.test(s)) s = (/^(\d+\.){3}\d+(:\d+)?$/.test(s) ? "http://" : "https://") + s;
    if (/^http:\/\/(\d+\.){3}\d+$/.test(s)) s += ":8765";      // bản máy tính trong mạng Wi-Fi
    conn = { server: s, pin };
    $("#pin").value = pin;
    store.set("conn", conn);
    $("#server").value = s;
    $("#connMsg").innerHTML = `<div class="msg">Đang kiểm tra…</div>`;
    try { await checkConn(false); $("#connMsg").innerHTML = `<div class="msg ok">Kết nối thành công. Đã tải ${Object.keys(exams).length} bộ đề.</div>`; fillExamSelects(); }
    catch (e) { $("#connMsg").innerHTML = `<div class="msg err">${esc(e.message)}</div>`; }
  };

  // ---------------------------------------------------------------- bộ đề
  function validExam(e) { return e && e.id && e.subject && Array.isArray(e.versions) && e.versions.every(v => v.code && v.key); }
  function mergeExams(list) {
    let n = 0;
    for (const e of list) if (validExam(e)) { exams[e.id] = e; n++; }
    store.set("exams", exams); fillExamSelects();
    return n;
  }
  function fillExamSelects() {
    const list = Object.values(exams).sort((a, b) => (b.created || "").localeCompare(a.created || ""));
    const opts = list.map(e => `<option value="${esc(e.id)}">${esc(e.title)} (${e.versions.map(v => v.code).join(", ")})</option>`).join("");
    for (const sel of [$("#exam"), $("#rexam")]) {
      const cur = sel.value; sel.innerHTML = opts || `<option value="">— chưa có bộ đề —</option>`;
      if (cur && exams[cur]) sel.value = cur; else if (store.get("lastExam") && exams[store.get("lastExam")]) sel.value = store.get("lastExam");
    }
    $("#examHint").innerHTML = list.length ? "" : `Chưa có đáp án. Vào tab <b>📚 Bộ đề</b> để tải từ máy tính hoặc nhập file.`;
  }
  $("#exam").onchange = () => store.set("lastExam", $("#exam").value);
  $("#syncExams").onclick = async () => {
    const btn = $("#syncExams"); btn.disabled = true;
    try { const list = await call("/api/m/exams"); const n = mergeExams(list); toast(`Đã tải ${n} bộ đề.`, "ok"); }
    catch (e) { toast(e.message, "err"); }
    btn.disabled = false; renderExams();
  };
  $("#importKey").onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    try {
      const data = JSON.parse(await f.text());
      const n = mergeExams(Array.isArray(data) ? data : [data]);
      toast(n ? `Đã nhập ${n} bộ đề.` : "File không đúng định dạng đáp án SmartShuffle.", n ? "ok" : "err");
    } catch { toast("Không đọc được file đáp án.", "err"); }
    e.target.value = ""; renderExams();
  };
  function renderExams() {
    const list = Object.values(exams);
    $("#examList").innerHTML = `<div class="card"><h3>Bộ đề trên điện thoại (${list.length})</h3>` +
      (list.map(e => `<div class="item"><div><b>${esc(e.title)}</b><div class="sub">${esc(e.subject.name)} · mã đề ${e.versions.map(v => v.code).join(", ")}
        · ${(results[e.id] || []).length} bài đã chấm</div></div><button class="btn danger" data-del="${esc(e.id)}">Xóa</button></div>`).join("") || `<p class="hint">Chưa có.</p>`) + `</div>`;
    document.querySelectorAll("[data-del]").forEach(b => (b.onclick = () => {
      if (!confirm("Xóa bộ đề và kết quả chấm của bộ đề này trên điện thoại?")) return;
      delete exams[b.dataset.del]; delete results[b.dataset.del];
      store.set("exams", exams); store.set("results", results); fillExamSelects(); renderExams();
    }));
  }

  // ---------------------------------------------------------------- chấm
  $("#cam").onchange = e => gradeFiles(e.target.files);
  $("#pick").onchange = e => gradeFiles(e.target.files);
  async function gradeFiles(files) {
    const id = $("#exam").value;
    if (!id || !exams[id]) { toast("Hãy chọn bộ đề trước (tab Bộ đề).", "err"); return; }
    const exam = exams[id];
    for (const file of Array.from(files)) {
      $("#busy").classList.remove("hidden");
      await new Promise(r => setTimeout(r, 30));
      try {
        const canvas = await SSOMR.loadImage(file);
        const out = SSOMR.read(canvas);
        const ans = out.result;
        const code = $("#forceCode").value.trim() || ans.made;
        const v = exam.versions.find(x => x.code === code);
        if (!v) {
          const img = SSOMR.annotate(out, null, null);
          showResult({ warn: `Mã đề đọc được “${ans.made}” không có trong bộ đề (${exam.versions.map(x => x.code).join(", ")}). Nhập mã đề thủ công rồi chụp lại.`, ans, img });
        } else {
          const detail = SSOMR.score(ans, v.key, exam.subject);
          const img = SSOMR.annotate(out, v.key, detail);
          const rec = { ok: true, sbd: ans.sbd, made: ans.made, code_used: code, answers: ans, ...detail,
                        time: new Date().toLocaleString("sv-SE"), file: file.name || "camera", device: "điện thoại", synced: false };
          const arr = (results[id] || []).filter(r => r.sbd !== rec.sbd || rec.sbd.includes("?"));
          arr.push(rec); results[id] = arr; store.set("results", results);
          showResult({ rec, key: v.key, img });
          autoSend(id);
        }
      } catch (e) {
        $("#out").insertAdjacentHTML("afterbegin", `<div class="msg err">${esc(file.name || "Ảnh")}: ${esc(e.message)}</div>`);
      }
      $("#busy").classList.add("hidden");
    }
    $("#cam").value = ""; $("#pick").value = "";
  }
  function showResult({ rec, key, img, warn, ans }) {
    const wrap = document.createElement("div");
    wrap.className = "card res";
    if (warn) {
      wrap.innerHTML = `<div class="msg warn">${esc(warn)}</div><div class="sub">SBD đọc được: ${esc(ans.sbd)}</div>`;
    } else {
      const a = rec.answers;
      const p1 = key.mcq.map((x, i) => `<span class="pill ${a.p1[i] === x ? "ok" : "bad"}">${i + 1}${a.p1[i] || "–"}</span>`).join("");
      const p2 = key.tf.map((x, i) => `<span class="pill ${rec.p2_counts[i] === 4 ? "ok" : rec.p2_counts[i] ? "" : "bad"}">${i + 1}:${a.p2[i].map(c => c || "–").join("")} (${rec.p2_counts[i]}/4)</span>`).join("");
      const p3 = key.short.map((x, i) => `<span class="pill ${rec.p3_ok[i] ? "ok" : "bad"}">${i + 1}: ${esc(a.p3[i] || "–")}</span>`).join("");
      wrap.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:end">
          <div><div class="sub">SBD <b>${esc(rec.sbd)}</b> · Mã đề <b>${esc(rec.code_used)}</b></div><div class="score">${fmt(rec.total)} điểm</div>
          <div class="sub">P.I ${fmt(rec.score_p1)} · P.II ${fmt(rec.score_p2)} · P.III ${fmt(rec.score_p3)}</div></div></div>
        ${/[?*]/.test(rec.sbd) ? `<div class="msg warn">Số báo danh tô thiếu (?) hoặc tô nhiều ô (*).</div>` : ""}
        ${key.mcq.length ? `<div style="margin-top:8px"><b>Phần I</b><br>${p1}</div>` : ""}
        ${key.tf.length ? `<div style="margin-top:6px"><b>Phần II</b><br>${p2}</div>` : ""}
        ${key.short.length ? `<div style="margin-top:6px"><b>Phần III</b><br>${p3}</div>` : ""}`;
    }
    const im = new Image(); im.src = img.toDataURL("image/jpeg", 0.75); im.style.marginTop = "10px";
    im.onclick = () => im.style.width = im.style.width === "200%" ? "100%" : "200%";
    wrap.appendChild(im);
    const out = $("#out");
    out.insertBefore(wrap, out.firstChild);
    while (out.children.length > 6) out.removeChild(out.lastChild);
  }

  // ---------------------------------------------------------------- kết quả
  $("#rexam").onchange = renderResults;
  function renderResults() {
    const id = $("#rexam").value, rs = (results[id] || []).slice().sort((a, b) => a.sbd.localeCompare(b.sbd));
    if (!rs.length) { $("#stats").innerHTML = ""; $("#rlist").innerHTML = `<div class="card hint">Chưa có bài nào.</div>`; return; }
    const tot = rs.map(r => r.total || 0), unsynced = rs.filter(r => !r.synced).length;
    $("#stats").innerHTML = `<div class="stats"><div><b>${rs.length}</b>bài</div><div><b>${fmt(tot.reduce((a, b) => a + b, 0) / rs.length)}</b>điểm TB</div>
      <div><b>${fmt(Math.max(...tot))}</b>cao nhất</div><div><b>${unsynced}</b>chưa gửi</div></div>`;
    $("#rlist").innerHTML = `<div class="card">` + rs.map(r => `<div class="item"><div><b>SBD ${esc(r.sbd)}</b> <span class="sub">mã ${esc(r.code_used)}</span>
      <div class="sub">${esc(r.time)} ${r.synced ? "· ✓ đã gửi" : "· chưa gửi"}</div></div><div><b class="t">${fmt(r.total)}</b>
      <button class="btn danger" data-rdel="${esc(r.sbd)}" style="padding:6px 10px;margin-left:6px">✕</button></div></div>`).join("") + `</div>`;
    document.querySelectorAll("[data-rdel]").forEach(b => (b.onclick = () => {
      if (!confirm("Xóa kết quả SBD " + b.dataset.rdel + "?")) return;
      results[id] = results[id].filter(r => r.sbd !== b.dataset.rdel); store.set("results", results); renderResults();
    }));
  }
  async function sendResults(id, quiet) {
    const rs = (results[id] || []).filter(r => !r.synced);
    if (!rs.length) { if (!quiet) toast("Không có kết quả mới cần gửi.", "ok"); return; }
    try {
      await call(`/api/m/results/${encodeURIComponent(id)}`, { method: "POST", body: JSON.stringify(rs.map(({ synced, ...r }) => r)) });
      rs.forEach(r => (r.synced = true)); store.set("results", results);
      if (!quiet) toast(`Đã gửi ${rs.length} kết quả.`, "ok");
    } catch (e) { if (!quiet) toast(e.message, "err"); }
    if (!$("#v-kq").classList.contains("hidden")) renderResults();
  }
  function autoSend(id) { if (conn.server && conn.pin) sendResults(id, true); }
  $("#sendResults").onclick = () => sendResults($("#rexam").value, false);
  $("#exportCsv").onclick = async () => {
    const id = $("#rexam").value, e = exams[id], rs = (results[id] || []).slice().sort((a, b) => a.sbd.localeCompare(b.sbd));
    if (!rs.length) return;
    const head = ["STT", "SBD", "Mã đề", "Điểm P.I", "Điểm P.II", "Điểm P.III", "Tổng", "Phần I", "Phần II", "Phần III", "Thời gian"];
    const n = e.subject;
    const rows = rs.map((r, i) => [i + 1, r.sbd, r.code_used, r.score_p1, r.score_p2, r.score_p3, r.total,
      r.answers.p1.slice(0, n.n_mcq || 40).map(x => x || "_").join(" "),
      r.answers.p2.slice(0, n.n_tf).map(x => x.map(c => c || "_").join("")).join(" | "),
      r.answers.p3.slice(0, n.n_short).map(x => x || "_").join(" | "), r.time]);
    const csv = "\ufeff" + [head, ...rows].map(row => row.map(v => `"${String(v ?? "").replace(/"/g, '""').replace(".", ",")}"`).join(";")).join("\r\n");
    const name = `KetQua_${(e.title || id).replace(/[^\p{L}\p{N}]+/gu, "_")}.csv`;
    const blob = new Blob([csv], { type: "text/csv" });
    const file = new File([blob], name, { type: "text/csv" });
    if (navigator.canShare && navigator.canShare({ files: [file] })) {
      try { await navigator.share({ files: [file], title: name }); return; } catch {}
    }
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click();
  };

  $("#wipe").onclick = () => {
    if (!confirm("Xóa toàn bộ bộ đề, kết quả và thông tin kết nối trên điện thoại này?")) return;
    ["exams", "results", "conn", "lastExam"].forEach(k => localStorage.removeItem("ss_" + k));
    location.reload();
  };

  function toast(text, kind) {
    const d = document.createElement("div"); d.className = "msg " + (kind || "");
    d.style.cssText = "position:fixed;left:12px;right:12px;bottom:80px;z-index:9;box-shadow:0 4px 16px rgba(0,0,0,.15)";
    d.textContent = text; document.body.appendChild(d); setTimeout(() => d.remove(), 3500);
  }

  // nút "Cài ứng dụng" (Android/Chrome) khi mở bản web qua HTTPS
  let installEvt = null;
  window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); installEvt = e; $("#installBtn").classList.remove("hidden"); });
  $("#installBtn").onclick = async () => { if (!installEvt) return; installEvt.prompt(); await installEvt.userChoice; installEvt = null; $("#installBtn").classList.add("hidden"); };
  const standalone = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone;
  if (!isNative && !standalone && /iPhone|iPad/.test(navigator.userAgent)) $("#iosHint").classList.remove("hidden");

  fillExamSelects();
  if (conn.server && conn.pin) checkConn(true);
})();

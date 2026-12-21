/* SmartShuffle – nhận dạng phiếu trả lời ngay trên điện thoại (không cần mạng).
 * Thuật toán giống bản máy tính (smartshuffle/omr.py):
 *  1. Tìm 4 ô vuông đen định vị (ngưỡng thích nghi + gán nhãn thành phần liên thông).
 *  2. Tính phép biến đổi phối cảnh (homography) từ tọa độ phiếu (mm) sang ảnh; thử 4 chiều xoay,
 *     chọn chiều có ô nhận dạng ở góc trên-trái.
 *  3. Đo tỉ lệ điểm tối trong từng ô tròn so với nền cục bộ, giải mã SBD, mã đề, 3 phần.
 */
(function (global) {
  "use strict";
  const LY = () => global.SSLayout, K = () => global.SSLayout.C;
  const FILL_MIN = 0.42, FILL_REL = 0.62, DARK_RATIO = 0.68, MAX_DIM = 1800;

  class OMRError extends Error {}

  // ---------------------------------------------------------------- ảnh
  async function loadImage(file) {
    let bmp;
    try {
      bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
    } catch (e) {
      bmp = await new Promise((res, rej) => {
        const img = new Image();
        img.onload = () => res(img);
        img.onerror = () => rej(new OMRError("Không đọc được ảnh."));
        img.src = URL.createObjectURL(file);
      });
    }
    const w0 = bmp.width, h0 = bmp.height;
    const s = Math.min(1, MAX_DIM / Math.max(w0, h0));
    const w = Math.round(w0 * s), h = Math.round(h0 * s);
    const canvas = document.createElement("canvas");
    canvas.width = w; canvas.height = h;
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(bmp, 0, 0, w, h);
    return canvas;
  }

  function toGray(canvas) {
    const { width: w, height: h } = canvas;
    const d = canvas.getContext("2d", { willReadFrequently: true }).getImageData(0, 0, w, h).data;
    const g = new Uint8Array(w * h);
    for (let i = 0, j = 0; i < g.length; i++, j += 4) g[i] = (d[j] * 77 + d[j + 1] * 150 + d[j + 2] * 29) >> 8;
    return { g, w, h };
  }

  function integral(img) {
    const { g, w, h } = img, W = w + 1;
    const I = new Float64Array(W * (h + 1));
    for (let y = 0; y < h; y++) {
      let row = 0;
      for (let x = 0; x < w; x++) {
        row += g[y * w + x];
        I[(y + 1) * W + x + 1] = I[y * W + x + 1] + row;
      }
    }
    return I;
  }
  function boxSum(I, w, h, x0, y0, x1, y1) { // [x0,x1) x [y0,y1)
    x0 = Math.max(0, Math.min(w, x0)); x1 = Math.max(0, Math.min(w, x1));
    y0 = Math.max(0, Math.min(h, y0)); y1 = Math.max(0, Math.min(h, y1));
    const W = w + 1;
    return { s: I[y1 * W + x1] - I[y0 * W + x1] - I[y1 * W + x0] + I[y0 * W + x0], n: (x1 - x0) * (y1 - y0) };
  }

  function otsu(g) {
    const hist = new Float64Array(256);
    for (let i = 0; i < g.length; i++) hist[g[i]]++;
    let sum = 0; for (let i = 0; i < 256; i++) sum += i * hist[i];
    let sumB = 0, wB = 0, best = 0, th = 128;
    for (let t = 0; t < 256; t++) {
      wB += hist[t]; if (!wB) continue;
      const wF = g.length - wB; if (!wF) break;
      sumB += t * hist[t];
      const mB = sumB / wB, mF = (sum - sumB) / wF, v = wB * wF * (mB - mF) ** 2;
      if (v > best) { best = v; th = t; }
    }
    return th;
  }

  // ---------------------------------------------------------------- ô định vị
  function components(bin, w, h, minArea, maxArea) {
    const label = new Int32Array(w * h);
    const stack = new Int32Array(w * h);
    const comps = [];
    let next = 1;
    for (let start = 0; start < bin.length; start++) {
      if (!bin[start] || label[start]) continue;
      let sp = 0; stack[sp++] = start; label[start] = next;
      let area = 0, sx = 0, sy = 0, sxx = 0, syy = 0, sxy = 0, minx = w, maxx = 0, miny = h, maxy = 0;
      while (sp) {
        const p = stack[--sp], x = p % w, y = (p - x) / w;
        area++; sx += x; sy += y; sxx += x * x; syy += y * y; sxy += x * y;
        if (x < minx) minx = x; if (x > maxx) maxx = x; if (y < miny) miny = y; if (y > maxy) maxy = y;
        if (x > 0 && bin[p - 1] && !label[p - 1]) { label[p - 1] = next; stack[sp++] = p - 1; }
        if (x < w - 1 && bin[p + 1] && !label[p + 1]) { label[p + 1] = next; stack[sp++] = p + 1; }
        if (y > 0 && bin[p - w] && !label[p - w]) { label[p - w] = next; stack[sp++] = p - w; }
        if (y < h - 1 && bin[p + w] && !label[p + w]) { label[p + w] = next; stack[sp++] = p + w; }
      }
      next++;
      if (area < minArea || area > maxArea) continue;
      const cx = sx / area, cy = sy / area;
      const mu20 = sxx / area - cx * cx, mu02 = syy / area - cy * cy, mu11 = sxy / area - cx * cy;
      comps.push({ area, cx, cy, minx, maxx, miny, maxy, mu20, mu02, mu11 });
    }
    return comps;
  }

  function findMarkers(img, I) {
    const { g, w, h } = img;
    const total = w * h, minA = total * 0.00006, maxA = total * 0.02;
    const half = Math.max(15, Math.round(Math.min(w, h) / 24));
    const otsuT = otsu(g);
    const binA = new Uint8Array(total), binO = new Uint8Array(total);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const i = y * w + x;
        const b = boxSum(I, w, h, x - half, y - half, x + half + 1, y + half + 1);
        binA[i] = g[i] <= b.s / b.n - 15 ? 1 : 0;
        binO[i] = g[i] <= otsuT ? 1 : 0;
      }
    }
    let cands = [];
    for (const bin of [binO, binA]) {
      for (const c of components(bin, w, h, minA, maxA)) {
        const bw = c.maxx - c.minx + 1, bh = c.maxy - c.miny + 1;
        const ar = bw / bh;
        if (ar < 0.55 || ar > 1.8) continue;
        if (c.area / (bw * bh) < 0.48) continue;
        // hình vuông/tròn đặc: tổng moment bậc 2 chuẩn hóa ≈ 1/6, đẳng hướng
        const m = (c.mu20 + c.mu02) / c.area;
        if (m < 0.150 || m > 0.20) continue;
        const tr = c.mu20 + c.mu02, det = c.mu20 * c.mu02 - c.mu11 * c.mu11;
        const disc = Math.sqrt(Math.max(0, tr * tr / 4 - det));
        if ((tr / 2 + disc) / Math.max(1e-6, tr / 2 - disc) > 1.6) continue;
        // tối hơn hẳn nền xung quanh
        const qx = bw / 4, qy = bh / 4, pad = Math.max(4, Math.round(Math.max(bw, bh) * 0.6));
        const inner = boxSum(I, w, h, Math.round(c.minx + qx), Math.round(c.miny + qy), Math.round(c.maxx - qx + 1), Math.round(c.maxy - qy + 1));
        const outer = boxSum(I, w, h, c.minx - pad, c.miny - pad, c.maxx + pad + 1, c.maxy + pad + 1);
        const box = boxSum(I, w, h, c.minx, c.miny, c.maxx + 1, c.maxy + 1);
        if (!inner.n || outer.n <= box.n) continue;
        const ring = (outer.s - box.s) / (outer.n - box.n);
        if (inner.s / inner.n > 0.55 * ring) continue;
        cands.push(c);
      }
      if (cands.length >= 4) break;
    }
    const uniq = [];
    cands.sort((a, b) => b.area - a.area);
    for (const c of cands) if (uniq.every(u => (u.cx - c.cx) ** 2 + (u.cy - c.cy) ** 2 > 25)) uniq.push(c);
    if (uniq.length < 4) throw new OMRError("Không tìm thấy đủ 4 ô vuông định vị. Hãy chụp trọn cả tờ phiếu, đủ sáng, không bị che.");
    let big = uniq.filter(c => c.area >= 0.45 * uniq[0].area);
    if (big.length < 4) big = uniq.slice(0, 4);
    const corners = [[0, 0], [w, 0], [w, h], [0, h]], chosen = [];
    for (const [x0, y0] of corners) {
      let best = null, bd = Infinity;
      for (const c of big) {
        if (chosen.includes(c)) continue;
        const d = (c.cx - x0) ** 2 + (c.cy - y0) ** 2;
        if (d < bd) { bd = d; best = c; }
      }
      chosen.push(best);
    }
    const pts = chosen.map(c => [c.cx, c.cy]);
    let area = 0;
    for (let i = 0; i < 4; i++) { const [x1, y1] = pts[i], [x2, y2] = pts[(i + 1) % 4]; area += x1 * y2 - x2 * y1; }
    if (Math.abs(area) / 2 < total * 0.08) throw new OMRError("Phiếu quá nhỏ trong ảnh hoặc nhận nhầm ô định vị. Hãy chụp gần hơn.");
    return pts;
  }

  // ---------------------------------------------------------------- homography
  function solve(A, b) {
    const n = b.length;
    for (let i = 0; i < n; i++) {
      let p = i;
      for (let r = i + 1; r < n; r++) if (Math.abs(A[r][i]) > Math.abs(A[p][i])) p = r;
      [A[i], A[p]] = [A[p], A[i]]; [b[i], b[p]] = [b[p], b[i]];
      for (let r = i + 1; r < n; r++) {
        const f = A[r][i] / A[i][i];
        for (let c = i; c < n; c++) A[r][c] -= f * A[i][c];
        b[r] -= f * b[i];
      }
    }
    const x = new Array(n);
    for (let i = n - 1; i >= 0; i--) {
      let s = b[i];
      for (let c = i + 1; c < n; c++) s -= A[i][c] * x[c];
      x[i] = s / A[i][i];
    }
    return x;
  }
  function homography(src, dst) { // src (mm) -> dst (px)
    const A = [], b = [];
    for (let i = 0; i < 4; i++) {
      const [x, y] = src[i], [u, v] = dst[i];
      A.push([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.push(u);
      A.push([0, 0, 0, x, y, 1, -v * x, -v * y]); b.push(v);
    }
    const hh = solve(A, b);
    return (x, y) => {
      const d = hh[6] * x + hh[7] * y + 1;
      return [(hh[0] * x + hh[1] * y + hh[2]) / d, (hh[3] * x + hh[4] * y + hh[5]) / d];
    };
  }

  // ---------------------------------------------------------------- đo độ tô
  function makeSampler(img, I, map, pxPerMm) {
    const { g, w, h } = img;
    const half = Math.max(6, Math.round(3 * pxPerMm));
    const cache = new Map();
    function bg(x, y) {
      const key = ((y / 4) | 0) * 100000 + ((x / 4) | 0);
      let v = cache.get(key);
      if (v === undefined) {
        const b = boxSum(I, w, h, x - half, y - half, x + half + 1, y + half + 1);
        v = b.n ? b.s / b.n : 255; cache.set(key, v);
      }
      return v;
    }
    function dark(xm, ym) {
      const [x, y] = map(xm, ym);
      const xi = Math.round(x), yi = Math.round(y);
      if (xi < 0 || yi < 0 || xi >= w || yi >= h) return 0;
      return g[yi * w + xi] < DARK_RATIO * bg(xi, yi) ? 1 : 0;
    }
    function circle(xm, ym, r) {
      let n = 0, k = 0;
      const step = Math.max(0.12, 0.6 / pxPerMm);
      for (let dy = -r; dy <= r; dy += step) for (let dx = -r; dx <= r; dx += step) {
        if (dx * dx + dy * dy > r * r) continue;
        n++; k += dark(xm + dx, ym + dy);
      }
      return n ? k / n : 0;
    }
    function square(xm, ym, hs) {
      let n = 0, k = 0;
      for (let dy = -hs; dy <= hs; dy += 0.25) for (let dx = -hs; dx <= hs; dx += 0.25) { n++; k += dark(xm + dx, ym + dy); }
      return k / n;
    }
    return { circle, square };
  }

  function choose(vals) {
    const m = Math.max(...vals);
    if (m < FILL_MIN) return [];
    const t = Math.max(FILL_MIN, FILL_REL * m);
    return vals.map((v, i) => (v >= t ? i : -1)).filter(i => i >= 0);
  }

  // ---------------------------------------------------------------- đọc phiếu
  function read(canvas) {
    const C = K();
    const lay = { page: C.PAGE, markers: C.MARKERS, orient: C.ORIENT, orientSize: C.ORIENT_SIZE, R: C.R };
    const img = toGray(canvas);
    const I = integral(img);
    const pts = findMarkers(img, I);
    const [PW, PH] = lay.page;
    const pxPerMm = Math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]) / 186;
    let best = null, bestScore = -1e9;
    for (let k = 0; k < 4; k++) {
      const src = [0, 1, 2, 3].map(i => lay.markers[(i + k) % 4]);
      // ảnh góc i (TL,TR,BR,BL theo ảnh) ứng với marker (i+k) của phiếu
      const map = homography(src, pts);
      const S = makeSampler(img, I, map, pxPerMm);
      const [ox, oy] = lay.orient, hs = lay.orientSize / 2 * 0.7;
      const sc = S.square(ox, oy, hs) - S.square(PW - ox, PH - oy, hs) - S.square(oy, PH - ox, hs) - S.square(PW - oy, ox, hs);
      if (sc > bestScore) { bestScore = sc; best = { map, S }; }
    }
    if (bestScore < 0.4) throw new OMRError("Không xác định được chiều của phiếu (ô vuông nhỏ cạnh góc trên-trái bị mờ/che).");
    const { map, S } = best;
    // mẫu phiếu: đọc dải mã ở mép dưới (phiếu cũ không có dải mã → mẫu chung 40-8-6)
    const bits = LY().layout().code.map(([x, y]) => (S.square(x, y, C.CODE_SIZE / 2 * 0.7) > 0.5 ? 1 : 0));
    let dims;
    try { dims = LY().decodeBits(bits) || [40, 8, 6, 6, 3]; }
    catch (e) { throw new OMRError("Không đọc được mã mẫu phiếu (dải ô vuông nhỏ ở mép dưới bị che hoặc mờ)."); }
    Object.assign(lay, LY().layout(...dims));
    const rIn = lay.R * 0.62;
    const f = ([x, y]) => S.circle(x, y, rIn);
    const digits = cols => cols.map(col => { const ch = choose(col.map(f)); return ch.length === 1 ? String(ch[0]) : ch.length ? "*" : "?"; }).join("");
    const res = { sbd: digits(lay.sbd), made: digits(lay.made), p1: [], p2: [], p3: [], sheet: dims };
    for (const q of lay.p1) { const ch = choose(q.map(f)); res.p1.push(!ch.length ? "" : ch.length === 1 ? "ABCD"[ch[0]] : "X"); }
    for (const q of lay.p2) res.p2.push(q.map(pair => { const ch = choose(pair.map(f)); return !ch.length ? "" : ch.length === 1 ? "ĐS"[ch[0]] : "X"; }));
    for (const q of lay.p3) {
      let s = "", bad = false;
      for (const col of q) {
        const ch = choose(col.map(([, x, y]) => f([x, y])));
        if (ch.length > 1) bad = true; else if (ch.length) s += col[ch[0]][0];
      }
      res.p3.push(bad ? "X" : s);
    }
    return { result: res, map, pxPerMm, canvas, layout: lay };
  }

  // ---------------------------------------------------------------- tính điểm (giống grading.py)
  const num = s => { const v = parseFloat(String(s).replace(",", ".")); return isNaN(v) || !/^-?[0-9]*[.,]?[0-9]+$/.test(String(s)) ? null : v; };
  function shortEqual(got, want) {
    if (!got || got === "X" || !want) return false;
    const g = got.replace(".", ","), w = String(want).replace(".", ",");
    if (g === w) return true;
    const a = num(g), b = num(w);
    return a !== null && b !== null && Math.abs(a - b) < 1e-9;
  }
  /** subj: {mcq_point, short_point, tf_points:[1 ý,2 ý,3 ý,4 ý]} – mặc định theo quy chế 2025. */
  function score(ans, key, subj) {
    const tfp = subj.tf_points || [0.1, 0.25, 0.5, 1];
    const TF = c => (c ? tfp[c - 1] : 0);
    const p1_ok = key.mcq.map((a, i) => ans.p1[i] === a);
    const p2_counts = key.tf.map((s, i) => [...s].filter((ch, j) => (ans.p2[i] || [])[j] === ch).length);
    const p3_ok = key.short.map((a, i) => shortEqual(ans.p3[i] || "", a));
    const r2 = x => Math.round(x * 100) / 100;
    const s1 = p1_ok.filter(Boolean).length * subj.mcq_point;
    const s2 = p2_counts.reduce((s, c) => s + TF(c), 0);
    const s3 = p3_ok.filter(Boolean).length * subj.short_point;
    return { p1_ok, p2_counts, p3_ok, score_p1: r2(s1), score_p2: r2(s2), score_p3: r2(s3), total: r2(s1 + s2 + s3),
             n_p1_correct: p1_ok.filter(Boolean).length, n_p3_correct: p3_ok.filter(Boolean).length };
  }

  // ---------------------------------------------------------------- vẽ kết quả
  function annotate(out, key, detail) {
    const { canvas, map, pxPerMm } = out, res = out.result, lay = out.layout;
    const c = document.createElement("canvas");
    c.width = canvas.width; c.height = canvas.height;
    const ctx = c.getContext("2d");
    ctx.drawImage(canvas, 0, 0);
    const r = lay.R * pxPerMm + 3;
    const circ = ([x, y], color, wdt) => {
      const [u, v] = map(x, y);
      ctx.beginPath(); ctx.arc(u, v, r, 0, 2 * Math.PI); ctx.strokeStyle = color; ctx.lineWidth = wdt || 3; ctx.stroke();
    };
    const G = "#1aa83a", RD = "#e02424", B = "#1f6fe0";
    if (key) {
      key.mcq.forEach((a, i) => {
        if (!a || i >= lay.p1.length) return;
        const got = res.p1[i], ci = "ABCD".indexOf(a);
        if (got === a) circ(lay.p1[i][ci], G);
        else { circ(lay.p1[i][ci], B, 2); if ("ABCD".includes(got) && got) circ(lay.p1[i]["ABCD".indexOf(got)], RD); }
      });
      key.tf.forEach((s, i) => [...s].forEach((ch, k) => {
        const want = ch === "Đ" ? 0 : 1, got = res.p2[i][k];
        if (got === ch) circ(lay.p2[i][k][want], G);
        else { circ(lay.p2[i][k][want], B, 2); if (got === "Đ" || got === "S") circ(lay.p2[i][k][got === "Đ" ? 0 : 1], RD); }
      }));
      key.short.forEach((a, i) => {
        if (i >= lay.p3.length) return;
        const ok = detail && detail.p3_ok[i];
        const [x0, y0, x1, y1] = lay.p3box[i];
        const quad = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]].map(([x, y]) => map(x, y));
        ctx.beginPath(); quad.forEach(([u, v], j) => (j ? ctx.lineTo(u, v) : ctx.moveTo(u, v))); ctx.closePath();
        ctx.strokeStyle = ok ? G : RD; ctx.lineWidth = 3; ctx.stroke();
      });
    }
    return c;
  }

  global.SSOMR = { loadImage, read, score, annotate, shortEqual, OMRError };
})(window);

/* SmartShuffle – bố cục phiếu trả lời (bản JavaScript của smartshuffle/sheet.py).
 * Dùng cho: ứng dụng chấm bài (nhận dạng) và trang web (xem trước mẫu phiếu).
 * Kiểm thử tests/test_layout_js.py bảo đảm kết quả trùng khớp bản Python. */
(function (global) {
  "use strict";
  const C = {
    PAGE: [210, 297], MARKER: 8, MARKERS: [[12, 12], [198, 12], [198, 285], [12, 285]],
    ORIENT: [25, 12], ORIENT_SIZE: 5, R: 1.9, MAX_N: [40, 8, 6],
    SBD_DIGITS: 6, MADE_DIGITS: 3, ID_TOP: 37, ID_STEP: 4.8, SBD_X0: 122, MADE_X0: 168, ID_DX: 5.6,
    P1_STEP: 5, P1_COLX: [16, 64, 112, 160], P1_COLW: 48, P1_BX: 12, P1_BDX: 7.5,
    P2_STEP: 5, P2_W: 23, P2_X0: 15,
    P3_STEP: 4.6, P3_W: 30.5, P3_X0: 15, P3_BX: 7, P3_BDX: 5.8, P3_COLS: 4,
    P3_ROWS: ["-", ",", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"],
    SECTION_Y0: 86, ID_LEFT: 120, ID_GAP: 4, CODE_N: 18, CODE_X0: 52, CODE_DX: 6, CODE_Y: 285, CODE_SIZE: 3.6,
  };

  function clampDims(n1, n2, n3) {
    const d = [n1, n2, n3].map((v, i) => Math.max(0, Math.min(parseInt(v, 10) || 0, C.MAX_N[i])));
    if (!d.some(Boolean)) throw new Error("Phiếu phải có ít nhất một phần.");
    return d;
  }
  const clampIds = (sbd, made) => [(+sbd || 6) >= 8 ? 8 : 6, (+made || 3) >= 4 ? 4 : 3];
  const bitsOf = (v, n) => Array.from({ length: n }, (_, i) => (v >> (n - 1 - i)) & 1);
  function codeBits(n1, n2, n3, sbd = 6, made = 3) {
    const data = [...bitsOf(n1, 6), ...bitsOf(n2, 4), ...bitsOf(n3, 3), sbd === 8 ? 1 : 0, made === 4 ? 1 : 0];
    return [1, ...data, data.reduce((a, b) => a + b, 0) % 2, 1];
  }
  /** [n1,n2,n3,sbd,made]; null = phiếu cũ (không có dải mã); ném lỗi nếu mã hỏng. */
  function decodeBits(bits) {
    if (!bits.some(Boolean)) return null;
    const data = bits.slice(1, 16);
    if (bits[0] !== 1 || bits[17] !== 1 || bits[16] !== data.reduce((a, b) => a + b, 0) % 2) throw new Error("bad code");
    const num = a => a.reduce((v, b) => v * 2 + b, 0);
    const d = [num(data.slice(0, 6)), num(data.slice(6, 10)), num(data.slice(10, 13))];
    if (d.some((v, i) => v > C.MAX_N[i]) || !d.some(Boolean)) throw new Error("bad code");
    return [...d, data[13] ? 8 : 6, data[14] ? 4 : 3];
  }

  const cache = {};
  function layout(n1 = 40, n2 = 8, n3 = 6, sbd = 6, made = 3) {
    [n1, n2, n3] = clampDims(n1, n2, n3);
    [sbd, made] = clampIds(sbd, made);
    const ck = [n1, n2, n3, sbd, made].join("-");
    if (cache[ck]) return cache[ck];
    const L = { dims: [n1, n2, n3], ids: [sbd, made], sec: {}, p1: [], p2: [], p3: [], p3box: [] };
    let sx = C.SBD_X0, mx = C.MADE_X0;
    if (sbd !== 6 || made !== 3) { sx = C.ID_LEFT + C.ID_DX / 2; mx = C.ID_LEFT + sbd * C.ID_DX + C.ID_GAP + C.ID_DX / 2; }
    L.idx = [sx, mx];
    L.sbd = Array.from({ length: sbd }, (_, c) => Array.from({ length: 10 }, (_, d) => [sx + c * C.ID_DX, C.ID_TOP + d * C.ID_STEP]));
    L.made = Array.from({ length: made }, (_, c) => Array.from({ length: 10 }, (_, d) => [mx + c * C.ID_DX, C.ID_TOP + d * C.ID_STEP]));
    let y = C.SECTION_Y0;
    if (n1) {
      const cols = Math.min(4, Math.ceil(n1 / 10)), rows = Math.ceil(n1 / cols);
      const off = (4 - cols) * C.P1_COLW / 2;
      const colx = Array.from({ length: cols }, (_, i) => C.P1_COLX[i] + off);
      const top = y + 13, h = 7 + (rows - 1) * C.P1_STEP + 4;
      for (let q = 0; q < n1; q++) {
        const col = Math.floor(q / rows), row = q % rows;
        L.p1.push([0, 1, 2, 3].map(k => [colx[col] + C.P1_BX + k * C.P1_BDX, top + row * C.P1_STEP]));
      }
      L.sec.p1 = { y0: y, box: [14, y + 6, 184, h], cols: colx, rows, top };
      y = y + 6 + h + 1;
    }
    if (n2) {
      const x00 = C.P2_X0 + (C.MAX_N[1] - n2) * C.P2_W / 2, top = y + 18;
      for (let q = 0; q < n2; q++) {
        const x0 = x00 + q * C.P2_W;
        L.p2.push([0, 1, 2, 3].map(r => [[x0 + 10, top + r * C.P2_STEP], [x0 + 17, top + r * C.P2_STEP]]));
      }
      L.sec.p2 = { y0: y, box: [14, y + 6, 184, 31], x0: x00, top };
      y = y + 37 + 3;
    }
    if (n3) {
      const x00 = C.P3_X0 + (C.MAX_N[2] - n3) * C.P3_W / 2, top = y + 22;
      for (let q = 0; q < n3; q++) {
        const x0 = x00 + q * C.P3_W, cols = [];
        for (let c = 0; c < C.P3_COLS; c++) {
          const cx = x0 + C.P3_BX + c * C.P3_BDX, opts = [];
          C.P3_ROWS.forEach((sym, ri) => {
            if (sym === "-" && c !== 0) return;
            if (sym === "," && c !== 1 && c !== 2) return;
            opts.push([sym, cx, top + ri * C.P3_STEP]);
          });
          cols.push(opts);
        }
        L.p3.push(cols);
        L.p3box.push([x0 + 1, y + 7, x0 + C.P3_W - 1, y + 76]);
      }
      L.sec.p3 = { y0: y, box: [14, y + 6, 184, 71], x0: x00, top };
    }
    L.code = Array.from({ length: C.CODE_N }, (_, i) => [C.CODE_X0 + i * C.CODE_DX, C.CODE_Y]);
    L.bits = codeBits(n1, n2, n3, sbd, made);
    return (cache[ck] = L);
  }

  /** Ảnh xem trước mẫu phiếu (SVG) – dùng trên web và trong ứng dụng. */
  function previewSVG(n1, n2, n3, opts = {}) {
    const L = layout(n1, n2, n3, opts.sbd, opts.made), o = [];
    const rect = (x, y, w, h, extra = "") => o.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" ${extra}/>`);
    const circ = ([x, y]) => o.push(`<circle cx="${x}" cy="${y}" r="${C.R}"/>`);
    const txt = (x, y, s, size = 3, extra = "") => o.push(`<text x="${x}" y="${y}" font-size="${size}" ${extra}>${s}</text>`);
    o.push(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 210 297" class="${opts.cls || ""}"><rect width="210" height="297" fill="#fff"/>`);
    o.push(`<g fill="#111">`);
    C.MARKERS.forEach(([x, y]) => rect(x - 4, y - 4, 8, 8));
    rect(C.ORIENT[0] - 2.5, C.ORIENT[1] - 2.5, 5, 5);
    L.code.forEach(([x, y], i) => L.bits[i] && rect(x - 1.8, y - 1.8, 3.6, 3.6));
    txt(105, 15.5, "PHIẾU TRẢ LỜI TRẮC NGHIỆM", 5, 'text-anchor="middle" font-weight="700"');
    o.push(`</g><g fill="none" stroke="#9aa3b2" stroke-width=".35">`);
    rect(15, 24, 100, 58);
    for (let i = 0; i < 7; i++) o.push(`<line x1="18" y1="${31.2 + i * 7.5}" x2="112" y2="${31.2 + i * 7.5}" stroke-dasharray="1 1.4"/>`);
    rect(L.idx[0] - 2.8, 24, L.ids[0] * C.ID_DX, 59.5); rect(L.idx[1] - 2.8, 24, L.ids[1] * C.ID_DX, 59.5);
    const sec = L.sec;
    ["p1", "p2", "p3"].forEach(k => sec[k] && rect(...sec[k].box, 'stroke="#1f5fad" stroke-width=".6" rx="1"'));
    o.push(`</g><g fill="none" stroke="#5b6475" stroke-width=".3">`);
    L.sbd.flat().forEach(circ); L.made.flat().forEach(circ);
    L.p1.flat().forEach(circ); L.p2.flat(2).forEach(circ);
    L.p3.forEach(q => q.forEach(col => col.forEach(([, x, y]) => circ([x, y]))));
    o.push(`</g><g fill="#1f5fad" font-weight="700">`);
    if (sec.p1) txt(15, sec.p1.y0 + 3.5, "PHẦN I", 3.6);
    if (sec.p2) txt(15, sec.p2.y0 + 3.5, "PHẦN II", 3.6);
    if (sec.p3) txt(15, sec.p3.y0 + 3.5, "PHẦN III", 3.6);
    o.push(`</g></svg>`);
    return o.join("");
  }

  global.SSLayout = { C, layout, codeBits, decodeBits, clampDims, clampIds, previewSVG };
})(typeof window !== "undefined" ? window : globalThis);

/* SmartShuffle – bộ biểu tượng nét (24×24) dùng chung cho web và ứng dụng chấm bài. */
(function (global) {
  "use strict";
  const P = {
    home: '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
    shuffle: '<path d="M3 6h4l10 12h4"/><path d="M3 18h4l3-3.6"/><path d="M14 9.6 17 6h4"/><path d="M18 3l3 3-3 3"/><path d="M18 15l3 3-3 3"/>',
    folder: '<path d="M3 6.5A1.5 1.5 0 0 1 4.5 5H9l2 2.5h8.5A1.5 1.5 0 0 1 21 9v9.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5z"/>',
    sheet: '<rect x="4.5" y="2.5" width="15" height="19" rx="2"/><circle cx="9" cy="8" r="1.3"/><circle cx="13" cy="8" r="1.3"/><circle cx="9" cy="12.5" r="1.3"/><circle cx="13" cy="12.5" r="1.3"/><path d="M8 17h8"/>',
    camera: '<rect x="3" y="7" width="18" height="13" rx="2.5"/><path d="M8.5 7l1.8-3h3.4l1.8 3"/><circle cx="12" cy="13.5" r="3.6"/>',
    phone: '<rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M10.5 18h3"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.2a2.5 2.5 0 1 1 3.4 2.3c-.6.3-1 .8-1 1.5v.5"/><path d="M12 16.8v.2"/>',
    chart: '<path d="M4 20V11"/><path d="M10 20V5"/><path d="M16 20v-6"/><path d="M21 20H3"/>',
    printer: '<path d="M7 9V3h10v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M7 14h10v7H7z"/>',
    download: '<path d="M12 3v12"/><path d="M7 10.5l5 5 5-5"/><path d="M4 20.5h16"/>',
    upload: '<path d="M12 21V9"/><path d="M7 13.5l5-5 5 5"/><path d="M4 3.5h16"/>',
    file: '<path d="M6 2.5h8.5L19 7v14.5H6z"/><path d="M14 2.5V7.5h5"/><path d="M9 12.5h7M9 16h7"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    check: '<path d="M4 12.5l5 5L20 6.5"/>',
    sliders: '<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
    key: '<circle cx="7.5" cy="15.5" r="4"/><path d="M10.5 12.5 20 3"/><path d="M16 7l3 3"/><path d="M13.5 9.5l2 2"/>',
    list: '<path d="M9 6h12M9 12h12M9 18h12"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
    logout: '<path d="M10 21H5.5A1.5 1.5 0 0 1 4 19.5v-15A1.5 1.5 0 0 1 5.5 3H10"/><path d="M16 17l5-5-5-5"/><path d="M21 12H10"/>',
    send: '<path d="M21 3 10.5 13.5"/><path d="M21 3l-6.5 18-4-7.5L3 9.5z"/>',
    back: '<path d="M15 18l-6-6 6-6"/>',
    table: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M3 15h18M9 4v16"/>',
    edit: '<path d="M4 20h4L19.5 8.5a2.1 2.1 0 0 0-3-3L5 17z"/><path d="M14.5 6.5l3 3"/>',
    trash: '<path d="M4 7h16"/><path d="M9.5 7V4h5v3"/><path d="M6 7l1 13.5h10L18 7"/>',
    sync: '<path d="M20.5 12a8.5 8.5 0 0 1-15 5.5"/><path d="M3.5 12a8.5 8.5 0 0 1 15-5.5"/><path d="M19 3v4h-4"/><path d="M5 21v-4h4"/>',
    image: '<rect x="3" y="4" width="18" height="16" rx="2.5"/><circle cx="9" cy="10" r="2"/><path d="M21 16.5l-5.5-5.5L6 20"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    star: '<path d="M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.8L12 16.8l-5.2 2.8 1-5.8L3.5 9.7l5.9-.8z"/>',
    zap: '<path d="M13 2.5 4.5 13.5H12l-1 8 8.5-11H12z"/>',
    shield: '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    wifi: '<path d="M2.5 9a14 14 0 0 1 19 0"/><path d="M5.5 12.5a9.5 9.5 0 0 1 13 0"/><path d="M8.7 16a5 5 0 0 1 6.6 0"/><path d="M12 19.5v.1"/>',
    x: '<path d="M6 6l12 12M18 6 6 18"/>',
  };
  function icon(name, size) {
    const s = size || 20;
    return `<svg class="ic" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[name] || ""}</svg>`;
  }
  /** Thay mọi phần tử <i data-ic="tên"> bằng biểu tượng tương ứng. */
  function hydrate(root) {
    (root || document).querySelectorAll("i[data-ic]").forEach(el => { el.outerHTML = icon(el.dataset.ic, +el.dataset.size || undefined); });
  }
  // Màu & nhãn ngắn của từng môn (dùng cho thẻ môn học)
  const SUBJECT_STYLE = {
    toan: ["#2563eb", "∑"], vatli: ["#7c3aed", "Lí"], hoahoc: ["#db2777", "Hóa"], sinhhoc: ["#16a34a", "Sinh"],
    lichsu: ["#b45309", "Sử"], diali: ["#0d9488", "Địa"], gdktpl: ["#4f46e5", "PL"], tinhoc: ["#0891b2", "Tin"],
    congnghe_cn: ["#ea580c", "CN"], congnghe_nn: ["#65a30d", "NN"], tienganh: ["#dc2626", "EN"], custom: ["#475569", "+"],
  };
  global.SSIcons = { icon, hydrate, SUBJECT_STYLE };
})(window);

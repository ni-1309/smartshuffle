// Sao chép ứng dụng web ../mobile vào www/ (bỏ service worker – không cần trong APK).
import { cpSync, rmSync, existsSync } from "node:fs";
const src = new URL("../../mobile/", import.meta.url), dst = new URL("../www/", import.meta.url);
if (existsSync(dst)) rmSync(dst, { recursive: true });
cpSync(src, dst, { recursive: true, filter: p => !p.endsWith("sw.js") });
console.log("Đã chép mobile/ -> www/");

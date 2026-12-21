// Thêm quyền camera và biểu tượng ứng dụng vào dự án Android do Capacitor sinh ra.
import { readFileSync, writeFileSync, copyFileSync, readdirSync, existsSync } from "node:fs";
const man = new URL("../android/app/src/main/AndroidManifest.xml", import.meta.url);
let xml = readFileSync(man, "utf8");
for (const perm of ["android.permission.CAMERA"]) {
  if (!xml.includes(perm)) xml = xml.replace("</manifest>", `    <uses-permission android:name="${perm}" />\n</manifest>`);
}
if (!xml.includes("android.hardware.camera")) xml = xml.replace("</manifest>", `    <uses-feature android:name="android.hardware.camera" android:required="false" />\n</manifest>`);
writeFileSync(man, xml);
// biểu tượng: dùng icon-192 cho mọi mật độ (Android tự co giãn)
const res = new URL("../android/app/src/main/res/", import.meta.url);
const icon = new URL("../../mobile/icons/icon-192.png", import.meta.url);
for (const d of readdirSync(res)) {
  if (!d.startsWith("mipmap-") || d.includes("anydpi")) continue;
  for (const f of ["ic_launcher.png", "ic_launcher_round.png", "ic_launcher_foreground.png"]) {
    const p = new URL(`${d}/${f}`, res);
    if (existsSync(p)) copyFileSync(icon, p);
  }
}
// bỏ icon adaptive mặc định để dùng icon PNG ở trên
for (const f of ["ic_launcher.xml", "ic_launcher_round.xml"]) {
  const p = new URL(`mipmap-anydpi-v26/${f}`, res);
  if (existsSync(p)) writeFileSync(p, readFileSync(p, "utf8").replace(/<foreground[^>]*\/>/, '<foreground android:drawable="@mipmap/ic_launcher_foreground"/>'));
}
console.log("Đã thêm quyền camera và biểu tượng.");

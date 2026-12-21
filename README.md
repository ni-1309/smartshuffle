# SmartShuffle – Hệ thống xáo đề thông minh

**SmartShuffle** (*Smart* = thông minh, *Shuffle* = xáo/trộn) gồm ba chức năng:

1. **Xáo đề trắc nghiệm** các môn THPT theo cấu trúc đề tốt nghiệp từ năm 2025 (Chương trình GDPT 2018):
   Phần I (nhiều lựa chọn), Phần II (Đúng/Sai), Phần III (trả lời ngắn).
2. **Xuất đề ra file Word** đúng định dạng đề thi: phần đầu ghi Sở/Trường/Kỳ thi, ô mã đề, lời dẫn từng phần, đánh số câu lại từ 1 ở mỗi phần, dòng “HẾT”, chân trang “Mã đề … – Trang x/y”.
   Giữ nguyên công thức (Equation), hình ảnh, bảng và định dạng chữ của đề gốc.
3. **Phiếu trả lời** khổ A4 (PDF) và **chấm bài bằng ảnh chụp điện thoại**: tự nắn phối cảnh, tự xoay ảnh, đọc số báo danh, mã đề và cả 3 phần, tính điểm theo quy chế, xuất Excel.

## Ba cách dùng

| | 🌐 Trang web (nhiều giáo viên) | 💻 Phần mềm máy tính (Windows) | 📱 Ứng dụng chấm bài “SS Chấm bài” |
|---|---|---|---|
| Dùng để | Tạo đề, xáo đề, **in đề (PDF)**, tải Word, tải phiếu, xem kết quả, xuất Excel | Như bản web, chạy **không cần Internet** trên một máy | Chụp phiếu và chấm **ngay trên điện thoại, không cần mạng**; gửi kết quả về tài khoản/máy tính |
| Cài đặt | Mở trang web, **đăng ký tài khoản** | `SmartShuffle-Setup.exe` (hoặc `SmartShuffle-Portable.zip`) | Android: `SmartShuffle-ChamBai.apk` · iPhone: mở bản web và “Thêm vào MH chính” |

Mục **⬇ Tải ứng dụng** (ngay trang chủ và trong tài khoản) có **mã QR**: giáo viên quét bằng camera điện thoại để tải APK hoặc mở ứng dụng chấm bài – cài trong vài giây.
Liên kết tải lấy từ bản phát hành mới nhất trên GitHub (`releases/latest/download/...`).

### Trang web
1. Đăng ký bằng email + mật khẩu (mỗi giáo viên có kho đề và kết quả riêng, người khác không xem được).
2. Tạo/xáo đề → tab **Bộ đề đã tạo**: tải Word, tải `.zip`, hoặc **In trực tiếp (PDF)** từng mã đề, đáp án, phiếu trả lời.
3. Tab **📱 Điện thoại**: quét mã QR bằng điện thoại để ghép nối ứng dụng chấm bài với tài khoản (hoặc nhập địa chỉ trang + **mã kết nối** 8 ký tự).
   Ứng dụng tải đáp án về, chấm offline, rồi bấm **Gửi kết quả lên** – điểm hiện trong tài khoản. Bấm “Đổi mã kết nối” nếu lộ mã.

### Phần mềm máy tính
1. Chạy `SmartShuffle-Setup.exe` và bấm Next (cần quyền quản trị để tạo quy tắc tường lửa cho điện thoại kết nối qua Wi-Fi).
2. Mở **SmartShuffle** từ biểu tượng trên Desktop. Giao diện mở trong trình duyệt (`http://127.0.0.1:8765`); bấm **⏻ Thoát** để tắt.
3. Dữ liệu lưu trong `%LOCALAPPDATA%\SmartShuffle\data`, vẫn giữ lại khi gỡ cài đặt. Bản máy tính không cần đăng nhập; điện thoại kết nối bằng mã PIN 6 số, cùng Wi-Fi.
4. Nút “In trực tiếp (PDF)” cần LibreOffice trên máy; nếu không có, mở file Word rồi in.

### Ứng dụng điện thoại
- **Khuyên dùng – cài từ trang web (Android & iPhone):** quét QR “App chấm bài – cài từ trang web” → chọn **Cài ứng dụng** (Android) hoặc **Chia sẻ → Thêm vào MH chính** (iPhone).
  Không tải file, không cần cho phép nguồn lạ, tự cập nhật, chấm được khi không có mạng. Độ tin cậy dựa vào tên miền của trường (nên dùng HTTPS).
- **Google Play:** khi ứng dụng đã lên cửa hàng, đặt biến `SS_PLAY_URL` – trang web tự hiện nút và mã QR Google Play.
- **Cách khác – file APK:** dùng khi không cài được hai cách trên (Android sẽ hỏi cho phép nguồn lạ). Bản phát hành kèm `SHA256SUMS.txt` để đối chiếu.
- Sau khi cài, quét QR ở tab **📱 Điện thoại** để ghép nối với tài khoản.
- **Không có mạng:** vào “Bộ đề đã tạo” → “📱 File đáp án cho điện thoại”, gửi file sang điện thoại (Zalo, email…) rồi nhập ở tab **Bộ đề**.

## Đưa ứng dụng chấm bài lên Google Play

1. Đăng ký [Google Play Console](https://play.google.com/console) (phí 25 USD một lần). Tài khoản tổ chức (trường) cần số D-U-N-S;
   tài khoản cá nhân mới phải thử nghiệm kín với ít nhất 12 người trong 14 ngày trước khi phát hành công khai.
2. Tạo khóa ký **một lần duy nhất** và cất giữ cẩn thận (mất khóa thì không cập nhật được ứng dụng):
   ```bash
   keytool -genkeypair -keystore smartshuffle-release.jks -alias smartshuffle -keyalg RSA -keysize 4096 -validity 10000
   base64 -w0 smartshuffle-release.jks > keystore.b64      # Windows: certutil -encode smartshuffle-release.jks keystore.b64
   ```
3. Trên GitHub: **Settings → Secrets and variables → Actions → New repository secret**, thêm
   `ANDROID_KEYSTORE_BASE64` (nội dung file keystore.b64), `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` (`smartshuffle`), `ANDROID_KEY_PASSWORD`.
4. Từ lần dựng sau, workflow tạo APK đã ký chính thức và file **`SmartShuffle-ChamBai-*.aab`** – tải file .aab lên Play Console (mã ứng dụng `vn.smartshuffle.chambai`).
   Mỗi lần cập nhật lên Play cần tăng số phiên bản trong `mobile-android/package.json`.
5. Khi ứng dụng được duyệt, đặt `SS_PLAY_URL=https://play.google.com/store/apps/details?id=vn.smartshuffle.chambai` cho trang web.

## Đưa trang web lên mạng

Mã nguồn có sẵn `Dockerfile` (kèm LibreOffice để in PDF giữ công thức). Mỗi lần đẩy mã lên `main`, GitHub tự dựng image `ghcr.io/ni-1309/smartshuffle:latest`.

- **Máy chủ của trường / VPS:** sửa `SS_PUBLIC_URL` trong `docker-compose.yml` rồi chạy `docker compose up -d` (dữ liệu nằm trong `./data`). Đặt sau Nginx/Caddy có HTTPS (camera điện thoại chỉ hoạt động trên HTTPS hoặc mạng nội bộ).
- **Render.com:** New → Blueprint → chọn kho này (`render.yaml` đã tạo sẵn ổ đĩa lưu dữ liệu).
- **Không dùng Docker:** `pip install -r requirements.txt`, cài `libreoffice-writer libreoffice-math`, rồi
  `SMARTSHUFFLE_MODE=web uvicorn app:app --host 0.0.0.0 --port 8000 --proxy-headers`.

Biến môi trường:

| Biến | Ý nghĩa |
|---|---|
| `SMARTSHUFFLE_DATA` | Thư mục dữ liệu (tài khoản, đề, kết quả). Docker: `/data` |
| `SS_PUBLIC_URL` | Địa chỉ công khai, ví dụ `https://smartshuffle.truong.edu.vn` (dùng cho mã QR) |
| `SS_SECRET_KEY` | Khóa ký phiên đăng nhập (mặc định tự tạo trong `data/secret.key`) |
| `SS_REGISTRATION` | `open` (ai cũng đăng ký), `invite` (cần `SS_INVITE_CODE`), `closed` |
| `SS_PLAY_URL` | Liên kết Google Play của ứng dụng chấm bài (để trống thì không hiện) |
| `SS_APK_URL`, `SS_EXE_URL`, `SS_PORTABLE_URL` | Đổi liên kết tải ứng dụng (mặc định: bản phát hành mới nhất trên GitHub) |

### Chạy từ mã nguồn
```bash
pip install -r requirements.txt
python desktop.py                          # bản máy tính, cổng 8765, tự mở trình duyệt
uvicorn app:app --port 8000                # bản web nhiều giáo viên
```

## Dựng bộ cài

**Tự động (khuyên dùng):** đẩy mã lên GitHub; workflow `.github/workflows/build.yml` sẽ dựng trên máy Windows và Linux của GitHub:
- `SmartShuffle-Setup-*.exe` + bản Portable: dựng bằng PyInstaller + NSIS, sau đó **chạy thử chính file .exe** (xáo đề, chấm ảnh, xuất file).
- `SmartShuffle-ChamBai-*.apk`: dựng bằng Capacitor + Gradle.
- Docker image bản web: dựng, chạy thử (đăng ký, xáo đề, chấm, in PDF) rồi đẩy lên `ghcr.io`.

Tải các file ở tab **Actions** → lần chạy → **Artifacts**. Khi tạo tag `v*` (ví dụ `v1.2.0`), workflow tự tạo bản phát hành (Release) với tên file cố định `SmartShuffle-Setup.exe`, `SmartShuffle-Portable.zip`, `SmartShuffle-ChamBai.apk` – đây là các file mà mã QR trên trang web trỏ tới.

**Thủ công trên Windows:**
```bat
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm packaging\smartshuffle.spec
"C:\Program Files (x86)\NSIS\makensis.exe" /DVERSION=1.2.0 packaging\installer.nsi
```
**APK thủ công** (cần Node 24, JDK 21, Android SDK): `cd mobile-android && npm install && npm run android:init && cd android && gradlew assembleDebug`.

## Cách dùng

1. **Xáo đề**: chọn môn → tải file Word đề gốc → kiểm tra bảng nhận dạng (số câu, đáp án, cảnh báo) → nhập thông tin đề và số mã đề → bấm **Xáo đề & xuất file Word**.
   Bạn nhận được `TronDe.zip` gồm: `De_101.docx`, `De_101_DapAn_LoiGiai.docx`, …, `Bang_dap_an.docx`, `Bang_dap_an.xlsx` (kèm bảng đối chiếu với câu gốc) và `Phieu_tra_loi.pdf`.
2. **In phiếu trả lời** (tab ②): in đúng tỉ lệ 100%, không co giãn.
3. **Chấm bài** (tab ③): chọn bộ đề rồi chụp phiếu. Mã đề được đọc tự động trên phiếu. Trên ảnh kết quả, màu xanh lá là câu đúng, màu đỏ là câu sai, viền xanh dương chỉ đáp án đúng. Có thể xuất bảng điểm ra Excel.

## Cấu trúc đề & thang điểm (đã cài sẵn)

| Môn | Phần I | Phần II | Phần III | Thời gian |
|---|---|---|---|---|
| Toán | 12 câu × 0,25 | 4 câu | 6 câu × 0,5 | 90′ |
| Vật lí, Hóa học, Sinh học | 18 câu × 0,25 | 4 câu | 6 câu × 0,25 | 50′ |
| Lịch sử, Địa lí, GDKT&PL, Tin học, Công nghệ | 24 câu × 0,25 | 4 câu | – | 50′ |
| Tiếng Anh | 40 câu × 0,25 | – | – | 50′ |
| Tùy chỉnh | theo số câu trong file | | | |

Phần II: đúng 1 ý được 0,1đ; 2 ý 0,25đ; 3 ý 0,5đ; 4 ý 1đ.
Ngữ văn là môn tự luận nên không nằm trong phạm vi chấm trắc nghiệm.

## Quy ước soạn đề gốc (Word .docx)

```
PHẦN I. ...                (tiêu đề phần – không bắt buộc, hệ thống tự nhận ra loại câu)
Câu 1. Nội dung ...
A. ...   B. ...   C. ...   D. ...      (cùng dòng, cách nhau bằng Tab; hoặc mỗi phương án một dòng)
Lời giải: ...                          (tùy chọn – chỉ in trong bản có lời giải)

Câu 1. Cho hàm số ...                  (Phần II)
a) ...    b) ...    c) ...    d) ...   (ý đúng: gạch chân/tô đỏ “a)”, hoặc thêm dòng “Đáp án: ĐSĐS”)

Câu 1. Tính ...                        (Phần III)
Đáp án: -1,5                           (tối đa 4 ký tự: dấu −, dấu phẩy, chữ số)
```

- Đánh dấu đáp án Phần I bằng một trong các cách: gạch chân, tô đỏ hoặc tô nền chữ cái của phương án đúng; viết `*B.`; hoặc thêm dòng `Đáp án: B`.
- Nhóm câu dùng chung một đoạn văn: đặt giữa hai dòng `#NHÓM` và `#HẾT NHÓM`, đoạn văn viết ngay sau `#NHÓM`.
  Trong đoạn văn có thể dùng `{start}`, `{end}`, `{q1}`, `{q2}`…; hệ thống sẽ tự điền số câu tương ứng ở từng mã đề.
- Câu có phương án kiểu “Cả A và B”, “Tất cả đều đúng”, “All of the above” sẽ tự động **không bị đảo** phương án.

File mẫu nằm trong `samples/` (tạo lại bằng lệnh `python tools/make_sample_bank.py`).

## Tùy chọn xáo

- Đảo câu trong từng phần, đảo phương án A–D.
- **Cân bằng số đáp án A/B/C/D** trong mỗi mã đề.
- Đảo các ý a–d (Phần II).
- Rút ngẫu nhiên đúng số câu theo cấu trúc từ một ngân hàng lớn.
- Mã đề đánh số tuần tự hoặc ngẫu nhiên; kèm đề gốc (mã 000).
- Hạt giống ngẫu nhiên (seed) để tạo lại đúng bộ đề cũ.

## Cấu trúc mã nguồn

```
desktop.py                 Điểm vào ứng dụng máy tính (.exe)
app.py                     Web API (FastAPI); chế độ web (tài khoản) / máy tính (PIN)
static/index.html          Giao diện: trang chủ, đăng nhập, xáo đề, in, tải ứng dụng (QR)
Dockerfile, render.yaml    Triển khai bản web
mobile/                    Ứng dụng điện thoại (chấm offline bằng JavaScript: omr.js)
mobile-android/            Vỏ Capacitor để dựng APK Android
packaging/                 PyInstaller spec, bộ cài NSIS, biểu tượng
.github/workflows/         Dựng .exe và .apk tự động
smartshuffle/structure.py  Cấu trúc đề & thang điểm GDPT 2018
smartshuffle/ooxml.py      Tách/ghép đoạn văn Word ở mức run (giữ công thức, ảnh)
smartshuffle/parser.py     Đọc ngân hàng câu hỏi từ .docx
smartshuffle/shuffler.py   Thuật toán xáo đề
smartshuffle/writer.py     Xuất đề / đáp án ra .docx
smartshuffle/sheet.py      Bố cục & in phiếu trả lời (PDF)
smartshuffle/omr.py        Nhận dạng phiếu từ ảnh (OpenCV)
smartshuffle/grading.py    Tính điểm
smartshuffle/service.py    Kho riêng từng giáo viên, sinh file, in PDF, chấm bài, Excel
smartshuffle/accounts.py   Tài khoản giáo viên (SQLite, mật khẩu băm scrypt), phiên đăng nhập
tests/                     Kiểm thử (ảnh mô phỏng chụp nghiêng, đổ bóng, xoay)
tools/                     Tạo đề mẫu, sinh layout cho điện thoại, kiểm thử bản đóng gói
```

Chạy kiểm thử: `python -m pytest -q tests`

## Giới hạn hiện tại

- Công thức MathType (đối tượng OLE) vẫn được sao chép nguyên vẹn, nhưng nên dùng Equation của Word để hiển thị tốt nhất.
- Chỉ chấm được phiếu trả lời do SmartShuffle in ra (có 4 ô định vị); không chấm phiếu theo mẫu khác.
- Khi chưa thêm khóa ký vào GitHub Secrets, APK là bản “debug” (khóa thử nghiệm); xem mục Google Play ở trên.
- File .exe chưa được ký số, nên Windows SmartScreen có thể cảnh báo lần đầu (“More info” → “Run anyway”).
- Với bản máy tính, ứng dụng web trên iPhone cần cùng Wi-Fi với máy tính khi mở. Với trang web công khai thì không cần.
- Trang web chưa có chức năng “quên mật khẩu” qua email; quản trị viên có thể xóa tài khoản trong `data/smartshuffle.db`.

# SmartShuffle – Hệ thống xáo đề thông minh

**SmartShuffle** (*Smart* = thông minh, *Shuffle* = xáo/trộn) gồm ba chức năng:

1. **Xáo đề trắc nghiệm** các môn THPT theo cấu trúc đề tốt nghiệp từ năm 2025 (Chương trình GDPT 2018):
   Phần I (nhiều lựa chọn), Phần II (Đúng/Sai), Phần III (trả lời ngắn).
2. **Xuất đề ra file Word** đúng định dạng đề thi: phần đầu ghi Sở/Trường/Kỳ thi, ô mã đề, lời dẫn từng phần, đánh số câu lại từ 1 ở mỗi phần, dòng “HẾT”, chân trang “Mã đề … – Trang x/y”.
   Giữ nguyên công thức (Equation), hình ảnh, bảng và định dạng chữ của đề gốc.
3. **Phiếu trả lời** khổ A4 (PDF) và **chấm bài bằng ảnh chụp điện thoại**: tự nắn phối cảnh, tự xoay ảnh, đọc số báo danh, mã đề và cả 3 phần, tính điểm theo quy chế, xuất Excel.

## Mẫu đề & phiếu tô

Phiếu tô theo cấu trúc phiếu trả lời trắc nghiệm thi tốt nghiệp THPT (3 phần), chọn linh hoạt theo **hình thức kiểm tra**:

| Hình thức | SBD | Mã đề | Thông tin trên phiếu | Cấu trúc mặc định |
|---|---|---|---|---|
| Thi tốt nghiệp THPT | 8 số | 4 số | Điểm thi, phòng thi, họ tên, ngày sinh, chữ ký thí sinh, môn thi, ngày thi, chữ ký 2 CBCT | Phiếu chung 40-8-6 (hoặc theo môn) |
| Cuối kì / Giữa kì | 6 số | 3 số | Họ tên, lớp, phòng, môn, ngày, chữ ký học sinh và 2 giám thị | Theo cấu trúc đề tốt nghiệp của môn |
| Thường xuyên | 6 số | 3 số | Họ tên, lớp, môn, ngày | Khoảng một nửa cấu trúc của môn |

- Bật/tắt từng phần và chọn số câu: Phần I tối đa 40, Phần II tối đa 8, Phần III tối đa 6 (chỉ Phần I, 2 phần hoặc cả 3 phần). SBD 6/8 số, mã đề 3/4 số chọn được độc lập.
- Dải ô vuông nhỏ ở mép dưới phiếu là **mã mẫu phiếu**: máy chấm trên web và ứng dụng điện thoại tự nhận số câu, số chữ số SBD và mã đề, nên mọi mẫu đều chấm đúng. Mã đề 4 số và 3 số được coi là một (0101 = 101).
- Kèm **khung đề Word** cho từng môn với đúng số câu đã chọn, soạn xong tải lên mục Xáo đề.

## Ba cách dùng

| | 🌐 Trang web (nhiều giáo viên) | 💻 Phần mềm máy tính (Windows) | 📱 Ứng dụng chấm bài “SS Chấm bài” |
|---|---|---|---|
| Dùng để | Tạo đề, xáo đề, **in đề (PDF)**, tải Word, tải phiếu, xem kết quả, xuất Excel | Như bản web, chạy **không cần Internet** trên một máy | Chụp phiếu và chấm **ngay trên điện thoại, không cần mạng**; gửi kết quả về tài khoản/máy tính |
| Cài đặt | Mở trang web của trường, đăng ký bằng **mã mời** | `SmartShuffle-Setup.exe` (hoặc `SmartShuffle-Portable.zip`) | Quét QR trên web → “Cài ứng dụng” / “Thêm vào MH chính” |

Mục **Ứng dụng chấm bài** có **mã QR**: giáo viên quét bằng camera điện thoại để cài ứng dụng chấm bài, đã kết nối sẵn với tài khoản.
Liên kết tải lấy từ bản phát hành mới nhất trên GitHub (`releases/latest/download/...`).

### Trang web
1. Đăng ký bằng email, mật khẩu và mã mời của trường (mỗi giáo viên có kho đề và kết quả riêng, người khác không xem được).
2. **Xáo đề** → **Bộ đề**: mỗi mã đề có nút **Word** và **In** (PDF) cho đề và đáp án; bảng đáp án, phiếu trả lời; **Tải tất cả (.zip)**.
3. **Ứng dụng chấm bài**: quét QR để cài app trên điện thoại (xem bên dưới). Nếu lộ mã kết nối: “Nhập thủ công” → “Đổi mã kết nối”.

### Phần mềm máy tính
1. Chạy `SmartShuffle-Setup.exe` và bấm Next (cần quyền quản trị để tạo quy tắc tường lửa cho điện thoại kết nối qua Wi-Fi).
2. Mở **SmartShuffle** từ biểu tượng trên Desktop. Giao diện mở trong trình duyệt (`http://127.0.0.1:8765`); bấm **⏻ Thoát** để tắt.
3. Dữ liệu lưu trong `%LOCALAPPDATA%\SmartShuffle\data`, vẫn giữ lại khi gỡ cài đặt. Bản máy tính không cần đăng nhập; điện thoại kết nối bằng mã PIN 6 số, cùng Wi-Fi.
4. Nút “In trực tiếp (PDF)” cần LibreOffice trên máy; nếu không có, mở file Word rồi in.

### Ứng dụng chấm bài trên điện thoại
Ứng dụng được cài **từ chính trang web của trường** (ứng dụng web – PWA), không qua cửa hàng và không phải tải file:
1. Trên web, mở mục **Ứng dụng chấm bài**, quét mã QR bằng camera điện thoại.
2. Android: chọn **Cài ứng dụng**. iPhone: **Chia sẻ → Thêm vào MH chính**.
3. Ứng dụng đã kết nối sẵn với tài khoản: cập nhật bộ đề, chụp phiếu chấm (không cần mạng), kết quả tự gửi về.

Ứng dụng gồm 6 chức năng trên màn hình chính:

| Chức năng | Nội dung |
|---|---|
| Cấu hình bài thi | Tạo bài thi trên máy (chọn hình thức, môn – tự điền cấu trúc đề tốt nghiệp của môn; bật/tắt từng phần, số câu, điểm mỗi câu, điểm Phần II theo số ý đúng, danh sách mã đề) hoặc tải bộ đề đã xáo từ web |
| Nhập đáp án | Bấm chọn A–D, Đ/S, nhập Phần III cho từng mã đề; hoặc nhập từ **Excel (.xlsx)/CSV** dạng `Mã đề \| I.1 … \| II.1 … \| III.1 …` (đúng như `Bang_dap_an.xlsx` của web); có tệp mẫu |
| Chấm bài | Chụp hoặc chọn nhiều ảnh, chấm ngay không cần mạng; cảnh báo khi phiếu có ít câu hơn đề hoặc đáp án chưa đủ |
| Bài đã chấm | Danh sách theo SBD kèm ảnh thu nhỏ; xem lại ảnh đã chấm và từng câu đúng/sai |
| Kết quả | Điểm trung bình, cao/thấp nhất, tỉ lệ đạt, phổ điểm, tỉ lệ làm đúng từng câu; xuất Excel (CSV), gửi về web |
| Cài đặt | Kết nối tài khoản, tự gửi kết quả, lưu ảnh, xóa dữ liệu |

Đây là cách đáng tin cậy nhất cho dùng nội bộ: ứng dụng nằm trên tên miền của trường, tự cập nhật, không cần cho phép “nguồn không rõ”.
Yêu cầu: trang web chạy **HTTPS** (bắt buộc để điện thoại cài được ứng dụng web).
Tệp APK vẫn có trong mục “Tệp cài Android (APK)” cho máy không cài được ứng dụng web.

## Ký tệp APK (tùy chọn)

Mặc định APK là bản “debug”. Muốn ký bằng khóa riêng của trường, tạo khóa một lần
(`keytool -genkeypair -keystore smartshuffle.jks -alias smartshuffle -keyalg RSA -keysize 4096 -validity 10000`),
rồi thêm vào GitHub (**Settings → Secrets and variables → Actions**): `ANDROID_KEYSTORE_BASE64` (nội dung `base64 -w0 smartshuffle.jks`),
`ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`. Giữ kỹ khóa – mất khóa thì không cập nhật đè được ứng dụng.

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
| `SS_SCHOOL_NAME` | Tên trường hiện trên trang đăng nhập và tự điền vào đề |
| `SS_PUBLIC_URL` | Địa chỉ công khai, ví dụ `https://smartshuffle.truong.edu.vn` (dùng cho mã QR) |
| `SS_SECRET_KEY` | Khóa ký phiên đăng nhập (mặc định tự tạo trong `data/secret.key`) |
| `SS_REGISTRATION` | `invite` (khuyên dùng – cần mã mời `SS_INVITE_CODE`), `open`, `closed` |
| `SS_APK_URL`, `SS_EXE_URL`, `SS_PORTABLE_URL` | Đổi liên kết tải ứng dụng (mặc định: bản phát hành mới nhất trên GitHub) |
| `SS_ECAMLE_URL`, `SS_ECAMLE_SECRET` | Liên kết với hồ sơ điện tử eCamLe (xem dưới). Không đặt thì tắt |

### Liên kết với hồ sơ điện tử eCamLe
Giáo viên bấm mục **Xáo đề – Chấm bài** trong eCamLe là vào thẳng SmartShuffle, không cần tài khoản riêng.
1. Tạo một khóa bí mật chung dài ít nhất 32 ký tự (ví dụ `python -c "import secrets;print(secrets.token_hex(32))"`), đặt cho **cả hai** hệ thống, không đưa lên GitHub.
2. SmartShuffle: `SS_ECAMLE_SECRET=<khóa>`, `SS_ECAMLE_URL=https://eduflow.edushieldcle.ap.vn` (nút “Về eCamLe”).
3. eCamLe tạo mã đăng nhập cho giáo viên đang đăng nhập rồi mở `https://<SmartShuffle>/sso/ecamle?t=<mã>`.
   Mã = `base64url(JSON)` + `.` + `hex(HMAC-SHA256(khóa, phần base64url))`, JSON gồm
   `iss: "ecamle"`, `uid` (chữ, số, `_`, `-`), `name`, `school`, `iat`, `exp` (tối đa 5 phút sau `iat`), `jti` (ngẫu nhiên, dùng một lần).
4. Mỗi giáo viên eCamLe có một kho đề riêng trong SmartShuffle; tài khoản này không đăng nhập bằng mật khẩu.

### Chạy từ mã nguồn
```bash
pip install -r requirements.txt
python desktop.py                          # bản máy tính, cổng 8765, tự mở trình duyệt
uvicorn app:app --port 8000                # bản web nhiều giáo viên
```

Khi giáo viên vào SmartShuffle từ eCamLe, mỗi mã đề trong danh sách bộ đề có nút **Đăng lên eCamLe**: mã đề đó trở thành
bài tập trắc nghiệm (đủ 3 phần, đúng đáp án) trong *Kho học liệu → Bài tập trắc nghiệm* của giáo viên, ở trạng thái chưa chia sẻ.
Hình ảnh / công thức hiện là “[hình/công thức]” để giáo viên sửa trước khi chia sẻ. Yêu cầu được ký HMAC bằng cùng khóa chung.
Cách bật phía eCamLe: xem `docs/SMARTSHUFFLE.md` trong kho eCamLe.

## Dựng bộ cài

**Tự động (khuyên dùng):** đẩy mã lên GitHub; workflow `.github/workflows/build.yml` sẽ dựng trên máy Windows và Linux của GitHub:
- `SmartShuffle-Setup-*.exe` + bản Portable: dựng bằng PyInstaller + NSIS, sau đó **chạy thử chính file .exe** (xáo đề, chấm ảnh, xuất file).
- `SmartShuffle-ChamBai-*.apk`: dựng bằng Capacitor + Gradle.
- Docker image bản web: dựng, chạy thử (đăng ký, xáo đề, chấm, in PDF) rồi đẩy lên `ghcr.io`.

Tải các file ở tab **Actions** → lần chạy → **Artifacts**. Khi tạo tag `v*` (ví dụ `v1.3.1`), workflow tự tạo bản phát hành (Release) với tên file cố định `SmartShuffle-Setup.exe`, `SmartShuffle-Portable.zip`, `SmartShuffle-ChamBai.apk` – đây là các file mà mã QR trên trang web trỏ tới.

**Thủ công trên Windows:**
```bat
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm packaging\smartshuffle.spec
"C:\Program Files (x86)\NSIS\makensis.exe" /DVERSION=1.3.1 packaging\installer.nsi
```
**APK thủ công** (cần Node 24, JDK 21, Android SDK): `cd mobile-android && npm install && npm run android:init && cd android && gradlew assembleDebug`.

## Cách dùng

1. **Xáo đề**: chọn môn → tải file Word đề gốc → kiểm tra bảng nhận dạng (số câu, đáp án, cảnh báo) → nhập thông tin đề và số mã đề → bấm **Xáo đề & xuất file Word**.
   Bạn nhận được `TronDe.zip` gồm: `De_101.docx`, `De_101_DapAn_LoiGiai.docx`, …, `Bang_dap_an.docx`, `Bang_dap_an.xlsx` (kèm bảng đối chiếu với câu gốc) và `Phieu_tra_loi.pdf`.
2. **In phiếu trả lời** (mục Mẫu đề & phiếu, hoặc phiếu kèm bộ đề): in đúng tỉ lệ 100%, không co giãn.
3. **Chấm bài**: chọn bộ đề rồi chụp phiếu. Mã đề được đọc tự động trên phiếu. Trên ảnh kết quả, màu xanh lá là câu đúng, màu đỏ là câu sai, viền xanh dương chỉ đáp án đúng. Có thể xuất bảng điểm ra Excel.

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

PHẦN IV. TỰ LUẬN                       (tùy chọn – in y nguyên, giống nhau ở mọi mã đề)
Câu 1 (1,5 điểm). ...
Hướng dẫn chấm: ...                    (chỉ in trong bản có lời giải)
------ HẾT ------
```

- Đánh dấu đáp án Phần I bằng một trong các cách: gạch chân, tô đỏ hoặc tô nền chữ cái của phương án đúng; viết `*B.`; hoặc thêm dòng `Đáp án: B`.
- Phần tự luận bắt đầu từ dòng tiêu đề `PHẦN IV`, `PHẦN II. TỰ LUẬN`, `B. TỰ LUẬN` hoặc `TỰ LUẬN` đến chữ `HẾT`; luôn nằm cuối đề, không bị xáo.
  Máy chỉ chấm phần trắc nghiệm, điểm tự luận do giáo viên chấm.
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
mobile/                    Ứng dụng điện thoại: app.js (6 chức năng), omr.js (nhận dạng), layout.js (bố cục phiếu)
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
smartshuffle/templates.py  Khung đề Word theo môn và số câu
tools/                     Tạo đề mẫu, kiểm thử bản đóng gói
```

Chạy kiểm thử: `python -m pytest -q tests`

## Giới hạn hiện tại

- Công thức MathType (đối tượng OLE) vẫn được sao chép nguyên vẹn, nhưng nên dùng Equation của Word để hiển thị tốt nhất.
- Chỉ chấm được phiếu trả lời do SmartShuffle in ra (có 4 ô định vị và dải mã mẫu); không chấm phiếu in theo mẫu khác.
- Khi chưa thêm khóa ký vào GitHub Secrets, APK là bản “debug” (khóa thử nghiệm).
- File .exe chưa được ký số, nên Windows SmartScreen có thể cảnh báo lần đầu (“More info” → “Run anyway”).
- Với bản máy tính, ứng dụng web trên iPhone cần cùng Wi-Fi với máy tính khi mở. Với trang web công khai thì không cần.
- Trang web chưa có chức năng “quên mật khẩu” qua email; quản trị viên có thể xóa tài khoản trong `data/smartshuffle.db`.

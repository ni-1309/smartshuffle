# SmartShuffle – Hệ thống xáo đề thông minh

**SmartShuffle** (*Smart* = thông minh, *Shuffle* = xáo/trộn) gồm ba chức năng:

1. **Xáo đề trắc nghiệm** các môn THPT theo cấu trúc đề tốt nghiệp từ năm 2025 (Chương trình GDPT 2018):
   Phần I (nhiều lựa chọn), Phần II (Đúng/Sai), Phần III (trả lời ngắn).
2. **Xuất đề ra file Word** đúng định dạng đề thi: phần đầu ghi Sở/Trường/Kỳ thi, ô mã đề, lời dẫn từng phần, đánh số câu lại từ 1 ở mỗi phần, dòng “HẾT”, chân trang “Mã đề … – Trang x/y”.
   Giữ nguyên công thức (Equation), hình ảnh, bảng và định dạng chữ của đề gốc.
3. **Phiếu trả lời** khổ A4 (PDF) và **chấm bài bằng ảnh chụp điện thoại**: tự nắn phối cảnh, tự xoay ảnh, đọc số báo danh, mã đề và cả 3 phần, tính điểm theo quy chế, xuất Excel.

## Gồm 2 ứng dụng

| | Ứng dụng máy tính (Windows) | Ứng dụng điện thoại “SS Chấm bài” |
|---|---|---|
| File cài | `SmartShuffle-Setup-1.1.0.exe` (hoặc bản không cần cài `SmartShuffle-Portable-1.1.0.zip`) | `SmartShuffle-ChamBai-1.1.0.apk` (Android) · iPhone: dùng bản web, xem bên dưới |
| Chức năng | Xáo đề, xuất Word, bảng đáp án, in phiếu trả lời, chấm ảnh trên máy tính, quản lý kết quả, xuất Excel | Chụp phiếu và chấm **ngay trên điện thoại, không cần mạng**; lưu kết quả; gửi về máy tính; xuất CSV |

### Cài trên máy tính
1. Chạy `SmartShuffle-Setup-1.1.0.exe` và bấm Next (cần quyền quản trị để tạo quy tắc tường lửa cho điện thoại kết nối).
2. Mở **SmartShuffle** từ biểu tượng trên Desktop. Giao diện mở trong trình duyệt (`http://127.0.0.1:8765`); bấm **⏻ Thoát** để tắt.
3. Dữ liệu được lưu trong `%LOCALAPPDATA%\SmartShuffle\data` và vẫn được giữ lại khi gỡ cài đặt.

### Cài trên điện thoại
- **Android:** cài file APK (cho phép “Cài ứng dụng không rõ nguồn gốc”). Vào tab **Kết nối**, nhập địa chỉ và mã PIN hiển thị ở tab **📱 Điện thoại** trên máy tính → **Bộ đề** → **Tải đáp án từ máy tính**.
- **iPhone / Android không cài APK:** quét mã QR ở tab **📱 Điện thoại** để mở bản web; ứng dụng tự ghép nối. Chọn “Thêm vào MH chính” để dùng như ứng dụng (bản này cần cùng Wi-Fi với máy tính khi mở).
- **Không có mạng chung:** trên máy tính, vào “Bộ đề đã tạo” → “📱 File đáp án cho điện thoại”, gửi file sang điện thoại (Zalo, email…) rồi nhập ở tab **Bộ đề**.

Điện thoại chỉ truy cập được phần chấm bài và chỉ khi có đúng mã PIN; giao diện quản trị và đề thi chỉ mở được trên chính máy tính.

### Chạy từ mã nguồn (mọi hệ điều hành)
```bash
pip install -r requirements.txt
python desktop.py           # mở trình duyệt tự động, cổng 8765
```

## Dựng bộ cài

**Tự động (khuyên dùng):** đẩy mã lên GitHub; workflow `.github/workflows/build.yml` sẽ dựng trên máy Windows và Linux của GitHub:
- `SmartShuffle-Setup-*.exe` + bản Portable: dựng bằng PyInstaller + NSIS, sau đó **chạy thử chính file .exe** (xáo đề, chấm ảnh, xuất file).
- `SmartShuffle-ChamBai-*.apk`: dựng bằng Capacitor + Gradle.

Tải các file ở tab **Actions** → lần chạy → **Artifacts**. Khi tạo tag `v1.1.0`, workflow tự tạo bản phát hành (Release) kèm các file.

**Thủ công trên Windows:**
```bat
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm packaging\smartshuffle.spec
"C:\Program Files (x86)\NSIS\makensis.exe" /DVERSION=1.1.0 packaging\installer.nsi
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
app.py                     Web API (FastAPI); phân quyền máy tính / điện thoại (PIN)
static/index.html          Giao diện ứng dụng máy tính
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
smartshuffle/service.py    Lưu bộ đề, sinh file, chấm bài, xuất Excel
tests/                     Kiểm thử (ảnh mô phỏng chụp nghiêng, đổ bóng, xoay)
tools/                     Tạo đề mẫu, sinh layout cho điện thoại, kiểm thử bản đóng gói
```

Chạy kiểm thử: `python -m pytest -q tests`

## Giới hạn hiện tại

- Công thức MathType (đối tượng OLE) vẫn được sao chép nguyên vẹn, nhưng nên dùng Equation của Word để hiển thị tốt nhất.
- Chỉ chấm được phiếu trả lời do SmartShuffle in ra (có 4 ô định vị); không chấm phiếu theo mẫu khác.
- APK hiện là bản “debug” (ký bằng khóa thử nghiệm) – cài trực tiếp được nhưng chưa đưa lên Google Play.
- File .exe chưa được ký số, nên Windows SmartScreen có thể cảnh báo lần đầu (“More info” → “Run anyway”).
- Bản web trên iPhone cần cùng Wi-Fi với máy tính khi mở ứng dụng.

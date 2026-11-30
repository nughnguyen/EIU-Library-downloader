# HƯỚNG DẪN SỬ DỤNG CÔNG CỤ TẢI TÀI LIỆU THƯ VIỆN EIU (ir.eiu.edu.vn)

Công cụ tự động hóa toàn bộ quy trình:
1. Đăng nhập tài khoản trường qua cổng **OpenAthens / SAML** (MSSV: `2331200040` / Mật khẩu: `18082005`).
2. Mở tài liệu, giải mã liên kết trình xem số hóa **View Online** (FlowPaper viewer).
3. Tải song song đa luồng tất cả các trang với độ phân giải cao gốc.
4. Đóng gói hoàn chỉnh thành file **PDF** và tự động đặt tên theo tên môn học/đề thi (ví dụ: `M231 BUS 328 H [EIU_4251].pdf`).

---

## 🚀 CÁCH 1: DÙNG GIAO DIỆN ĐỒ HỌA (KHUYÊN DÙNG - CỰC KỲ TIỆN LỢI)

1. Nhấp đúp chuột vào file: **`Chay_Giao_Dien.bat`** (hoặc chạy lệnh `python gui_modern.py`).
2. Giao diện trực quan sẽ xuất hiện:
   - Tài khoản và mật khẩu đã được điền sẵn (bạn có thể đổi nếu muốn).
   - Gõ mã môn (VD: BUS 328) vào ô tìm kiếm để tìm tài liệu rồi tick chọn, hoặc dán toàn bộ danh sách các link tài liệu vào khung (mỗi link 1 dòng).
     - Hỗ trợ link dạng: `https://ir.eiu.edu.vn/handle/EIU/4251`
     - Hoặc link dạng viewer: `https://ir.eiu.edu.vn/viewer/simple_document.php?...`
   - Bấm nút **"🚀 BẮT ĐẦU TẢI PDF"**.
3. Khi tải xong, chỉ cần bấm nút **"📂 Mở thư mục"** để xem ngay tất cả các file PDF đã tải về trong thư mục `tai_lieu_pdf`.

---

## 💻 CÁCH 2: DÙNG DÒNG LỆNH (CLI)

Bạn có thể chạy linh hoạt bằng nhiều cách:

### Cách 2.1: Nhấp đúp vào `Chay_Dong_Lenh.bat`
- Màn hình đen CMD hiện ra.
- Dán danh sách các link vào, nhấn Enter xuống dòng và nhấn Enter thêm lần nữa để bắt đầu tải.

### Cách 2.2: Tải từ file `links.txt`
- Mở file **`links.txt`** và dán danh sách hàng chục/hàng trăm link tài liệu cần lấy vào đó (mỗi link 1 dòng).
- Chạy lệnh:
  ```powershell
  python eiu_downloader.py -f links.txt
  ```

### Cách 2.3: Truyền link trực tiếp qua dòng lệnh
```powershell
python eiu_downloader.py "https://ir.eiu.edu.vn/handle/EIU/4251"
```

---

## 📂 THƯ MỤC LƯU FILE
Tất cả các file PDF sau khi tải về sẽ nằm tại:
`D:\QuocHung\Lấy đề thi\tai_lieu_pdf`


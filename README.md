# 📚 EIU Library PDF Downloader

Công cụ tự động đăng nhập và tải tài liệu/đề thi số hóa từ Thư viện Trường Đại học Quốc tế Miền Đông ([EIU Library - ir.eiu.edu.vn](https://ir.eiu.edu.vn/)) và xuất ra file PDF chất lượng cao.

---

## 🌟 Tính Năng Chính

- **Xác thực tự động OpenAthens/SAML**: Tự động kết nối, đăng nhập qua cổng thư viện trường EIU và duy trì phiên làm việc.
- **Tải song song tốc độ cao**: Hỗ trợ đa luồng (Multi-threading) tải đồng thời các trang tài liệu số hóa nhanh chóng (FlowPaper viewer).
- **Xuất PDF chất lượng cao**: Đóng gói các trang ảnh thành file PDF độ nét gốc và tự động đặt tên theo tên tài liệu/môn học.
- **Hỗ trợ tải hàng loạt (Batch Download)**: Dán danh sách nhiều liên kết hoặc đọc từ file `links.txt`.
- **Giao diện trực quan (GUI)**: Ứng dụng Tkinter thân thiện, dễ sử dụng, có hiển thị thanh tiến trình và nhật ký hoạt động.

---

## 🛠️ Yêu Cầu Cài Đặt

1. Đã cài đặt **Python 3.8+** trên máy tính.
2. Cài đặt các thư viện cần thiết bằng lệnh:
   ```bash
   pip install -r requirements.txt
   ```

---

## 🚀 Hướng Dẫn Sử Dụng

### Cách 1: Sử dụng Giao Diện Mới — đẹp, trực quan (khuyên dùng)
- Trên Windows, nhấp đúp vào file **`Chay_Giao_Dien_Moi.bat`** (hoặc chạy `python gui_modern.py`).
- Giao diện mới có: thẻ thống kê Tổng / Chờ / Thành công / Thất bại, hàng đợi từng tài liệu với tên, mã EIU, thanh tiến trình riêng, nút Mở file / Tải lại, nút Kiểm tra đăng nhập, chuyển Sáng/Tối, log màu theo trạng thái.
- Lần đầu chạy sẽ tự cài `customtkinter` (đã thêm vào `requirements.txt`).

#### Tính năng mới trong giao diện mới
- **🔍 Tìm tài liệu ngay trong app:** gõ mã môn (VD: `BUS 328`) hoặc tên môn → hiện danh sách (tên, loại Đề thi/Bài giảng/Sách, năm học, kỳ thi) → tick ☑ → bấm “Thêm mục đã tick vào hàng đợi” → bấm “BẮT ĐẦU TẢI PDF” là tải hàng loạt. Có lọc theo loại và nút Tick tất cả.
- **🌐 Mở trang EIU (tự đăng nhập):** mở cửa sổ trình duyệt trong app, tự điền MSSV/mật khẩu đã nhập ở mục ① (đã lưu cho lần sau) và đăng nhập. Trên trang chi tiết tài liệu có nút xanh “＋ Thêm tài liệu này vào hàng đợi tải”, bấm xong quay lại app bấm “↻ Lấy link đã chọn từ trình duyệt”.
- **📄 Gộp thành 1 file PDF:** bật switch “Gộp thành 1 file PDF” ở khung tiến trình, đặt tên file gộp (mặc định `EIU_Tai-lieu-gop.pdf`), tải xong các file đã tick sẽ gộp thành 1 file theo đúng thứ tự hàng đợi. Mặc định chỉ giữ file gộp; tick “Giữ file lẻ” nếu muốn giữ cả file riêng.

### Cách 1b: Giao diện cũ (Tkinter)
- Trên Windows, nhấp đúp vào file **`Chay_Giao_Dien.bat`** (hoặc chạy lệnh `python gui_downloader.py`).
- Nhập tài khoản/mật khẩu thư viện (chỉ cần nhập lần đầu, chương trình sẽ tự ghi nhớ trên máy của bạn).
- Dán danh sách các đường link tài liệu vào khung và bấm **"BẮT ĐẦU TẢI PDF"**.
- Bấm **"Mở thư mục"** để xem các file PDF đã tải về.

### Cách 2: Sử dụng Dòng Lệnh (CLI)
- **Tải trực tiếp qua đường link**:
  ```bash
  python eiu_downloader.py "https://ir.eiu.edu.vn/handle/EIU/4251"
  ```
- **Tải hàng loạt từ file `links.txt`**:
  ```bash
  python eiu_downloader.py -f links.txt
  ```
- Hoặc nhấp đúp vào **`Chay_Dong_Lenh.bat`** để nhập link tương tác.

---

## 📁 Định Dạng Liên Kết Được Hỗ Trợ
- Dạng liên kết handle tài liệu:
  `https://ir.eiu.edu.vn/handle/EIU/4251`
- Dạng liên kết trình xem (Viewer):
  `https://ir.eiu.edu.vn/viewer/simple_document.php?subfolder=...&doc=...&bitsid=...`

---

## ⚠️ Lưu ý bản quyền & bảo mật
- Công cụ phục vụ mục đích học tập và nghiên cứu cá nhân cho sinh viên trường Đại học Quốc tế Miền Đông (EIU).
- Không chia sẻ thông tin tài khoản cá nhân ra bên ngoài.

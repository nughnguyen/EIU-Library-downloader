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

1. Đã cài đặt **Python 3.10+** trên máy tính (nhớ tick “Add Python to PATH” khi cài).
2. Chỉ cần nhấp đúp **`Chay_Giao_Dien.bat`** (hoặc `Chay_Dong_Lenh.bat`) — file bat sẽ tự kiểm tra và tải/cài các thư viện còn thiếu (`requests`, `beautifulsoup4`, `pillow`, `customtkinter`, `pypdf`, `pywebview`) rồi mới mở app. Cài tay khi cần:
   ```bash
   pip install -r requirements.txt
   ```

---

## 🚀 Hướng Dẫn Sử Dụng

### Cách 1: Sử dụng Giao Diện — đẹp, trực quan (khuyên dùng)
- Trên Windows, nhấp đúp vào file **`Chay_Giao_Dien.bat`** (hoặc chạy `python gui_modern.py`).
- Giao diện mới gọn theo 3 tab **Tìm kiếm / Hàng đợi / Nhật ký**: thanh trên có logo EIU + trạng thái đăng nhập + chuyển Sáng/Tối; cột trái có mục Tài khoản (MSSV, mật khẩu, nút Đăng nhập — tài khoản lưu lại cho lần sau) và mục Thêm tài liệu (dán link, nút Dán, Nhập .txt, Xoá hết); thanh dưới cùng hiện thống kê Tổng / Chờ / Thành công / Thất bại, thanh tiến trình, switch “Gộp 1 file PDF” + tên file gộp + “Giữ file lẻ”, nút Mở thư mục / Dừng / Bắt đầu tải.
- Lần đầu chạy, file bat tự kiểm tra và cài hết thư viện còn thiếu (cần mạng), lần sau mở là chạy ngay.

#### Tính năng trong giao diện
- **🔍 Tìm tài liệu ngay trong app:** gõ mã môn (VD: `BUS 328`) hoặc tên môn → app tải hết tất cả các trang kết quả (không chỉ trang đầu) rồi hiện danh sách → tick ☑ → bấm “Thêm đã chọn vào hàng đợi” → bấm “BẮT ĐẦU TẢI PDF” là tải hàng loạt. Có lọc theo loại, lọc Kỳ thi (Giữa kỳ / Cuối kỳ), lọc Năm học từ–đến (VD: 2022-2023 → 2024-2025), ô “Chọn tất cả” và nút “＋ Thêm tất cả” để đưa toàn bộ kết quả đang hiện (sau khi lọc) vào hàng đợi một lần — mục nào đã có sẵn thì tự bỏ qua, không thêm trùng. Lăn chuột trên danh sách để cuộn nhanh, bấm vào cả dòng cũng tick được. Lưu ý: trang EIU không công bố tên giáo viên ra đề (đã kiểm tra cả danh sách tìm kiếm lẫn trang chi tiết từng đề) nên app không lọc được theo giáo viên.
- **🌐 Mở trang EIU (tự đăng nhập):** mở cửa sổ trình duyệt trong app, tự điền MSSV/mật khẩu đã nhập ở mục Tài khoản (đã lưu cho lần sau) và đăng nhập. Trên trang chi tiết tài liệu có nút xanh “＋ Thêm tài liệu này vào hàng đợi tải”, bấm xong quay lại app bấm “Lấy link từ trình duyệt”.
- **📄 Gộp thành 1 file PDF:** bật switch “Gộp 1 file PDF” ở thanh dưới cùng, đặt tên file gộp (mặc định `EIU_Tai-lieu-gop.pdf`), tải xong các file đã tick sẽ gộp thành 1 file theo đúng thứ tự hàng đợi. Mặc định chỉ giữ file gộp; tick “Giữ file lẻ” nếu muốn giữ cả file riêng.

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

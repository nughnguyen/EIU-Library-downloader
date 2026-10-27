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

### Cách 1: Sử dụng Giao Diện Đồ Họa (GUI)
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

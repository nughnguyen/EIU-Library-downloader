"""
Giao diện đồ họa (GUI) tải tài liệu tự động từ Thư viện EIU (ir.eiu.edu.vn)
Chạy bằng Tkinter tiêu chuẩn, không cần cài đặt thêm thư viện GUI phức tạp.
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import subprocess

from eiu_downloader import (
    EIUDownloader,
    DEFAULT_OUTPUT_DIR,
    load_saved_credentials,
    save_credentials,
)


class EIUDownloaderGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("EIU Library PDF Downloader - Tải Tài Liệu Thư Viện EIU")
        self.root.geometry("780x680")
        self.root.minsize(680, 560)

        # Biến trạng thái
        self.is_running = False
        self.downloader = None
        self.saved_user, self.saved_pass = load_saved_credentials()

        self._setup_style()
        self._build_ui()

    def _setup_style(self):
        self.style = ttk.Style()
        try:
            self.style.theme_use('clam')
        except Exception:
            pass

        # Cấu hình màu sắc
        self.bg_color = "#f5f6f8"
        self.primary_color = "#0056b3"
        self.accent_color = "#28a745"

        self.root.configure(bg=self.bg_color)
        self.style.configure(".", font=("Segoe UI", 10), background=self.bg_color)
        self.style.configure("TLabel", background=self.bg_color)
        self.style.configure("TLabelframe", background=self.bg_color)
        self.style.configure("TLabelframe.Label", font=("Segoe UI", 10, "bold"), background=self.bg_color)

    def _build_ui(self):
        main_frame = ttk.Frame(self.root, padding="12")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 1. Khung tài khoản & Thư mục lưu
        config_frame = ttk.LabelFrame(main_frame, text=" ⚙️ Cấu hình đăng nhập & Lưu trữ ", padding="10")
        config_frame.pack(fill=tk.X, pady=(0, 10))

        # Hàng 1: Tài khoản & Mật khẩu
        row1 = ttk.Frame(config_frame)
        row1.pack(fill=tk.X, pady=3)

        ttk.Label(row1, text="Tài khoản (MSSV):").pack(side=tk.LEFT, padx=(0, 5))
        self.txt_username = ttk.Entry(row1, width=18)
        self.txt_username.insert(0, self.saved_user or "")
        self.txt_username.pack(side=tk.LEFT, padx=(0, 20))

        ttk.Label(row1, text="Mật khẩu:").pack(side=tk.LEFT, padx=(0, 5))
        self.txt_password = ttk.Entry(row1, width=18, show="•")
        self.txt_password.insert(0, self.saved_pass or "")
        self.txt_password.pack(side=tk.LEFT, padx=(0, 10))

        # Nút hiện/ẩn mật khẩu
        self.show_pass_var = tk.BooleanVar(value=False)
        self.chk_show_pass = ttk.Checkbutton(
            row1, text="Hiện mật khẩu", variable=self.show_pass_var, command=self._toggle_password
        )
        self.chk_show_pass.pack(side=tk.LEFT)

        # Hàng 2: Thư mục lưu
        row2 = ttk.Frame(config_frame)
        row2.pack(fill=tk.X, pady=(8, 0))

        ttk.Label(row2, text="Thư mục lưu PDF:").pack(side=tk.LEFT, padx=(0, 5))
        self.txt_output_dir = ttk.Entry(row2)
        self.txt_output_dir.insert(0, DEFAULT_OUTPUT_DIR)
        self.txt_output_dir.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        btn_browse = ttk.Button(row2, text="Chọn thư mục...", command=self._browse_dir)
        btn_browse.pack(side=tk.LEFT, padx=(0, 5))

        btn_open_folder = ttk.Button(row2, text="📂 Mở thư mục", command=self._open_output_dir)
        btn_open_folder.pack(side=tk.LEFT)

        # 2. Khung danh sách Link
        links_frame = ttk.LabelFrame(main_frame, text=" 🔗 Danh sách link tài liệu cần tải (Mỗi link 1 dòng) ", padding="10")
        links_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        # Toolbar cho link
        links_toolbar = ttk.Frame(links_frame)
        links_toolbar.pack(fill=tk.X, pady=(0, 5))

        btn_paste = ttk.Button(links_toolbar, text="📋 Dán từ Clipboard", command=self._paste_clipboard)
        btn_paste.pack(side=tk.LEFT, padx=(0, 5))

        btn_load_file = ttk.Button(links_toolbar, text="📄 Nhập từ file .txt...", command=self._load_from_txt)
        btn_load_file.pack(side=tk.LEFT, padx=(0, 5))

        btn_clear_links = ttk.Button(links_toolbar, text="🗑️ Xóa danh sách", command=self._clear_links)
        btn_clear_links.pack(side=tk.LEFT)

        self.lbl_link_count = ttk.Label(links_toolbar, text="Số link: 0", font=("Segoe UI", 9, "italic"))
        self.lbl_link_count.pack(side=tk.RIGHT)

        # Text area cho link kèm Scrollbar
        text_container = ttk.Frame(links_frame)
        text_container.pack(fill=tk.BOTH, expand=True)

        self.txt_links = tk.Text(
            text_container, wrap=tk.NONE, font=("Consolas", 10), height=8, relief=tk.SOLID, bd=1
        )
        self.txt_links.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.txt_links.bind("<KeyRelease>", self._update_link_count)

        link_scroll_y = ttk.Scrollbar(text_container, orient=tk.VERTICAL, command=self.txt_links.yview)
        link_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.txt_links.configure(yscrollcommand=link_scroll_y.set)

        

        # 3. Thanh tác vụ & Tiến trình
        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill=tk.X, pady=(0, 10))

        self.btn_start = tk.Button(
            action_frame,
            text="🚀 BẮT ĐẦU TẢI PDF",
            font=("Segoe UI", 11, "bold"),
            bg="#28a745",
            fg="white",
            activebackground="#218838",
            activeforeground="white",
            padx=18,
            pady=6,
            relief=tk.FLAT,
            command=self._start_download
        )
        self.btn_start.pack(side=tk.LEFT, padx=(0, 10))

        self.lbl_status = ttk.Label(
            action_frame, text="Sẵn sàng. Dán link và bấm Bắt đầu tải PDF.", font=("Segoe UI", 10, "bold")
        )
        self.lbl_status.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Progress bar
        self.progress_bar = ttk.Progressbar(main_frame, mode='determinate')
        self.progress_bar.pack(fill=tk.X, pady=(0, 10))

        # 4. Khung Nhật ký (Logs)
        log_frame = ttk.LabelFrame(main_frame, text=" 📜 Nhật ký hoạt động ", padding="8")
        log_frame.pack(fill=tk.BOTH, expand=True)

        log_container = ttk.Frame(log_frame)
        log_container.pack(fill=tk.BOTH, expand=True)

        self.txt_log = tk.Text(
            log_container, wrap=tk.WORD, font=("Consolas", 9), height=7,
            bg="#1e1e1e", fg="#d4d4d4", relief=tk.SOLID, bd=1
        )
        self.txt_log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        log_scroll_y = ttk.Scrollbar(log_container, orient=tk.VERTICAL, command=self.txt_log.yview)
        log_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.txt_log.configure(yscrollcommand=log_scroll_y.set)

    def _toggle_password(self):
        if self.show_pass_var.get():
            self.txt_password.configure(show="")
        else:
            self.txt_password.configure(show="•")

    def _browse_dir(self):
        folder = filedialog.askdirectory(initialdir=self.txt_output_dir.get())
        if folder:
            self.txt_output_dir.delete(0, tk.END)
            self.txt_output_dir.insert(0, folder)

    def _open_output_dir(self):
        out_dir = self.txt_output_dir.get().strip()
        os.makedirs(out_dir, exist_ok=True)
        if sys.platform.startswith('win'):
            os.startfile(out_dir)
        else:
            subprocess.Popen(['xdg-open', out_dir])

    def _paste_clipboard(self):
        try:
            content = self.root.clipboard_get()
            self.txt_links.insert(tk.END, content + "\n")
            self._update_link_count()
        except Exception:
            pass

    def _load_from_txt(self):
        file_path = filedialog.askopenfilename(filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if file_path:
            with open(file_path, "r", encoding="utf-8") as f:
                lines = [line.strip() for line in f if line.strip() and not line.startswith("#")]
            if lines:
                self.txt_links.delete("1.0", tk.END)
                self.txt_links.insert(tk.END, "\n".join(lines) + "\n")
                self._update_link_count()

    def _clear_links(self):
        self.txt_links.delete("1.0", tk.END)
        self._update_link_count()

    def _update_link_count(self, event=None):
        raw = self.txt_links.get("1.0", tk.END).strip()
        lines = [l for l in raw.splitlines() if l.strip()]
        self.lbl_link_count.configure(text=f"Số link: {len(lines)}")

    def log(self, message: str):
        def _append():
            self.txt_log.insert(tk.END, message + "\n")
            self.txt_log.see(tk.END)
        self.root.after(0, _append)

    def set_status(self, text: str):
        self.root.after(0, lambda: self.lbl_status.configure(text=text))

    def _start_download(self):
        if self.is_running:
            return

        username = self.txt_username.get().strip()
        password = self.txt_password.get().strip()
        out_dir = self.txt_output_dir.get().strip()
        raw_text = self.txt_links.get("1.0", tk.END).strip()
        urls = [line.strip() for line in raw_text.splitlines() if line.strip() and not line.strip().startswith("#")]

        if not username or not password:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập tài khoản và mật khẩu thư viện!")
            return

        if not urls:
            messagebox.showwarning("Chưa có link", "Vui lòng dán ít nhất 1 link tài liệu EIU để tải!")
            return

        # Lưu thông tin tài khoản cục bộ
        save_credentials(username, password)

        self.is_running = True
        self.btn_start.configure(state=tk.DISABLED, bg="#6c757d", text="⏳ Đang tải...")
        self.progress_bar['value'] = 0
        self.txt_log.delete("1.0", tk.END)

        thread = threading.Thread(
            target=self._run_download_thread,
            args=(username, password, urls, out_dir),
            daemon=True
        )
        thread.start()

    def _run_download_thread(self, username, password, urls, out_dir):
        try:
            self.set_status("Đang kết nối & đăng nhập thư viện EIU...")
            downloader = EIUDownloader(username=username, password=password)

            if not downloader.login(log_callback=self.log):
                self.set_status("❌ Đăng nhập thất bại!")
                self.root.after(0, lambda: messagebox.showerror(
                    "Lỗi đăng nhập",
                    "Không thể đăng nhập vào hệ thống OpenAthens của trường EIU!\nVui lòng kiểm tra lại MSSV hoặc mật khẩu."
                ))
                return

            total_links = len(urls)
            success_count = 0

            for idx, url in enumerate(urls, 1):
                self.set_status(f"Đang tải tài liệu [{idx}/{total_links}]...")

                def page_progress(current, total):
                    sub_val = ((idx - 1) + (current / total)) / total_links * 100
                    self.root.after(0, lambda v=sub_val: self.progress_bar.configure(value=v))

                ok = downloader.download_url(
                    url,
                    output_dir=out_dir,
                    log_callback=self.log,
                    progress_callback=page_progress
                )
                if ok:
                    success_count += 1

                overall_val = (idx / total_links) * 100
                self.root.after(0, lambda v=overall_val: self.progress_bar.configure(value=v))

            self.set_status(f"🎉 Hoàn thành: Tải thành công {success_count}/{total_links} tài liệu!")
            self.root.after(0, lambda: messagebox.showinfo(
                "Tải hoàn tất",
                f"Đã tải thành công {success_count}/{total_links} tài liệu!\nFile PDF được lưu tại:\n{out_dir}"
            ))

        except Exception as e:
            self.log(f"[-] Lỗi phát sinh: {e}")
            self.set_status(f"❌ Xảy ra lỗi: {e}")
        finally:
            self.is_running = False
            self.root.after(0, lambda: self.btn_start.configure(
                state=tk.NORMAL, bg="#28a745", text="🚀 BẮT ĐẦU TẢI PDF"
            ))


def main():
    try:
        root = tk.Tk()
        app = EIUDownloaderGUI(root)
        root.mainloop()
    except Exception as e:
        import traceback
        err = traceback.format_exc()
        try:
            with open("gui_error.log", "w", encoding="utf-8") as f:
                f.write(err)
        except Exception:
            pass
        try:
            messagebox.showerror("Lỗi chương trình", f"Xảy ra lỗi khi chạy giao diện:\n{e}\n\nXem chi tiết tại gui_error.log")
        except Exception:
            print(err)


if __name__ == "__main__":
    main()


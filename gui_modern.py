"""EIU Library Downloader - giao dien moi (theo ban xem truoc cua Claude),
nhung noi vao logic that: tim kiem / dang nhap / tai / gop PDF.

Chay: python gui_modern.py   (hoac file bat Chay_Giao_Dien.bat)
"""
import base64
import io
import json
import os
import re
import sys
import threading
import time
import traceback
import webbrowser
from dataclasses import dataclass, field
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

from eiu_downloader import (
    DEFAULT_OUTPUT_DIR,
    EIUDownloader,
    load_saved_credentials,
    merge_pdfs,
    sanitize_filename,
    save_credentials,
)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

C = dict(
    bg=("#f3f5fa", "#0e1320"), card=("#ffffff", "#161c2c"), line=("#dfe4ef", "#242c42"),
    well=("#f6f8fc", "#11172a"), mut=("#6b7385", "#8b95ad"), txt=("#1f2937", "#e5e9f5"),
    acc="#3b82f6", acc_h="#2f6fdb", ok="#22c55e", err="#ef4444", warn="#f59e0b")
STATUS = {"wait": ("Chờ", C["mut"]), "run": ("Đang tải", C["acc"]),
          "ok": ("Xong", C["ok"]), "fail": ("Lỗi", C["err"])}
F = lambda n=12, w="normal": ctk.CTkFont("Segoe UI", n, w)


def _app_dir():
    """Thu muc ghi file cau hinh (ben canh exe khi chay ban exe)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _app_version():
    """Doc phien ban tu version.txt (dong goi kem exe), mac dinh 1.0.0."""
    for base in (os.path.dirname(os.path.abspath(__file__)), _app_dir()):
        try:
            with open(os.path.join(base, "version.txt"), encoding="utf-8") as f:
                v = f.read().strip()
                if v:
                    return v.lstrip("vV")
        except Exception:
            pass
    return "1.0.0"


VERSION = _app_version()
REPO = "nughnguyen/EIU-Library-downloader"
UPDATE_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
# Ma QR VietQR dong cua admin (mo tren trinh duyet khi can ban goc SVG).
DONATE_QR_URL = ("https://img.vietqr.io/image/OCB-0388205003-payos.svg"
                 "?accountName=NGUYEN+QUOC+HUNG")
DONATE_BANK = "OCB"
DONATE_ACCOUNT = "0388205003"
DONATE_NAME = "NGUYEN QUOC HUNG"


def card(m, title=None):
    f = ctk.CTkFrame(m, fg_color=C["card"], border_color=C["line"], border_width=1, corner_radius=10)
    if title:
        ctk.CTkLabel(f, text=title, font=F(13, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
    return f


def btn(m, text, cmd, kind="ghost", w=None):
    k = dict(
        primary=dict(fg_color=C["acc"], hover_color=C["acc_h"]),
        ok=dict(fg_color="#16a34a", hover_color="#15803d"),
        rose=dict(fg_color="#e11d48", hover_color="#be123c", text_color="white"),
        ghost=dict(fg_color="transparent", border_width=1, border_color=C["line"],
                   hover_color=C["line"], text_color=C["txt"]),
        danger=dict(fg_color="transparent", border_width=1, border_color=C["line"],
                    hover_color=("#fde8e8", "#3a1d24"), text_color=C["err"]))[kind]
    return ctk.CTkButton(m, text=text, command=cmd, width=w or 70, height=30, corner_radius=8,
                         font=F(12, "bold" if kind in ("primary", "ok", "rose") else "normal"), **k)


def extract_handle_id(url: str) -> str:
    m = re.search(r"handle/(?:EIU/)?(\d+)", url)
    if m:
        return f"EIU_{m.group(1)}"
    m = re.search(r"bitsid=([a-zA-Z0-9-]+)", url)
    if m:
        return m.group(1)[:12]
    return "EIU"


@dataclass
class QueueItem:
    url: str
    handle_id: str = ""
    title: str = ""
    status: str = "waiting"  # waiting | downloading | done | failed
    progress: float = 0.0
    pages_done: int = 0
    pages_total: int = 0
    filepath: str = ""
    size_mb: float = 0.0
    error: str = ""
    frame: object = field(default=None, repr=False)
    title_label: object = field(default=None, repr=False)
    sub_label: object = field(default=None, repr=False)
    status_lbl: object = field(default=None, repr=False)
    bar: object = field(default=None, repr=False)


class Stat(ctk.CTkFrame):
    def __init__(s, m, label, color):
        super().__init__(m, fg_color="transparent")
        s.v = ctk.CTkLabel(s, text="0", font=F(16, "bold"), text_color=color)
        s.v.pack(side="left")
        ctk.CTkLabel(s, text=label, font=F(11), text_color=C["mut"]).pack(side="left", padx=(4, 0))

    def set(s, n):
        s.v.configure(text=str(n))


class ModernGUI(ctk.CTk):
    def __init__(s):
        super().__init__()
        s.title("EIU Library Downloader")
        s.geometry("1080x660"); s.minsize(940, 580)
        s.configure(fg_color=C["bg"])
        s.grid_columnconfigure(1, weight=1); s.grid_rowconfigure(1, weight=1)
        s.items, s.results = [], []
        s.search_results = []
        s.search_vars = []
        s.stop_ev = threading.Event()
        s.is_running = False
        s.stop_requested = False
        s.login_ok = False
        s.out_dir = DEFAULT_OUTPUT_DIR
        s.merged_filepath = ""
        s._merge_on = False
        s._merged_name = "EIU_Tai-lieu-gop.pdf"
        s._keep_singles = False
        s.show_pass = False
        s.started_at = 0.0
        s._donate_win = None
        s._update_win = None
        s._qr_img = None
        s._qr_pil = None
        s._header(); s._sidebar(); s._main(); s._footer()
        # Nap TK/MK da luu (neu co) vao o dang nhap.
        try:
            u, p = load_saved_credentials()
        except Exception:
            u, p = "", ""
        if u:
            s.user.insert(0, u)
        if p:
            s.pw.insert(0, p)
        s.log("Sẵn sàng. Đăng nhập, thêm link rồi bấm Bắt đầu tải.")
        # Kiem tra cap nhat sau khi giao dien hien len (chay nen, khong chan).
        s.after(3000, lambda: s._check_update_async(manual=False))

    # ---------------- layout ----------------
    def _header(s):
        h = ctk.CTkFrame(s, fg_color=C["card"], corner_radius=0, height=54)
        h.grid(row=0, column=0, columnspan=2, sticky="ew"); h.pack_propagate(False)
        ctk.CTkLabel(h, text="EIU", width=34, height=34, corner_radius=8, fg_color=C["acc"],
                     text_color="white", font=F(12, "bold")).pack(side="left", padx=(14, 10), pady=10)
        t = ctk.CTkFrame(h, fg_color="transparent"); t.pack(side="left")
        ctk.CTkLabel(t, text="EIU Library Downloader", font=F(15, "bold")).pack(anchor="w")
        ctk.CTkLabel(t, text="ir.eiu.edu.vn  ·  Tải PDF chất lượng cao", font=F(11),
                     text_color=C["mut"]).pack(anchor="w")
        s.theme = ctk.CTkSwitch(h, text="Tối", width=60, font=F(12), command=s._toggle_theme)
        s.theme.select(); s.theme.pack(side="right", padx=14)
        s.status = ctk.CTkLabel(h, text="●  Chưa đăng nhập", width=140, height=26, corner_radius=13,
                                font=F(12, "bold"), text_color=C["err"], fg_color=("#fde8e8", "#2a1820"))
        s.status.pack(side="right")

    def _sidebar(s):
        sb = ctk.CTkFrame(s, fg_color="transparent", width=280)
        sb.grid(row=1, column=0, sticky="ns", padx=(12, 6), pady=(10, 6)); sb.pack_propagate(False)
        a = card(sb, "Tài khoản"); a.pack(fill="x")
        s.user = ctk.CTkEntry(a, placeholder_text="MSSV", height=32)
        s.user.pack(fill="x", padx=12, pady=(0, 6))
        pw = ctk.CTkFrame(a, fg_color="transparent"); pw.pack(fill="x", padx=12)
        s.pw = ctk.CTkEntry(pw, placeholder_text="Mật khẩu", show="•", height=32)
        s.pw.pack(side="left", fill="x", expand=True)
        s.eye = btn(pw, "Hiện", s._toggle_pw, w=48); s.eye.pack(side="left", padx=(6, 0))
        s.btn_login = btn(a, "Đăng nhập", s._test_login, "primary")
        s.btn_login.pack(fill="x", padx=12, pady=(8, 10))

        l = card(sb, "Thêm tài liệu"); l.pack(fill="x", pady=(10, 0))
        r = ctk.CTkFrame(l, fg_color="transparent"); r.pack(fill="x", padx=12)
        s.link = ctk.CTkEntry(r, placeholder_text="Dán link ir.eiu.edu.vn/handle/EIU/…", height=32)
        s.link.pack(side="left", fill="x", expand=True)
        s.link.bind("<Return>", lambda e: s._add_one_link())
        btn(r, "+", s._add_one_link, "primary", w=34).pack(side="left", padx=(6, 0))
        r2 = ctk.CTkFrame(l, fg_color="transparent"); r2.pack(fill="x", padx=12, pady=(8, 0))
        btn(r2, "Dán", s._paste_link).pack(side="left", fill="x", expand=True)
        btn(r2, "Nhập .txt", s._import_txt).pack(side="left", fill="x", expand=True, padx=6)
        btn(r2, "Xoá hết", s._clear_queue, "danger").pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(l, text="Chỉ nhận link ir.eiu.edu.vn (handle hoặc viewer).", font=F(11),
                     text_color=C["mut"], wraplength=240, justify="left").pack(anchor="w", padx=12, pady=(6, 10))

        # Cuoi cot trai: ung ho + kiem tra cap nhat + credit nho.
        bot = ctk.CTkFrame(sb, fg_color="transparent")
        bot.pack(side="bottom", fill="x", pady=(10, 0))
        s.btn_donate = btn(bot, "♥  Ủng hộ nhà phát triển", s._show_donate, "rose")
        s.btn_donate.pack(fill="x")
        s.btn_update = btn(bot, "Kiểm tra cập nhật", s._check_update_manual)
        s.btn_update.pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(bot, text=f"Phát triển bởi Nguyễn Quốc Hưng  •  v{VERSION}",
                     font=F(11), text_color=C["mut"]).pack(pady=(8, 0))

    def _main(s):
        tv = ctk.CTkTabview(s, fg_color=C["card"], border_width=1, border_color=C["line"], corner_radius=10,
                            segmented_button_selected_color=C["acc"],
                            segmented_button_selected_hover_color=C["acc_h"])
        tv.grid(row=1, column=1, sticky="nsew", padx=(6, 12), pady=(10, 6)); s.tv = tv
        for n in ("Tìm kiếm", "Hàng đợi", "Nhật ký"):
            tv.add(n)

        # --- Tìm kiếm ---
        t = tv.tab("Tìm kiếm"); t.grid_columnconfigure(0, weight=1); t.grid_rowconfigure(2, weight=1)
        r1 = ctk.CTkFrame(t, fg_color="transparent"); r1.grid(row=0, column=0, sticky="ew")
        s.q = ctk.CTkEntry(r1, placeholder_text="Mã môn (VD: BUS 328, M231) hoặc tên môn…", height=32)
        s.q.pack(side="left", fill="x", expand=True); s.q.bind("<Return>", lambda e: s._do_search())
        s.kind = ctk.CTkOptionMenu(r1, values=["Tất cả", "Giáo trình", "Đề thi", "Luận văn", "Sách"],
                                   width=110, height=32)
        s.kind.pack(side="left", padx=6)
        s.term = ctk.CTkOptionMenu(r1, values=["Kỳ thi: Tất cả", "Giữa kỳ", "Cuối kỳ"], width=124, height=32)
        s.term.pack(side="left")
        s.btn_search = btn(r1, "Tìm", s._do_search, "primary", w=64); s.btn_search.pack(side="left", padx=(6, 0))
        r2 = ctk.CTkFrame(t, fg_color="transparent"); r2.grid(row=1, column=0, sticky="ew", pady=6)
        years = ["Tất cả"] + [f"{y}-{y + 1}" for y in range(2025, 2014, -1)]
        ctk.CTkLabel(r2, text="Năm học", font=F(12), text_color=C["mut"]).pack(side="left")
        s.y1 = ctk.CTkOptionMenu(r2, values=years, width=96, height=28); s.y1.pack(side="left", padx=6)
        ctk.CTkLabel(r2, text="đến", font=F(12), text_color=C["mut"]).pack(side="left")
        s.y2 = ctk.CTkOptionMenu(r2, values=years, width=96, height=28); s.y2.pack(side="left", padx=6)
        btn(r2, "Lấy link từ trình duyệt", s._import_browser_links, w=150).pack(side="right")
        btn(r2, "Mở trang EIU", s._open_browser, w=100).pack(side="right", padx=6)
        s.res = ctk.CTkScrollableFrame(t, fg_color=C["well"], corner_radius=8)
        s.res.grid(row=2, column=0, sticky="nsew")
        s._empty(s.res, "Chưa có kết quả. Gõ mã môn rồi bấm Tìm.")
        s._bind_wheel_all(s.res)
        b = ctk.CTkFrame(t, fg_color="transparent"); b.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        s.selall = ctk.CTkCheckBox(b, text="Chọn tất cả", font=F(12), command=s._select_all,
                                   checkbox_width=18, checkbox_height=18)
        s.selall.pack(side="left")
        s.sel_lbl = ctk.CTkLabel(b, text="", font=F(12), text_color=C["mut"]); s.sel_lbl.pack(side="left", padx=10)
        s.btn_add_all = btn(b, "Thêm tất cả", s._add_all_to_queue, w=140)
        s.btn_add_all.pack(side="right")
        s.btn_add_ticked = btn(b, "Thêm đã chọn vào hàng đợi", s._add_ticked_to_queue, "primary", w=190)
        s.btn_add_ticked.pack(side="right", padx=6)

        # --- Hàng đợi ---
        t = tv.tab("Hàng đợi"); t.grid_columnconfigure(0, weight=1); t.grid_rowconfigure(1, weight=1)
        top = ctk.CTkFrame(t, fg_color="transparent"); top.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        s.qcount = ctk.CTkLabel(top, text="0 tài liệu", font=F(12), text_color=C["mut"]); s.qcount.pack(side="left")
        btn(top, "Xoá hết", s._clear_queue, "danger", w=70).pack(side="right")
        s.qlist = ctk.CTkScrollableFrame(t, fg_color=C["well"], corner_radius=8)
        s.qlist.grid(row=1, column=0, sticky="nsew")
        s.qempty = ctk.CTkLabel(s.qlist, text="Hàng đợi trống. Dán link hoặc thêm từ kết quả tìm kiếm.",
                                font=F(12), text_color=C["mut"])
        s.qempty.pack(pady=40)
        s._bind_wheel_all(s.qlist)

        # --- Nhật ký ---
        t = tv.tab("Nhật ký"); t.grid_columnconfigure(0, weight=1); t.grid_rowconfigure(1, weight=1)
        top = ctk.CTkFrame(t, fg_color="transparent"); top.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        btn(top, "Xoá log", s._clear_log, w=70).pack(side="right")
        s.logbox = ctk.CTkTextbox(t, font=ctk.CTkFont("Consolas", 12), fg_color=C["well"], corner_radius=8)
        s.logbox.grid(row=1, column=0, sticky="nsew"); s.logbox.configure(state="disabled")
        for tag, col in [("ok", "#4ADE80"), ("err", "#F87171"),
                         ("warn", "#FBBF24"), ("info", "#93C5FD")]:
            s.logbox.tag_config(tag, foreground=col)

    def _footer(s):
        f = card(s); f.grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(0, 12))
        top = ctk.CTkFrame(f, fg_color="transparent"); top.pack(fill="x", padx=12, pady=(10, 4))
        s.st = {k: Stat(top, l, c) for k, l, c in [("total", "Tổng", C["acc"]), ("wait", "Chờ", C["warn"]),
                                                    ("ok", "Thành công", C["ok"]), ("fail", "Thất bại", C["err"])]}
        for w in s.st.values():
            w.pack(side="left", padx=(0, 18))
        s.pct = ctk.CTkLabel(top, text="Sẵn sàng · 0%", font=F(12), text_color=C["mut"]); s.pct.pack(side="right")
        s.bar = ctk.CTkProgressBar(f, height=6, progress_color=C["acc"]); s.bar.set(0)
        s.bar.pack(fill="x", padx=12)
        b = ctk.CTkFrame(f, fg_color="transparent"); b.pack(fill="x", padx=12, pady=(8, 10))
        s.merge = ctk.CTkSwitch(b, text="Gộp 1 file PDF", font=F(12), command=s._on_merge_toggle)
        s.merge.pack(side="left")
        s.fname = ctk.CTkEntry(b, width=190, height=30); s.fname.insert(0, "EIU_Tai-lieu-gop.pdf")
        s.fname.configure(state="disabled"); s.fname.pack(side="left", padx=8)
        s.keep = ctk.CTkCheckBox(b, text="Giữ file lẻ", font=F(12), checkbox_width=18, checkbox_height=18,
                                 state="disabled")
        s.keep.pack(side="left")
        btn(b, "Mở thư mục", s._open_output_dir, w=96).pack(side="right")
        s.stop_btn = btn(b, "Dừng", s._stop_download, "danger", w=70); s.stop_btn.configure(state="disabled")
        s.stop_btn.pack(side="right", padx=6)
        s.go = btn(b, "▶  Bắt đầu tải", s._start_download, "ok", w=130); s.go.pack(side="right")

    # ---------------- nội bộ ----------------
    def ui(s, fn, *a):
        s.after(0, fn, *a)

    def log(s, msg, level="info"):
        tag = "ok" if msg.startswith(("[OK]", "[+]")) else \
              "err" if msg.startswith("[-]") else \
              "warn" if msg.startswith("[!]") else "info"
        if level in ("ok", "err", "warn", "info"):
            tag = level
        stamp = time.strftime("%H:%M:%S")

        def w():
            s.logbox.configure(state="normal")
            s.logbox.insert("end", f"[{stamp}] {msg}\n", tag)
            s.logbox.see("end"); s.logbox.configure(state="disabled")
        s.after(0, w)

    def _set_login_pill(s, ok, text):
        def _do():
            s.status.configure(text="●  " + text,
                               text_color=C["ok" if ok else "err"],
                               fg_color=("#e3f7ea", "#13261c") if ok else ("#fde8e8", "#2a1820"))
        s.after(0, _do)

    def _set_progress(s, p, text="Đang tải"):
        s.bar.set(max(0.0, min(1.0, p)))
        s.pct.configure(text=f"{text} · {int(p * 100)}%")

    def _toggle_pw(s):
        s.show_pass = not s.show_pass
        s.pw.configure(show="" if s.show_pass else "•")
        s.eye.configure(text="Ẩn" if s.show_pass else "Hiện")

    def _toggle_theme(s):
        on = bool(s.theme.get())
        ctk.set_appearance_mode("dark" if on else "light")
        s.theme.configure(text="Tối" if on else "Sáng")

    def _on_merge_toggle(s):
        st = "normal" if s.merge.get() else "disabled"
        s.fname.configure(state=st); s.keep.configure(state=st)

    def _empty(s, m, text):
        ctk.CTkLabel(m, text=text, font=F(12), text_color=C["mut"]).pack(pady=40)

    def _clear_log(s):
        s.logbox.configure(state="normal"); s.logbox.delete("1.0", "end"); s.logbox.configure(state="disabled")

    # -- Cuon chuot: CustomTkinter mac dinh dung bind_all cho moi khung cuon
    # long nhau (trang chinh > ket qua tim kiem / hang doi) nen lan chuot
    # khi tro o tren danh sach hay bi cuon ca trang ngoai thay vi cuon
    # chinh danh sach do. Ham nay gan thang xu ly lan chuot len tung
    # widget trong danh sach va tra "break" de chan xu ly mac dinh,
    # dam bao lan chuot luon cuon dung khung dang tro vao.
    def _bind_wheel(self, widget, scroll_frame, lines: int = 3):
        canvas = scroll_frame._parent_canvas

        def _on_wheel(event):
            if getattr(event, "num", 0) == 4:
                canvas.yview_scroll(-lines, "units")
            elif getattr(event, "num", 0) == 5:
                canvas.yview_scroll(lines, "units")
            else:
                delta = getattr(event, "delta", 0) or 0
                canvas.yview_scroll(-int(delta / 120) * lines, "units")
            return "break"

        widget.bind("<MouseWheel>", _on_wheel)
        widget.bind("<Button-4>", _on_wheel)
        widget.bind("<Button-5>", _on_wheel)

    def _bind_wheel_all(self, scroll_frame):
        """Gan lan chuot cho ca khung cuon (vung trong, khung chua, canvas)
        de lan o bat cu cho nao tren danh sach cung cuon duoc, khong can
        bam vao thanh keo. CTkScrollableFrame mac dinh khong tu cuon
        khi tro o vung trong nen phai gan tay."""
        for w in (scroll_frame, scroll_frame._parent_canvas, scroll_frame._parent_frame):
            self._bind_wheel(w, scroll_frame)

    # ------------------------------------------------------------ queue ----
    def _open_output_dir(s):
        out = s.out_dir
        os.makedirs(out, exist_ok=True)
        if sys.platform.startswith("win"):
            os.startfile(out)  # noqa: S606
        else:
            import subprocess
            subprocess.Popen(["xdg-open", out])

    def _add_one_link(s):
        url = s.link.get().strip()
        if not url:
            messagebox.showwarning("Chưa có link", "Dán 1 link tài liệu EIU vào ô trên.")
            return
        if s._add_link(url):
            s.link.delete(0, "end")

    def _paste_link(s):
        try:
            content = s.clipboard_get()
        except Exception:
            return
        added = 0
        for line in content.splitlines():
            if s._add_link(line.strip()):
                added += 1
        if added == 0 and content.strip():
            s._add_link(content.strip())

    def _import_txt(s):
        path = filedialog.askopenfilename(filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        added = 0
        with open(path, encoding="utf-8") as f:
            for line in f:
                if s._add_link(line.strip()):
                    added += 1
        s.log(f"Đã nhập {added} link từ {os.path.basename(path)}.", "ok" if added else "warn")

    def _add_link(s, url: str, title: str | None = None) -> bool:
        url = url.strip()
        if not url or url.startswith("#"):
            return False
        if "ir.eiu.edu.vn" not in url:
            s.log(f"Link không hợp lệ (cần ir.eiu.edu.vn): {url}", "err")
            return False
        if any(it.url == url for it in s.items):
            return False
        handle = extract_handle_id(url)
        item = QueueItem(url=url, handle_id=handle, title=title or url)
        s.items.append(item)
        s._render_item(item)
        s._refresh_stats()
        return True

    def _render_item(s, item: QueueItem):
        s.qempty.pack_forget()
        frame = ctk.CTkFrame(s.qlist, fg_color=C["card"], corner_radius=8)
        frame.pack(fill="x", pady=2, padx=2)
        item.frame = frame
        left = ctk.CTkFrame(frame, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True, padx=(10, 4), pady=6)
        item.title_label = ctk.CTkLabel(left, text=item.title, font=F(12, "bold"), anchor="w")
        item.title_label.pack(anchor="w", fill="x")
        item.sub_label = ctk.CTkLabel(left, text=item.handle_id, font=F(11),
                                      text_color=C["mut"], anchor="w")
        item.sub_label.pack(anchor="w", fill="x")
        item.bar = ctk.CTkProgressBar(left, height=4, progress_color=C["acc"])
        item.bar.pack(fill="x", pady=(4, 0))
        item.bar.set(0)
        x_btn = ctk.CTkButton(frame, text="✕", width=26, height=24, fg_color="transparent", hover_color=C["line"],
                      text_color=C["mut"], command=lambda: s._remove_item(item))
        x_btn.pack(side="right", padx=4)
        txt, col = STATUS["wait"]
        item.status_lbl = ctk.CTkLabel(frame, text=txt, font=F(11, "bold"), width=64, text_color=col)
        item.status_lbl.pack(side="right")
        # Lan chuot o bat cu cho nao tren dong (tieu de, dong phu, thanh
        # tien trinh, nhan trang thai, nut X) cung cuon danh sach.
        for w in (frame, left, item.title_label, item.sub_label, item.bar,
                  item.status_lbl, x_btn):
            s._bind_wheel(w, s.qlist)

    def _update_item(s, item: QueueItem):
        if item.frame is None:
            return
        key = {"waiting": "wait", "downloading": "run", "done": "ok", "failed": "fail"}[item.status]
        txt, col = STATUS[key]
        if item.status == "failed":
            txt = f"Lỗi: {item.error or 'không tải được'}"

        def _do():
            item.title_label.configure(text=item.title)
            item.status_lbl.configure(text=txt, text_color=col)
            item.bar.set(max(0.0, min(1.0, item.progress)))
            sub = item.handle_id
            if item.pages_total:
                sub += f"  •  {item.pages_done}/{item.pages_total} trang"
            if item.size_mb:
                sub += f"  •  {item.size_mb:.2f} MB"
            if item.filepath:
                sub += f"  •  {os.path.basename(item.filepath)}"
            item.sub_label.configure(text=sub)
        s.after(0, _do)
        s.after(0, s._refresh_stats)

    def _remove_item(s, item: QueueItem):
        if s.is_running:
            messagebox.showinfo("Đang tải", "Đang tải, không xoá được. Bấm Dừng trước.")
            return
        s.items.remove(item)
        if item.frame is not None:
            item.frame.destroy()
        s._refresh_stats()

    def _clear_queue(s):
        if s.is_running:
            return
        for item in list(s.items):
            if item.frame is not None:
                item.frame.destroy()
        s.items.clear()
        s._refresh_stats()
        s.bar.set(0)
        s.pct.configure(text="Sẵn sàng · 0%")

    def _refresh_stats(s):
        c = [i.status for i in s.items]
        s.st["total"].set(len(c))
        s.st["wait"].set(c.count("waiting") + c.count("downloading"))
        s.st["ok"].set(c.count("done"))
        s.st["fail"].set(c.count("failed"))
        s.qcount.configure(text=f"{len(c)} tài liệu")
        if c:
            s.qempty.pack_forget()
        elif not s.qempty.winfo_ismapped():
            s.qempty.pack(pady=40)

    # ------------------------------------------------------------ search ---
    def _do_search(s):
        query = s.q.get().strip()
        if not query:
            messagebox.showwarning("Chưa nhập từ khoá", "Nhập mã môn (VD: BUS 328) hoặc tên môn.")
            return
        s.btn_search.configure(state="disabled", text="Đang tìm...")
        user = s.user.get().strip()
        pw = s.pw.get().strip()
        threading.Thread(target=s._search_thread, args=(query, user, pw),
                         daemon=True).start()

    def _search_thread(s, query, user, pw):
        try:
            dl = EIUDownloader(username=user or None, password=pw or None)
            # Đăng nhập trước nếu có TK/MK để thấy cả tài liệu giới hạn,
            # thất bại cũng không sao - tìm kiếm công khai vẫn chạy được.
            if user and pw:
                try:
                    if dl.login(log_callback=lambda m: None):
                        s._set_login_pill(True, "Đã đăng nhập")
                except Exception:
                    pass
            results = dl.search_documents(query, rpp=50,
                                          log_callback=lambda m: s.log(m))
            s.search_results = results
            s.after(0, s._render_search_results)
            if results:
                s.log(f"Tìm thấy {len(results)} tài liệu cho '{query}'.", "ok")
            else:
                s.log(f"Không tìm thấy tài liệu nào cho '{query}'. Thử mã môn ngắn hơn, VD: BUS 328.", "warn")
        finally:
            s.after(0, lambda: s.btn_search.configure(state="normal", text="Tìm"))

    @staticmethod
    def _exam_of(result: dict) -> str:
        """'midterm' / 'final' / '' - theo dòng 'Kỳ thi: ...' trong detail,
        dự phòng theo mã đề ở đầu tiêu đề (M... = giữa kỳ, F... = cuối kỳ)."""
        detail = result.get("detail") or ""
        title = (result.get("title") or "").strip()
        if "Final" in detail or re.match(r"^F\d", title):
            return "final"
        if "Midterm" in detail or re.match(r"^M\d", title):
            return "midterm"
        return ""

    def _filtered_results(s):
        results = s.search_results
        f = s.kind.get() if hasattr(s, "kind") else "Tất cả"
        if f != "Tất cả":
            keywords = {"Đề thi": "Exam", "Giáo trình": "Lecture",
                        "Sách": "Book", "Luận văn": "Thes"}
            kw = keywords.get(f, "")
            results = [r for r in results if kw in (r.get("type") or "")]
        exam = s.term.get() if hasattr(s, "term") else "Kỳ thi: Tất cả"
        if exam == "Giữa kỳ":
            results = [r for r in results if s._exam_of(r) == "midterm"]
        elif exam == "Cuối kỳ":
            results = [r for r in results if s._exam_of(r) == "final"]
        # Năm học: chỉ giữ đề có năm bắt đầu trong [từ năm, đến năm].
        # Đề nào không có thông tin năm thì bị loại khi đã chọn cụ thể.
        yf = s.y1.get() if hasattr(s, "y1") else "Tất cả"
        yt = s.y2.get() if hasattr(s, "y2") else "Tất cả"
        if yf != "Tất cả":
            y0 = int(yf.split("-")[0])
            results = [r for r in results
                       if r.get("year") is not None and r["year"] >= y0]
        if yt != "Tất cả":
            y0 = int(yt.split("-")[0])
            results = [r for r in results
                       if r.get("year") is not None and r["year"] <= y0]
        return results

    def _render_search_results(s):
        for w in s.res.winfo_children():
            w.destroy()
        s.search_vars = []
        results = s._filtered_results()
        if not results:
            s._empty(s.res, "Không có kết quả nào cho bộ lọc này." if s.search_results
                     else "Chưa có kết quả. Gõ mã môn rồi bấm Tìm — VD: BUS 328")
            s.btn_add_all.configure(text="Thêm tất cả")
            s.sel_lbl.configure(text="")
            return
        s.btn_add_all.configure(text=f"Thêm tất cả ({len(results)})")
        for r in results:
            var = ctk.BooleanVar(value=False)
            s.search_vars.append((var, r))
            row = ctk.CTkFrame(s.res, fg_color="transparent", corner_radius=8)
            row.pack(fill="x", pady=3)
            cb = ctk.CTkCheckBox(row, text="", variable=var, width=24,
                                 command=s._count_sel)
            cb.pack(side="left", padx=(8, 2), pady=8)
            title_lbl = ctk.CTkLabel(row, text=r["title"], font=F(12, "bold"), anchor="w")
            title_lbl.pack(side="left", fill="x", expand=True, pady=6)

            # Tick nhanh: bấm vào bất cứ chỗ nào trên dòng (trừ checkbox)
            # cũng tick/bỏ tick, khỏi phải nhắm đúng ô checkbox nhỏ.
            # Bấm đúp 1 dòng thì thêm thẳng tài liệu đó vào hàng đợi.
            def _toggle_row(_e=None, v=var):
                v.set(not v.get())
                s._count_sel()
            def _dbl(_e=None, rr=r):
                s._add_link(rr["url"], title=rr["title"])
            for w in (row, title_lbl):
                w.bind("<Button-1>", _toggle_row)
                w.bind("<Double-Button-1>", _dbl)
                s._bind_wheel(w, s.res)
            s._bind_wheel(cb, s.res)
        s._count_sel()

    def _count_sel(s):
        n = sum(1 for v, _r in s.search_vars if v.get())
        s.sel_lbl.configure(text=f"Đã chọn {n}/{len(s.search_vars)}" if s.search_vars else "")
        if s.search_vars:
            if n == len(s.search_vars):
                s.selall.select()
            else:
                s.selall.deselect()

    def _select_all(s):
        for v, _r in s.search_vars:
            v.set(bool(s.selall.get()))
        s._count_sel()

    def _add_ticked_to_queue(s):
        picked = [r for v, r in s.search_vars if v.get()]
        if not picked:
            messagebox.showinfo("Chưa tick mục nào", "Tick ☑ vào tài liệu cần tải trước.")
            return
        added = sum(1 for r in picked if s._add_link(r["url"], title=r["title"]))
        s.log(f"Đã thêm {added}/{len(picked)} tài liệu từ kết quả tìm kiếm vào hàng đợi.", "ok")
        for var, _r in s.search_vars:
            var.set(False)
        s._count_sel()

    def _add_all_to_queue(s):
        """Thêm TOÀN BỘ kết quả đang hiện (sau khi lọc theo loại / kỳ thi /
        năm học) vào hàng đợi, khỏi phải tick từng mục. Mục đã có sẵn
        trong hàng đợi thì bỏ qua, không thêm trùng."""
        results = s._filtered_results()
        if not results:
            messagebox.showinfo("Chưa có kết quả",
                "Tìm tài liệu trước (VD: BUS 328) rồi bấm nút này.")
            return
        existing = {i.url for i in s.items}
        added = 0
        for r in results:
            if r["url"] in existing:
                continue
            if s._add_link(r["url"], title=r["title"]):
                added += 1
                existing.add(r["url"])
        skipped = len(results) - added
        msg = f"Đã thêm {added}/{len(results)} tài liệu vào hàng đợi."
        if skipped:
            msg += f" ({skipped} mục đã có sẵn, bỏ qua.)"
        s.log(msg, "ok")
        for var, _r in s.search_vars:
            var.set(False)
        s._count_sel()

    def _open_browser(s):
        user = s.user.get().strip()
        pw = s.pw.get().strip()
        if not user or not pw:
            messagebox.showwarning("Thiếu thông tin",
                "Nhập MSSV và mật khẩu ở mục Tài khoản trước để trình duyệt tự đăng nhập.")
            return
        save_credentials(user, pw)
        try:
            from eiu_browser import open_eiu_browser
        except ImportError as e:
            messagebox.showerror("Thiếu thư viện", f"Không nạp được eiu_browser.py:\n{e}")
            return
        ok, err = open_eiu_browser(user, pw)
        if ok:
            s.log("Đã mở trang EIU - trình duyệt sẽ tự đăng nhập bằng TK/MK đã lưu.", "ok")
        else:
            messagebox.showerror("Không mở được trình duyệt",
                f"{err}\n\nThử: pip install pywebview\n"
                "Trên Windows cần thêm WebView2 Runtime (thường có sẵn).")

    def _import_browser_links(s):
        try:
            from eiu_browser import read_picked_links
        except ImportError as e:
            messagebox.showerror("Thiếu file", f"Không nạp được eiu_browser.py:\n{e}")
            return
        links = read_picked_links()
        if not links:
            messagebox.showinfo("Chưa có link nào",
                "Trong trình duyệt EIU, mở 1 tài liệu rồi bấm nút xanh "
                "“＋ Thêm tài liệu này vào hàng đợi tải” ở góc dưới phải, "
                "sau đó quay lại đây bấm lại nút này.")
            return
        added = sum(1 for u in links if s._add_link(u))
        s.log(f"Đã lấy {added}/{len(links)} link từ trình duyệt vào hàng đợi.", "ok")

    # ------------------------------------------------------------ login ----
    def _test_login(s):
        user = s.user.get().strip()
        pw = s.pw.get().strip()
        if not user or not pw:
            messagebox.showwarning("Thiếu thông tin", "Nhập MSSV và mật khẩu trước.")
            return
        s.btn_login.configure(state="disabled", text="Đang kiểm tra...")
        threading.Thread(target=s._test_login_thread, args=(user, pw), daemon=True).start()

    def _test_login_thread(s, user, pw):
        try:
            dl = EIUDownloader(username=user, password=pw)
            ok = dl.login(log_callback=lambda m: s.log(m))
            s.login_ok = ok
            if ok:
                save_credentials(user, pw)
                s.log("✔ Đăng nhập thành công. Tài khoản đã lưu.", "ok")
                s._set_login_pill(True, "Đã đăng nhập")
            else:
                s.log("✘ Đăng nhập thất bại. Kiểm tra lại MSSV / mật khẩu.", "err")
                s._set_login_pill(False, "Đăng nhập thất bại")
        finally:
            s.after(0, lambda: s.btn_login.configure(
                state="normal", text="Đăng nhập"))

    # ------------------------------------------------------------ donate ---
    def _load_donate_qr(s):
        """Anh QR VietQR cua admin, doc tu file assets/qr_donate.png.b64
        (ban PNG chuyen tu ma SVG goc cua VietQR - dich vu chi tra SVG,
        tkinter khong hien SVG duoc). Cache trong RAM sau lan dau."""
        if s._qr_img is not None:
            return s._qr_img
        for base in (os.path.dirname(os.path.abspath(__file__)), _app_dir()):
            try:
                p = os.path.join(base, "assets", "qr_donate.png.b64")
                with open(p, encoding="utf-8") as f:
                    raw = base64.b64decode("".join(f.read().split()))
                pil = Image.open(io.BytesIO(raw)).convert("RGB")
                s._qr_pil = pil
                s._qr_img = ctk.CTkImage(light_image=pil, dark_image=pil, size=(280, 280))
                return s._qr_img
            except Exception:
                continue
        return None

    def _show_donate(s):
        if s._donate_win is not None and s._donate_win.winfo_exists():
            s._donate_win.lift()
            return
        win = ctk.CTkToplevel(s)
        win.title("Ủng hộ nhà phát triển")
        win.geometry("340x600")
        win.resizable(False, False)
        win.transient(s)
        s._donate_win = win
        ctk.CTkLabel(win, text="♥  Ủng hộ nhà phát triển", font=F(15, "bold")).pack(pady=(16, 2))
        ctk.CTkLabel(win, text="Quét mã QR để ủng hộ tác giả duy trì công cụ.",
                     font=F(12), text_color=C["mut"], wraplength=300).pack(pady=(0, 10))
        img = s._load_donate_qr()
        if img is not None:
            ctk.CTkLabel(win, text="", image=img).pack(pady=4)
        else:
            ctk.CTkLabel(win, text="Không tải được mã QR.\nMở mã gốc trên trình duyệt nhé.",
                         font=F(12), text_color=C["mut"], justify="center").pack(pady=10)
            btn(win, "Mở mã QR trên trình duyệt",
                lambda: webbrowser.open(DONATE_QR_URL), w=240).pack(pady=6)
        info = ctk.CTkFrame(win, fg_color=C["well"], corner_radius=8)
        info.pack(fill="x", padx=20, pady=10)
        for label, value in (("Ngân hàng", DONATE_BANK),
                             ("Số tài khoản", DONATE_ACCOUNT),
                             ("Chủ tài khoản", DONATE_NAME)):
            row = ctk.CTkFrame(info, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=3)
            ctk.CTkLabel(row, text=label, font=F(12), text_color=C["mut"]).pack(side="left")
            ctk.CTkLabel(row, text=value, font=F(12, "bold")).pack(side="right")
        copy_btn = btn(win, "Sao chép số tài khoản", None, "primary", w=240)

        def _copy():
            win.clipboard_clear()
            win.clipboard_append(DONATE_ACCOUNT)
            copy_btn.configure(text="✓  Đã sao chép!")
            win.after(1500, lambda: copy_btn.configure(text="Sao chép số tài khoản"))

        copy_btn.configure(command=_copy)
        copy_btn.pack(pady=(0, 6))
        btn(win, "Đóng", win.destroy, w=240).pack(pady=(0, 16))

    # ------------------------------------------------------------ update ---
    @staticmethod
    def _ver_tuple(v: str):
        """'v1.0.10' -> (1, 0, 10) de so sanh dung (10 > 9)."""
        parts = []
        for p in (v or "").strip().lstrip("vV").split("."):
            num = ""
            for ch in p:
                if ch.isdigit():
                    num += ch
                else:
                    break
            parts.append(int(num) if num else 0)
        return tuple(parts)

    def _load_skipped_version(s):
        try:
            with open(os.path.join(_app_dir(), "update_config.json"), encoding="utf-8") as f:
                return (json.load(f) or {}).get("skipped_version", "")
        except Exception:
            return ""

    def _save_skipped_version(s, v):
        try:
            with open(os.path.join(_app_dir(), "update_config.json"), "w", encoding="utf-8") as f:
                json.dump({"skipped_version": v}, f, indent=2)
        except Exception:
            pass

    def _fetch_latest_release(s):
        """Tra ve (tag, html_url) cua release moi nhat, hoac (None, None)."""
        try:
            import requests
            r = requests.get(UPDATE_URL, timeout=8,
                             headers={"Accept": "application/vnd.github+json"})
            if r.status_code != 200:
                return None, None
            d = r.json()
            return (d.get("tag_name") or "").strip(), (d.get("html_url") or "").strip()
        except Exception:
            return None, None

    def _check_update_manual(s):
        s.btn_update.configure(state="disabled", text="Đang kiểm tra...")
        s._check_update_async(manual=True)

    def _check_update_async(s, manual=False):
        def _work():
            try:
                tag, url = s._fetch_latest_release()
            except Exception:
                tag, url = None, None

            def _done():
                s.btn_update.configure(state="normal", text="Kiểm tra cập nhật")

            if not tag:
                if manual:
                    s.after(0, lambda: (_done(), s.log(
                        "Không kiểm tra được cập nhật (mất mạng hoặc GitHub lỗi).", "warn")))
                return
            remote = tag.lstrip("vV")
            if (s._ver_tuple(remote) > s._ver_tuple(VERSION)
                    and remote != s._load_skipped_version()):
                s.after(0, lambda: (_done(), s._show_update_dialog(tag, url)))
            elif manual:
                s.after(0, lambda: (_done(), s.log(
                    f"Bạn đang dùng bản mới nhất (v{VERSION}).", "ok")))

        threading.Thread(target=_work, daemon=True).start()

    def _show_update_dialog(s, tag, url):
        if s._update_win is not None and s._update_win.winfo_exists():
            s._update_win.lift()
            return
        win = ctk.CTkToplevel(s)
        win.title("Có bản cập nhật mới")
        win.geometry("380x230")
        win.resizable(False, False)
        win.transient(s)
        s._update_win = win
        ctk.CTkLabel(win, text="⬆  Có bản cập nhật mới", font=F(15, "bold")).pack(pady=(18, 4))
        ctk.CTkLabel(win, text=f"Phiên bản {tag} đã có trên GitHub.\nBạn đang dùng v{VERSION}.",
                     font=F(12), text_color=C["mut"], justify="center").pack(pady=(0, 14))

        def _update_now():
            webbrowser.open(url or f"https://github.com/{REPO}/releases/latest")
            win.destroy()

        btn(win, "Cập nhật ngay", _update_now, "primary", w=320).pack(pady=3)
        btn(win, "Nhắc lại sau", win.destroy, w=320).pack(pady=3)

        def _skip():
            # Chi bo qua dung phien nay; co ban moi hon nua se nhac lai.
            s._save_skipped_version(tag.lstrip("vV"))
            s.log(f"Đã bỏ qua phiên bản {tag}. Sẽ nhắc lại khi có bản mới hơn.", "info")
            win.destroy()

        btn(win, "Bỏ qua phiên bản này", _skip, w=320).pack(pady=3)

    # ------------------------------------------------------------ download -
    def _start_download(s):
        if s.is_running:
            return
        user = s.user.get().strip()
        pw = s.pw.get().strip()
        if not user or not pw:
            messagebox.showwarning("Thiếu thông tin", "Nhập MSSV và mật khẩu thư viện trước.")
            return
        pending = [i for i in s.items if i.status in ("waiting", "failed")]
        if not pending:
            s.tv.set("Hàng đợi")
            messagebox.showwarning("Chưa có link", "Thêm ít nhất 1 link tài liệu EIU vào hàng đợi.")
            return
        save_credentials(user, pw)
        # Chốt tuỳ chọn gộp PDF ngay lúc bấm nút (đọc từ UI thread cho an toàn)
        s._merge_on = bool(s.merge.get())
        s._merged_name = s.fname.get().strip() or "EIU_Tai-lieu-gop.pdf"
        s._keep_singles = bool(s.keep.get())
        s.is_running = True
        s.stop_requested = False
        s.started_at = time.time()
        s.go.configure(state="disabled", text="⏳ Đang tải...")
        s.stop_btn.configure(state="normal")
        s.bar.set(0)
        s.pct.configure(text="Đang kết nối & đăng nhập... · 0%")
        threading.Thread(target=s._run_thread,
                         args=(user, pw, pending, s.out_dir),
                         daemon=True).start()

    def _stop_download(s):
        s.stop_requested = True
        s.pct.configure(text="Đang dừng sau tài liệu hiện tại...")
        s.log("Đã nhấn Dừng - sẽ dừng sau tài liệu đang tải xong.", "warn")

    def _find_pdf_for(s, item: QueueItem, out_dir: str):
        """Tìm file PDF vừa tải xong theo handle_id (mới nhất trong thư mục)."""
        try:
            cands = []
            for name in os.listdir(out_dir):
                if name.lower().endswith(".pdf") and item.handle_id in name:
                    p = os.path.join(out_dir, name)
                    cands.append((os.path.getmtime(p), p))
            if cands:
                cands.sort()
                return cands[-1][1]
        except Exception:
            pass
        return ""

    def _run_thread(s, user, pw, pending, out_dir):
        total = len(pending)
        done_count = 0
        try:
            dl = EIUDownloader(username=user, password=pw, max_workers=4)
            s.after(0, lambda: s.pct.configure(text="Đang kết nối & đăng nhập EIU..."))
            if not dl.login(log_callback=lambda m: s._log_with_parse(m, None)):
                s.after(0, lambda: s.pct.configure(text="❌ Đăng nhập thất bại"))
                s.after(0, lambda: messagebox.showerror(
                    "Lỗi đăng nhập",
                    "Không đăng nhập được OpenAthens EIU.\nKiểm tra lại MSSV / mật khẩu."))
                s._set_login_pill(False, "Đăng nhập thất bại")
                return
            s._set_login_pill(True, "Đã đăng nhập")
            s.login_ok = True

            for idx, item in enumerate(pending, 1):
                if s.stop_requested:
                    s.log("Đã dừng theo yêu cầu.", "warn")
                    break
                item.status = "downloading"
                item.progress = 0.0
                item.pages_done = 0
                item.pages_total = 0
                s._update_item(item)
                s.after(0, lambda i=idx: s.pct.configure(
                    text=f"Đang tải tài liệu [{i}/{total}]..."))
                s.log(f"[{idx}/{total}] {item.url}", "info")

                def page_progress(cur, tot, it=item):
                    it.pages_done = cur
                    it.pages_total = tot
                    it.progress = (cur / tot) if tot else 0
                    s._update_item(it)

                ok = dl.download_url(
                    item.url, output_dir=out_dir,
                    log_callback=lambda m, it=item: s._log_with_parse(m, it),
                    progress_callback=page_progress,
                )
                if ok:
                    item.status = "done"
                    item.progress = 1.0
                    pdf = s._find_pdf_for(item, out_dir)
                    if pdf:
                        item.filepath = pdf
                        item.size_mb = os.path.getsize(pdf) / (1024 * 1024)
                    done_count += 1
                else:
                    item.status = "failed"
                    item.error = "không tải được - xem log"
                s._update_item(item)
                overall = idx / total
                s.after(0, lambda v=overall: s._set_progress(v, f"Đang tải {idx}/{total}"))

            # --- Gộp thành 1 file PDF (chỉ khi user bật switch ở dưới) ---
            merged_path = ""
            if getattr(s, "_merge_on", False) and done_count:
                singles = [it.filepath for it in pending
                           if it.status == "done" and it.filepath
                           and os.path.exists(it.filepath)]
                if singles:
                    name = getattr(s, "_merged_name", "EIU_Tai-lieu-gop.pdf")
                    if not name.lower().endswith(".pdf"):
                        name += ".pdf"
                    name = sanitize_filename(name, max_length=120)
                    merged_path = os.path.join(out_dir, name)
                    base, ext = os.path.splitext(merged_path)
                    n = 1
                    while os.path.exists(merged_path):
                        n += 1
                        merged_path = f"{base} ({n}){ext}"
                    s.after(0, lambda: s.pct.configure(
                        text="Đang gộp các file thành 1 file PDF..."))
                    if merge_pdfs(singles, merged_path,
                                  log_callback=lambda m: s.log(m)):
                        s.merged_filepath = merged_path
                        if not getattr(s, "_keep_singles", False):
                            for p in singles:
                                try:
                                    os.remove(p)
                                except Exception:
                                    pass
                            s.log("Đã xoá các file lẻ, chỉ giữ file gộp.", "info")
                    else:
                        merged_path = ""

            s.after(0, lambda: s.pct.configure(
                text=f"🎉 Hoàn thành: {done_count}/{total} tài liệu"
                     + ("  •  Đã gộp 1 file PDF" if merged_path else "")))
            s.log(f"Hoàn tất: {done_count}/{total} tài liệu.", "ok" if done_count == total else "warn")
            if done_count:
                done_msg = f"Đã tải thành công {done_count}/{total} tài liệu!\n{out_dir}"
                if merged_path:
                    done_msg = (f"Đã tải {done_count} tài liệu và gộp thành 1 file:\n"
                                f"{merged_path}")
                s.after(0, lambda m=done_msg: messagebox.showinfo("Tải hoàn tất", m))
        except Exception as e:  # noqa: BLE001
            s.log(f"Lỗi phát sinh: {e}", "err")
            s.log(traceback.format_exc(), "err")
        finally:
            s.is_running = False
            s.after(0, lambda: s.go.configure(
                state="normal", text="▶  Bắt đầu tải"))
            s.after(0, lambda: s.stop_btn.configure(state="disabled"))

    def _log_with_parse(s, msg: str, item: QueueItem | None):
        """Ghi log + bóc tiêu đề / số trang từ log của eiu_downloader."""
        s.log(msg)
        if item is None:
            return
        m = re.search(r"Tieu de:\s*(.+)", msg)
        if m and m.group(1).strip() not in ("Tai lieu EIU",):
            item.title = m.group(1).strip()
            s._update_item(item)
        m = re.search(r"gom (\d+) trang", msg)
        if m:
            item.pages_total = int(m.group(1))
            s._update_item(item)


def main():
    try:
        app = ModernGUI()
        app.mainloop()
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        try:
            with open("gui_error.log", "w", encoding="utf-8") as f:
                f.write(traceback.format_exc())
        except Exception:
            pass
        try:
            messagebox.showerror("Lỗi chương trình",
                f"Xảy ra lỗi khi chạy giao diện:\n{e}\n\nXem chi tiết tại gui_error.log")
        except Exception:
            print(e)


if __name__ == "__main__":
    main()

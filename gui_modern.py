"""
EIU Library Downloader - Giao dien moi (CustomTkinter)
Dep hon, truc quan hon ban gui_downloader.py cu.

Chay:  pip install -r requirements.txt
       python gui_modern.py
       (Windows: nhap dup Chay_Giao_Dien_Moi.bat)

Logic tai (dang nhap OpenAthens, lay meta, tai trang FlowPaper, ghep PDF)
GIU NGUYEN 100% trong eiu_downloader.py - file nay chi lam UI dep + hien thi
trang thai theo tung tai lieu (hang doi, tien do tung file, thong ke).
"""

import os
import re
import sys
import time
import threading
import traceback
from dataclasses import dataclass, field

try:
    import customtkinter as ctk
except ImportError:
    print("Thieu thu vien customtkinter. Chay:  pip install customtkinter")
    try:
        import tkinter as tk
        from tkinter import messagebox
        _r = tk.Tk()
        _r.withdraw()
        messagebox.showerror("Thieu thu vien",
            "Chua cai customtkinter.\n\nChay lenh sau roi mo lai:\n pip install customtkinter")
        _r.destroy()
    except Exception:
        pass
    sys.exit(1)

from tkinter import filedialog, messagebox

from eiu_downloader import (
    EIUDownloader,
    DEFAULT_OUTPUT_DIR,
    load_saved_credentials,
    save_credentials,
    sanitize_filename,
    merge_pdfs,
)

NAVY = "#0A2540"
BLUE = "#0057B8"
GREEN = "#16A34A"
AMBER = "#D97706"
RED = "#DC2626"
GREY = "#64748B"

STATUS_META = {
    "waiting": ("Cho tai", "#E2E8F0", "#475569"),
    "downloading": ("Dang tai", "#DBEAFE", "#1D4ED8"),
    "done": ("Hoan thanh", "#DCFCE7", "#15803D"),
    "failed": ("Loi", "#FEE2E2", "#B91C1C"),
}


def extract_handle_id(url: str) -> str:
    m = re.search(r"handle/(?:EIU/)?(\d+)", url)
    if m:
        return f"EIU_{m.group(1)}"
    m = re.search(r"bitsid=([a-zA-Z0-9-]+)", url)
    if m:
        return m.group(1)[:12]
    return "EIU"


def short_url(url: str, limit: int = 62) -> str:
    u = url.replace("https://", "").replace("http://", "")
    return u if len(u) <= limit else u[:limit - 3] + "..."


@dataclass
class QueueItem:
    url: str
    handle_id: str = ""
    title: str = ""
    status: str = "waiting"
    progress: float = 0.0
    pages_done: int = 0
    pages_total: int = 0
    filepath: str = ""
    size_mb: float = 0.0
    error: str = ""
    frame: object = field(default=None, repr=False)
    title_label: object = field(default=None, repr=False)
    sub_label: object = field(default=None, repr=False)
    chip: object = field(default=None, repr=False)
    bar: object = field(default=None, repr=False)
    pct_label: object = field(default=None, repr=False)
    open_btn: object = field(default=None, repr=False)
    retry_btn: object = field(default=None, repr=False)


class ModernGUI(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.title("EIU Library Downloader  -  Tai tai lieu thu vien EIU")
        self.geometry("1200x920")
        self.minsize(1024, 700)

        self.items: list[QueueItem] = []
        self.is_running = False
        self.stop_requested = False
        self.started_at = 0.0
        self.saved_user, self.saved_pass = load_saved_credentials()
        self.show_pass = False
        self.login_ok = False
        # Tim kiem + gop PDF
        self.search_results: list[dict] = []
        self.search_vars: list = []
        self.merge_var = ctk.BooleanVar(value=False)
        self.keep_singles_var = ctk.BooleanVar(value=False)
        self.merged_filepath = ""
        # Loc nam hoc (tu nam - den nam), mac dinh Tat ca
        self.year_from_var = ctk.StringVar(value="Tất cả")
        self.year_to_var = ctk.StringVar(value="Tất cả")

        self._build_header()
        self._build_stats()
        # Pack dai duoi TRUOC body: dai duoi lay du chieu cao cua no,
        # phan con lai moi danh cho body (danh sach tim kiem gian ra).
        self._build_bottom()
        self._build_body()
        self._refresh_stats()
        self.log("San sang. Dang nhap, dan link EIU roi bam BAT DAU TAI.", "info")

    # ------------------------------------------------------------ header ---
    def _build_header(self):
        h = ctk.CTkFrame(self, corner_radius=0, fg_color=NAVY, height=68)
        h.pack(fill="x")
        h.pack_propagate(False)

        logo = ctk.CTkFrame(h, width=46, height=46, corner_radius=12, fg_color=BLUE)
        logo.pack(side="left", padx=(18, 12), pady=11)
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="EIU", font=ctk.CTkFont(size=15, weight="bold"),
                     text_color="white").pack(expand=True)

        titles = ctk.CTkFrame(h, fg_color="transparent")
        titles.pack(side="left", fill="y", pady=10)
        ctk.CTkLabel(titles, text="EIU Library Downloader",
                     font=ctk.CTkFont(size=19, weight="bold"), text_color="white",
                     anchor="w").pack(anchor="w")
        ctk.CTkLabel(titles, text="Thu vien Dai hoc Quoc te Mien Dong  •  ir.eiu.edu.vn  •  Tai PDF chat luong cao",
                     font=ctk.CTkFont(size=12), text_color="#BFDBFE", anchor="w").pack(anchor="w")

        right = ctk.CTkFrame(h, fg_color="transparent")
        right.pack(side="right", padx=16)
        self.login_pill = ctk.CTkLabel(right, text="●  Chua dang nhap",
            font=ctk.CTkFont(size=12, weight="bold"), text_color="#FCA5A5",
            fg_color="#3B1A1A", corner_radius=14, padx=12, pady=6)
        self.login_pill.pack(side="left", padx=(0, 10))
        self.theme_switch = ctk.CTkSwitch(right, text="Sang", command=self._toggle_theme,
                                          font=ctk.CTkFont(size=12), text_color="white")
        self.theme_switch.pack(side="left")
        # Dai accent xanh duoi header
        ctk.CTkFrame(self, height=3, fg_color=BLUE, corner_radius=0).pack(fill="x")

    def _toggle_theme(self):
        ctk.set_appearance_mode("light" if self.theme_switch.get() else "dark")
        self.theme_switch.configure(text="Sang" if self.theme_switch.get() else "Toi")

    # ------------------------------------------------------------ stats ----
    def _build_stats(self):
        wrap = ctk.CTkFrame(self, fg_color="transparent")
        wrap.pack(fill="x", padx=16, pady=(10, 4))
        self.stat_labels = {}
        for key, title, color in [
            ("total", "📚  Tong tai lieu", BLUE),
            ("waiting", "⏳  Dang cho", GREY),
            ("done", "✅  Thanh cong", GREEN),
            ("failed", "❌  That bai", RED),
        ]:
            card = ctk.CTkFrame(wrap, corner_radius=12)
            card.pack(side="left", fill="x", expand=True, padx=(0, 10) if key != "failed" else (0, 0))
            ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=12),
                         text_color=GREY).pack(anchor="w", padx=14, pady=(6, 0))
            lbl = ctk.CTkLabel(card, text="0", font=ctk.CTkFont(size=24, weight="bold"),
                               text_color=color)
            lbl.pack(anchor="w", padx=14, pady=(0, 6))
            self.stat_labels[key] = lbl

    def _refresh_stats(self):
        total = len(self.items)
        waiting = sum(1 for i in self.items if i.status == "waiting")
        done = sum(1 for i in self.items if i.status == "done")
        failed = sum(1 for i in self.items if i.status == "failed")
        self.stat_labels["total"].configure(text=str(total))
        self.stat_labels["waiting"].configure(text=str(waiting))
        self.stat_labels["done"].configure(text=str(done))
        self.stat_labels["failed"].configure(text=str(failed))

    # ------------------------------------------------------------ body -----
    def _build_body(self):
        # Bo cuc moi: sidebar trai cuon rieng, cot phai dung grid de
        # danh sach TIM KIEM chiem phan lon nhat va tu gian theo cua so
        # (tim kiem weight 3, hang doi weight 2, tien do + log co dinh).
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=6)

        # -- cot trai: dang nhap + them link + cai dat (cuon rieng)
        left = ctk.CTkScrollableFrame(body, fg_color="transparent", width=310)
        left.pack(side="left", fill="y", padx=(0, 12))
        self._fit_scrollbar(left, 200)

        # 1. Dang nhap
        login_card = ctk.CTkFrame(left, corner_radius=12)
        login_card.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(login_card, text="①  Dang nhap thu vien",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=14, pady=(12, 6))
        ctk.CTkLabel(login_card, text="Tai khoan (MSSV)", font=ctk.CTkFont(size=12)).pack(anchor="w", padx=14)
        self.ent_user = ctk.CTkEntry(login_card, placeholder_text="VD: 2331200040", height=36)
        self.ent_user.pack(fill="x", padx=14, pady=(2, 8))
        if self.saved_user:
            self.ent_user.insert(0, self.saved_user)
        ctk.CTkLabel(login_card, text="Mat khau", font=ctk.CTkFont(size=12)).pack(anchor="w", padx=14)
        pw_row = ctk.CTkFrame(login_card, fg_color="transparent")
        pw_row.pack(fill="x", padx=14, pady=(2, 4))
        self.ent_pass = ctk.CTkEntry(pw_row, placeholder_text="Mat khau OpenAthens", show="•", height=36)
        self.ent_pass.pack(side="left", fill="x", expand=True, padx=(0, 6))
        if self.saved_pass:
            self.ent_pass.insert(0, self.saved_pass)
        ctk.CTkButton(pw_row, text="👁", width=40, height=36, fg_color="transparent",
                      border_width=1, text_color=GREY, command=self._toggle_pass).pack(side="left")
        self.login_msg = ctk.CTkLabel(login_card, text="Tai khoan duoc luu tren may cua ban.",
                                      font=ctk.CTkFont(size=11), text_color=GREY, wraplength=300,
                                      justify="left")
        self.login_msg.pack(anchor="w", padx=14, pady=(2, 8))
        self.btn_test_login = ctk.CTkButton(login_card, text="Kiem tra dang nhap",
            height=34, fg_color="transparent", border_width=1, command=self._test_login)
        self.btn_test_login.pack(fill="x", padx=14, pady=(0, 12))

        # 2. Them tai lieu
        add_card = ctk.CTkFrame(left, corner_radius=12)
        add_card.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(add_card, text="②  Them tai lieu can tai",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=14, pady=(12, 6))
        self.ent_link = ctk.CTkEntry(add_card, placeholder_text="Dan link ir.eiu.edu.vn/handle/EIU/...", height=36)
        self.ent_link.pack(fill="x", padx=14, pady=(2, 8))
        self.ent_link.bind("<Return>", lambda _e: self._add_one_link())
        btn_row = ctk.CTkFrame(add_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=(0, 6))
        ctk.CTkButton(btn_row, text="＋ Them link", height=34, fg_color=BLUE,
                      command=self._add_one_link).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(btn_row, text="📋 Dan", width=64, height=34, fg_color="transparent",
                      border_width=1, command=self._paste_link).pack(side="left")
        btn_row2 = ctk.CTkFrame(add_card, fg_color="transparent")
        btn_row2.pack(fill="x", padx=14, pady=(0, 6))
        ctk.CTkButton(btn_row2, text="📄 Nhap tu file .txt", height=32, fg_color="transparent",
                      border_width=1, command=self._import_txt).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(btn_row2, text="🗑 Xoa het", width=84, height=32, fg_color="transparent",
                      border_width=1, text_color=RED, command=self._clear_queue).pack(side="left")
        ctk.CTkLabel(add_card, text="Chi nhan link ir.eiu.edu.vn (handle hoac viewer). Link la se bao do ngay.",
                     font=ctk.CTkFont(size=11), text_color=GREY, wraplength=300, justify="left"
                     ).pack(anchor="w", padx=14, pady=(0, 12))

        # 3. Luu tru & tuy chon
        set_card = ctk.CTkFrame(left, corner_radius=12)
        set_card.pack(fill="x")
        ctk.CTkLabel(set_card, text="③  Luu tru & tuy chon",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=14, pady=(12, 6))
        ctk.CTkLabel(set_card, text="Thu muc luu PDF", font=ctk.CTkFont(size=12)).pack(anchor="w", padx=14)
        dir_row = ctk.CTkFrame(set_card, fg_color="transparent")
        dir_row.pack(fill="x", padx=14, pady=(2, 8))
        self.ent_dir = ctk.CTkEntry(dir_row, height=34)
        self.ent_dir.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.ent_dir.insert(0, DEFAULT_OUTPUT_DIR)
        ctk.CTkButton(dir_row, text="...", width=40, height=34, command=self._browse_dir).pack(side="left")
        ctk.CTkLabel(set_card, text="So luong tai song song", font=ctk.CTkFont(size=12)).pack(anchor="w", padx=14)
        self.thread_var = ctk.StringVar(value="6")
        ctk.CTkSegmentedButton(set_card, values=["2", "4", "6"], variable=self.thread_var
                               ).pack(fill="x", padx=14, pady=(2, 8))
        self.auto_open_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(set_card, text="Tu mo thu muc khi tai xong",
                        variable=self.auto_open_var).pack(anchor="w", padx=14, pady=(0, 12))

        # -- cot phai: chi co tien do + TIM KIEM (chiem het cho con lai).
        # Hang doi + nhat ky chuyen xuong dai duoi day cua so (xem
        # _build_bottom) de danh sach tim kiem duoc cao toi da.
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.pack(side="left", fill="both", expand=True)

        # Tien do tong + nut hanh dong
        prog_card = ctk.CTkFrame(right, corner_radius=14)
        prog_card.pack(fill="x", pady=(0, 10))
        top = ctk.CTkFrame(prog_card, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(8, 2))
        self.lbl_overall = ctk.CTkLabel(top, text="San sang",
            font=ctk.CTkFont(size=14, weight="bold"))
        self.lbl_overall.pack(side="left")
        self.lbl_overall_pct = ctk.CTkLabel(top, text="0%",
            font=ctk.CTkFont(size=14, weight="bold"), text_color=BLUE)
        self.lbl_overall_pct.pack(side="right")
        self.overall_bar = ctk.CTkProgressBar(prog_card, height=14, progress_color=GREEN)
        self.overall_bar.pack(fill="x", padx=14, pady=(0, 4))
        self.overall_bar.set(0)
        self.lbl_detail = ctk.CTkLabel(prog_card, text="Chua co tai lieu nao trong hang doi.",
                                       font=ctk.CTkFont(size=12), text_color=GREY)
        self.lbl_detail.pack(anchor="w", padx=14, pady=(0, 6))
        # Gop thanh 1 file PDF (chi ap dung khi bat - tick vao moi gop)
        merge_row = ctk.CTkFrame(prog_card, fg_color="transparent")
        merge_row.pack(fill="x", padx=14, pady=(0, 6))
        ctk.CTkSwitch(merge_row, text="Gop thanh 1 file PDF",
                      variable=self.merge_var, command=self._on_merge_toggle,
                      font=ctk.CTkFont(size=12, weight="bold")).pack(side="left")
        self.ent_merged_name = ctk.CTkEntry(merge_row, height=30,
            placeholder_text="Ten file gop, VD: BUS-328-Tong-hop.pdf")
        self.ent_merged_name.pack(side="left", fill="x", expand=True, padx=(10, 6))
        self.ent_merged_name.insert(0, "EIU_Tai-lieu-gop.pdf")
        self.ent_merged_name.configure(state="disabled")
        ctk.CTkCheckBox(merge_row, text="Giu file le", variable=self.keep_singles_var,
                        font=ctk.CTkFont(size=12)).pack(side="left")
        self.btn_open_merged = ctk.CTkButton(merge_row, text="📂 Mo file gop",
            width=110, height=30, fg_color="transparent", border_width=1,
            state="disabled", command=self._open_merged_file)
        self.btn_open_merged.pack(side="left", padx=(6, 0))
        act = ctk.CTkFrame(prog_card, fg_color="transparent")
        act.pack(fill="x", padx=14, pady=(0, 8))
        self.btn_start = ctk.CTkButton(act, text="▶  BAT DAU TAI PDF", height=46,
            font=ctk.CTkFont(size=14, weight="bold"), fg_color=GREEN,
            hover_color="#15803D", command=self._start_download)
        self.btn_start.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.btn_stop = ctk.CTkButton(act, text="■ Dung", width=90, height=42,
            fg_color="transparent", border_width=1, text_color=RED, state="disabled",
            command=self._stop_download)
        self.btn_stop.pack(side="left", padx=(0, 8))
        ctk.CTkButton(act, text="📂 Mo thu muc", width=130, height=42,
                      fg_color="transparent", border_width=1,
                      command=self._open_output_dir).pack(side="left")

        # --- Tim tai lieu tren EIU: go ma / ten mon -> tick chon -> them vao hang doi
        # The chinh cua app: vien xanh + chiem dien tich lon nhat trong cot phai.
        search_card = ctk.CTkFrame(right, corner_radius=14,
                                   border_width=1, border_color="#1D4ED8")
        search_card.pack(fill="both", expand=True)
        sh = ctk.CTkFrame(search_card, fg_color="transparent")
        sh.pack(fill="x", padx=14, pady=(8, 2))
        ctk.CTkLabel(sh, text="🔍  Tim tai lieu tren thu vien EIU",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        self.lbl_search_status = ctk.CTkLabel(sh, text="Chua tim",
            font=ctk.CTkFont(size=12), text_color=GREY)
        self.lbl_search_status.pack(side="right")
        srow = ctk.CTkFrame(search_card, fg_color="transparent")
        srow.pack(fill="x", padx=14, pady=(0, 4))
        self.ent_search = ctk.CTkEntry(srow, height=36,
            placeholder_text="Nhap ma mon (VD: BUS 328, M231) hoac ten mon...")
        self.ent_search.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.ent_search.bind("<Return>", lambda _e: self._do_search())
        self.type_filter = ctk.CTkOptionMenu(srow, width=108, height=36,
            values=["Tat ca", "De thi", "Bai giang", "Sach", "Khoa luan", "Khac"],
            command=lambda _v: self._render_search_results())
        self.type_filter.pack(side="left", padx=(0, 6))
        self.exam_filter = ctk.CTkOptionMenu(srow, width=118, height=36,
            values=["Ky thi: Tat ca", "Ky thi: Giua ky", "Ky thi: Cuoi ky"],
            command=lambda _v: self._render_search_results())
        self.exam_filter.pack(side="left", padx=(0, 6))
        self.btn_search = ctk.CTkButton(srow, text="🔍 Tim", width=64, height=36,
                                        fg_color=BLUE, command=self._do_search)
        self.btn_search.pack(side="left")
        # 1 dong chung: nut mo trinh duyet + loc nam hoc tu - den
        # (gom 2 dong cu lai de danh sach tim kiem co them cho).
        frow = ctk.CTkFrame(search_card, fg_color="transparent")
        frow.pack(fill="x", padx=14, pady=(0, 4))
        ctk.CTkButton(frow, text="🌐 Mo trang EIU", height=32,
                      fg_color="transparent", border_width=1,
                      command=self._open_browser).pack(side="left", padx=(0, 6))
        ctk.CTkButton(frow, text="↻ Lay link tu trinh duyet", height=32,
                      fg_color="transparent", border_width=1,
                      command=self._import_browser_links).pack(side="left", padx=(0, 10))
        # Loc nam hoc: tu nam - den nam (lua chon hien theo nam co trong
        # ket qua tim duoc, xem _refresh_year_options).
        ctk.CTkLabel(frow, text="Năm học từ:", font=ctk.CTkFont(size=12),
                     ).pack(side="left", padx=(0, 4))
        self.year_from_menu = ctk.CTkOptionMenu(frow, width=92, height=32,
            variable=self.year_from_var, values=["Tất cả"],
            command=lambda _v: self._render_search_results())
        self.year_from_menu.pack(side="left", padx=(0, 4))
        ctk.CTkLabel(frow, text="đến:", font=ctk.CTkFont(size=12),
                     ).pack(side="left", padx=(0, 4))
        self.year_to_menu = ctk.CTkOptionMenu(frow, width=92, height=32,
            variable=self.year_to_var, values=["Tất cả"],
            command=lambda _v: self._render_search_results())
        self.year_to_menu.pack(side="left")
        ctk.CTkLabel(search_card,
            text="Meo: bam vao dong de tick nhanh • lan chuot de cuon danh sach",
            font=ctk.CTkFont(size=11), text_color=GREY,
            justify="left").pack(anchor="w", padx=14, pady=(0, 2))
        self.search_scroll = ctk.CTkScrollableFrame(search_card, corner_radius=8, height=150)
        self._bind_wheel(self.search_scroll._parent_canvas, self.search_scroll)
        self.search_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        self._fit_scrollbar(self.search_scroll, 150)
        self.search_empty = ctk.CTkLabel(self.search_scroll,
            text="Chua co ket qua. Go ma mon roi bam Tim — VD: BUS 328",
            font=ctk.CTkFont(size=12), text_color=GREY)
        self.search_empty.pack(pady=20)
        sfoot = ctk.CTkFrame(search_card, fg_color="transparent")
        sfoot.pack(fill="x", padx=14, pady=(0, 8))
        ctk.CTkButton(sfoot, text="☑ Tick tat ca", height=32, fg_color="transparent",
                      border_width=1, command=lambda: self._set_all_search(True)).pack(side="left", padx=(0, 6))
        ctk.CTkButton(sfoot, text="Bo tick", height=32, fg_color="transparent",
                      border_width=1, command=lambda: self._set_all_search(False)).pack(side="left", padx=(0, 6))
        self.btn_add_ticked = ctk.CTkButton(sfoot, text="＋ Them muc da tick vao hang doi",
            height=32, fg_color=GREEN, command=self._add_ticked_to_queue)
        self.btn_add_ticked.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.btn_add_all = ctk.CTkButton(sfoot, text="＋ Them tat ca",
            height=32, fg_color=BLUE, command=self._add_all_to_queue)
        self.btn_add_all.pack(side="left")

    # ------------------------------------------- dai duoi: hang doi + log --
    def _build_bottom(self):
        # Dai duoi nam ngang, full chieu rong: hang doi ben trai, nhat ky
        # ben phai. De 2 the nay o day (thay vi chen trong cot phai) thi
        # danh sach TIM KIEM o tren moi co du chieu cao.
        # Pack side="bottom" de no neo o day cua so (pack theo thu tu thi
        # no lai len tren, vi body pack sau se chiem het phan giua).
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=16, pady=(0, 12))

        # Hang doi
        queue_card = ctk.CTkFrame(bottom, corner_radius=14)
        queue_card.pack(side="left", fill="both", expand=True, padx=(0, 10))
        qh = ctk.CTkFrame(queue_card, fg_color="transparent")
        qh.pack(fill="x", padx=14, pady=(8, 2))
        ctk.CTkLabel(qh, text="Hang doi tai xuong",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        self.lbl_queue_count = ctk.CTkLabel(qh, text="0 tai lieu",
            font=ctk.CTkFont(size=12), text_color=GREY)
        self.lbl_queue_count.pack(side="right")
        self.queue_scroll = ctk.CTkScrollableFrame(queue_card, corner_radius=8, height=80)
        self._bind_wheel(self.queue_scroll._parent_canvas, self.queue_scroll)
        self.queue_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._fit_scrollbar(self.queue_scroll, 80)
        self.empty_label = ctk.CTkLabel(
            self.queue_scroll,
            text="Chua co tai lieu nao. Dan link EIU vao o ben trai roi bam “＋ Them link” "
                 "hoac bam “📄 Nhap tu file .txt” de them hang loat.",
            font=ctk.CTkFont(size=13), text_color=GREY, justify="center",
            wraplength=520)
        self.empty_label.pack(expand=True, pady=20)

        # Nhat ky
        log_card = ctk.CTkFrame(bottom, corner_radius=14)
        log_card.pack(side="left", fill="both", expand=True)
        lh = ctk.CTkFrame(log_card, fg_color="transparent")
        lh.pack(fill="x", padx=14, pady=(8, 2))
        ctk.CTkLabel(lh, text="Nhat ky hoat dong",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        ctk.CTkButton(lh, text="Xoa log", width=70, height=26, fg_color="transparent",
                      border_width=1, command=lambda: self.txt_log.delete("1.0", "end")
                      ).pack(side="right")
        self.txt_log = ctk.CTkTextbox(log_card, height=64, font=("Consolas", 11))
        self.txt_log.pack(fill="x", padx=10, pady=(0, 10))
        for tag, col in [("ok", "#4ADE80"), ("err", "#F87171"),
                         ("warn", "#FBBF24"), ("info", "#93C5FD")]:
            self.txt_log.tag_config(tag, foreground=col)

    # ------------------------------------------------------------ helpers --
    def _toggle_pass(self):
        self.show_pass = not self.show_pass
        self.ent_pass.configure(show="" if self.show_pass else "•")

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

    @staticmethod
    def _fit_scrollbar(scroll_frame, height: int):
        """Thanh cuon cua CTkScrollableFrame mac dinh xin cao 200px, lam
        khung cha doi cao theo du canvas chi can ~height - day la
        nguyen nhan dai duoi (hang doi + log) tung bi bop con ~50px va
        danh sach tim kiem khong gian ra duoc. Ha thanh cuon xuong
        bang chieu cao canvas la bo cuc vua cua so."""
        scroll_frame._scrollbar.configure(height=height)

    def _on_merge_toggle(self):
        on = self.merge_var.get()
        self.ent_merged_name.configure(state="normal" if on else "disabled")
        if on:
            self.log("Da bat Gop PDF: cac file tick se tai ve roi gop thanh 1 file.", "info")
        else:
            self.log("Da tat Gop PDF: moi tai lieu tai ve 1 file rieng.", "info")

    def _open_merged_file(self):
        if self.merged_filepath and os.path.exists(self.merged_filepath):
            if sys.platform.startswith("win"):
                os.startfile(self.merged_filepath)  # noqa: S606
            else:
                import subprocess
                subprocess.Popen(["xdg-open", self.merged_filepath])

    def _browse_dir(self):
        folder = filedialog.askdirectory(initialdir=self.ent_dir.get())
        if folder:
            self.ent_dir.delete(0, "end")
            self.ent_dir.insert(0, folder)

    def _open_output_dir(self):
        out = self.ent_dir.get().strip() or DEFAULT_OUTPUT_DIR
        os.makedirs(out, exist_ok=True)
        if sys.platform.startswith("win"):
            os.startfile(out)  # noqa: S606
        else:
            import subprocess
            subprocess.Popen(["xdg-open", out])

    def log(self, msg: str, level: str = "info"):
        tag = "ok" if msg.startswith(("[OK]", "[+]")) else \
              "err" if msg.startswith("[-]") else \
              "warn" if msg.startswith("[!]") else "info"
        if level in ("ok", "err", "warn", "info"):
            tag = level
        stamp = time.strftime("%H:%M:%S")
        def _do():
            self.txt_log.insert("end", f"[{stamp}] {msg}\n", tag)
            self.txt_log.see("end")
        self.after(0, _do)

    def _set_login_pill(self, ok: bool, text: str):
        def _do():
            self.login_pill.configure(
                text=("●  " + text),
                text_color="#86EFAC" if ok else "#FCA5A5",
                fg_color="#14532D" if ok else "#3B1A1A")
        self.after(0, _do)

    # ------------------------------------------------------------ queue ----
    def _add_one_link(self):
        url = self.ent_link.get().strip()
        if not url:
            messagebox.showwarning("Chua co link", "Dan 1 link tai lieu EIU vao o tren.")
            return
        if self._add_link(url):
            self.ent_link.delete(0, "end")

    def _paste_link(self):
        try:
            content = self.clipboard_get()
        except Exception:
            return
        added = 0
        for line in content.splitlines():
            if self._add_link(line.strip()):
                added += 1
        if added == 0 and content.strip():
            self._add_link(content.strip())

    def _import_txt(self):
        path = filedialog.askopenfilename(filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        added = 0
        with open(path, encoding="utf-8") as f:
            for line in f:
                if self._add_link(line.strip()):
                    added += 1
        self.log(f"Da nhap {added} link tu {os.path.basename(path)}.", "ok" if added else "warn")

    def _add_link(self, url: str, title: str | None = None) -> bool:
        url = url.strip()
        if not url or url.startswith("#"):
            return False
        if "ir.eiu.edu.vn" not in url:
            # Khong dung popup - dan hang loat ma 1 link la se bi chan ca loat.
            # Bao do ngay trong log + dong chi tiet de user thay lien.
            self.log(f"Bo qua link khong phai EIU: {short_url(url, 80)}", "err")
            self.lbl_detail.configure(text=f"⚠ Link khong phai EIU, da bo qua: {short_url(url, 60)}")
            return False
        if any(i.url == url for i in self.items):
            self.log(f"Link da co trong hang doi: {short_url(url)}", "warn")
            return False
        item = QueueItem(url=url, handle_id=extract_handle_id(url),
                         title=title or f"Tai lieu {extract_handle_id(url)}")
        self.items.append(item)
        self._render_item(item)
        self._refresh_stats()
        self.lbl_queue_count.configure(text=f"{len(self.items)} tai lieu")
        self.lbl_detail.configure(text=f"{len(self.items)} tai lieu trong hang doi - bam BAT DAU TAI PDF de tai.")
        return True

    def _render_item(self, item: QueueItem):
        if self.empty_label is not None:
            self.empty_label.destroy()
            self.empty_label = None
        frame = ctk.CTkFrame(self.queue_scroll, corner_radius=10)
        frame.pack(fill="x", pady=4)
        item.frame = frame

        left = ctk.CTkFrame(frame, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True, padx=10, pady=8)
        title_row = ctk.CTkFrame(left, fg_color="transparent")
        title_row.pack(fill="x")
        item.title_label = ctk.CTkLabel(title_row, text=item.title,
            font=ctk.CTkFont(size=13, weight="bold"), anchor="w")
        item.title_label.pack(side="left", fill="x", expand=True)
        chip_text, chip_bg, chip_fg = STATUS_META[item.status]
        item.chip = ctk.CTkLabel(title_row, text=chip_text, font=ctk.CTkFont(size=11, weight="bold"),
                                 fg_color=chip_bg, text_color=chip_fg, corner_radius=10, padx=8, pady=2)
        item.chip.pack(side="right", padx=(8, 0))
        item.sub_label = ctk.CTkLabel(left, text=f"{item.handle_id}  •  {short_url(item.url)}",
            font=ctk.CTkFont(size=11), text_color=GREY, anchor="w")
        item.sub_label.pack(anchor="w")
        item.bar = ctk.CTkProgressBar(left, height=8)
        item.bar.pack(fill="x", pady=(6, 2))
        item.bar.set(0)
        item.pct_label = ctk.CTkLabel(left, text="Cho tai...",
            font=ctk.CTkFont(size=11), text_color=GREY, anchor="w")
        item.pct_label.pack(anchor="w")

        btns = ctk.CTkFrame(frame, fg_color="transparent")
        btns.pack(side="right", padx=10)
        item.open_btn = ctk.CTkButton(btns, text="📂 Mo file", width=84, height=30,
            fg_color="transparent", border_width=1, state="disabled",
            command=lambda it=item: self._open_item_file(it))
        item.open_btn.pack(pady=2)
        item.retry_btn = ctk.CTkButton(btns, text="↻ Tai lai", width=84, height=30,
            fg_color="transparent", border_width=1, state="disabled",
            command=lambda it=item: self._retry_item(it))
        item.retry_btn.pack(pady=2)
        ctk.CTkButton(btns, text="✕", width=84, height=30, fg_color="transparent",
                      border_width=1, text_color=RED,
                      command=lambda it=item: self._remove_item(it)).pack(pady=2)
        for w in (frame, left, title_row, item.title_label, item.sub_label,
                  item.pct_label):
            self._bind_wheel(w, self.queue_scroll)

    def _update_item(self, item: QueueItem):
        if item.frame is None:
            return
        chip_text, chip_bg, chip_fg = STATUS_META[item.status]
        def _do():
            item.title_label.configure(text=item.title)
            item.chip.configure(text=chip_text, fg_color=chip_bg, text_color=chip_fg)
            item.bar.set(max(0.0, min(1.0, item.progress)))
            if item.status == "done":
                item.pct_label.configure(
                    text=f"Xong  •  {item.size_mb:.2f} MB" if item.size_mb else "Xong")
                item.open_btn.configure(state="normal")
                item.retry_btn.configure(state="disabled")
            elif item.status == "failed":
                item.pct_label.configure(text=f"Loi: {item.error or 'khong tai duoc'}")
                item.retry_btn.configure(state="normal")
            elif item.status == "downloading":
                if item.pages_total:
                    item.pct_label.configure(
                        text=f"Dang tai trang {item.pages_done}/{item.pages_total}  •  {item.progress*100:.0f}%")
                else:
                    item.pct_label.configure(text=f"Dang tai... {item.progress*100:.0f}%")
            else:
                item.pct_label.configure(text="Cho tai...")
            sub = f"{item.handle_id}  •  {short_url(item.url)}"
            if item.filepath:
                sub = f"{os.path.basename(item.filepath)}  •  {item.handle_id}"
            item.sub_label.configure(text=sub)
        self.after(0, _do)
        self.after(0, self._refresh_stats)

    def _remove_item(self, item: QueueItem):
        if self.is_running:
            messagebox.showinfo("Dang tai", "Dang tai, khong xoa duoc. Bam Dung truoc.")
            return
        self.items.remove(item)
        if item.frame is not None:
            item.frame.destroy()
        if not self.items and self.empty_label is None:
            self.empty_label = ctk.CTkLabel(
                self.queue_scroll, text="Chua co tai lieu nao.",
                font=ctk.CTkFont(size=13), text_color=GREY)
            self.empty_label.pack(expand=True, pady=30)
        self._refresh_stats()
        self.lbl_queue_count.configure(text=f"{len(self.items)} tai lieu")

    def _clear_queue(self):
        if self.is_running:
            return
        for item in list(self.items):
            if item.frame is not None:
                item.frame.destroy()
        self.items.clear()
        self.empty_label = ctk.CTkLabel(self.queue_scroll, text="Chua co tai lieu nao.",
                                        font=ctk.CTkFont(size=13), text_color=GREY)
        self.empty_label.pack(expand=True, pady=30)
        self._refresh_stats()
        self.lbl_queue_count.configure(text="0 tai lieu")
        self.overall_bar.set(0)
        self.lbl_overall_pct.configure(text="0%")

    def _open_item_file(self, item: QueueItem):
        if item.filepath and os.path.exists(item.filepath):
            if sys.platform.startswith("win"):
                os.startfile(item.filepath)  # noqa: S606
            else:
                import subprocess
                subprocess.Popen(["xdg-open", item.filepath])

    def _retry_item(self, item: QueueItem):
        item.status = "waiting"
        item.progress = 0.0
        item.pages_done = 0
        item.pages_total = 0
        item.error = ""
        item.filepath = ""
        self._update_item(item)
        self.log(f"Da dua {item.handle_id} ve hang doi de tai lai.", "info")

    # ------------------------------------------------------------ search ---
    def _do_search(self):
        query = self.ent_search.get().strip()
        if not query:
            messagebox.showwarning("Chua nhap tu khoa", "Nhap ma mon (VD: BUS 328) hoac ten mon.")
            return
        self.btn_search.configure(state="disabled", text="Dang tim...")
        self.lbl_search_status.configure(text="Dang tim...")
        user = self.ent_user.get().strip()
        pw = self.ent_pass.get().strip()
        threading.Thread(target=self._search_thread, args=(query, user, pw),
                         daemon=True).start()

    def _search_thread(self, query, user, pw):
        try:
            dl = EIUDownloader(username=user or None, password=pw or None)
            # Dang nhap truoc neu co TK/MK de thay ca tai lieu gioi han,
            # that bai cung khong sao - tim kiem cong khai van chay duoc.
            if user and pw:
                try:
                    if dl.login(log_callback=lambda m: None):
                        self._set_login_pill(True, "Da dang nhap")
                except Exception:
                    pass
            results = dl.search_documents(query, rpp=50,
                                          log_callback=lambda m: self.log(m))
            self.search_results = results
            self.after(0, self._refresh_year_options)
            self.after(0, self._render_search_results)
            self.after(0, lambda: self.lbl_search_status.configure(
                text=f"Tim thay {len(results)} tai lieu" if results else "Khong thay tai lieu nao"))
            if not results:
                self.after(0, lambda: self.log(
                    f"Khong tim thay tai lieu nao cho '{query}'. Thu ma mon ngan hon, VD: BUS 328.", "warn"))
        finally:
            self.after(0, lambda: self.btn_search.configure(state="normal", text="🔍 Tim"))

    @staticmethod
    def _exam_of(result: dict) -> str:
        """'midterm' / 'final' / '' - theo dong 'Ky thi: ...' trong detail,
        du phong theo ma de o dau tieu de (M... = giua ky, F... = cuoi ky)."""
        detail = result.get("detail") or ""
        title = (result.get("title") or "").strip()
        if "Final" in detail or re.match(r"^F\d", title):
            return "final"
        if "Midterm" in detail or re.match(r"^M\d", title):
            return "midterm"
        return ""

    def _filtered_results(self):
        results = self.search_results
        f = self.type_filter.get() if hasattr(self, "type_filter") else "Tat ca"
        if f != "Tat ca":
            keywords = {"De thi": "Exam", "Bai giang": "Lecture",
                        "Sach": "Book", "Khoa luan": "Thes", "Khac": ""}
            if f == "Khac":
                keep = ("Exam", "Lecture", "Book", "Thes")
                results = [r for r in results
                           if not any(k in (r.get("type") or "") for k in keep)]
            else:
                kw = keywords.get(f, "")
                results = [r for r in results if kw in (r.get("type") or "")]
        exam = self.exam_filter.get() if hasattr(self, "exam_filter") else "Ky thi: Tat ca"
        if exam == "Ky thi: Giua ky":
            results = [r for r in results if self._exam_of(r) == "midterm"]
        elif exam == "Ky thi: Cuoi ky":
            results = [r for r in results if self._exam_of(r) == "final"]
        # Nam hoc: chi giu de co nam bat dau trong [tu nam, den nam].
        # De nao khong co thong tin nam thi bi loai khi da chon cu the.
        yf = self.year_from_var.get() if hasattr(self, "year_from_var") else "Tất cả"
        yt = self.year_to_var.get() if hasattr(self, "year_to_var") else "Tất cả"
        if yf != "Tất cả":
            results = [r for r in results
                       if r.get("year") is not None and r["year"] >= int(yf)]
        if yt != "Tất cả":
            results = [r for r in results
                       if r.get("year") is not None and r["year"] <= int(yt)]
        return results

    def _refresh_year_options(self):
        """Sau moi lan tim: nap lua chon nam tu ket qua that (VD: 2021-2025)."""
        years = sorted({r.get("year") for r in self.search_results if r.get("year")})
        values = ["Tất cả"] + [str(y) for y in years]
        for menu, var in ((self.year_from_menu, self.year_from_var),
                          (self.year_to_menu, self.year_to_var)):
            menu.configure(values=values)
            if var.get() not in values:
                var.set("Tất cả")

    def _render_search_results(self):
        for w in self.search_scroll.winfo_children():
            w.destroy()
        self.search_vars = []
        results = self._filtered_results()
        if not results:
            self.search_empty = ctk.CTkLabel(
                self.search_scroll,
                text="Khong co ket qua nao cho bo loc nay." if self.search_results
                     else "Chua co ket qua. Go ma mon roi bam Tim — VD: BUS 328",
                font=ctk.CTkFont(size=12), text_color=GREY)
            self.search_empty.pack(pady=20)
            self.btn_add_ticked.configure(text="＋ Them muc da tick vao hang doi")
            self.btn_add_all.configure(text="＋ Them tat ca")
            return
        self.btn_add_all.configure(text=f"＋ Them tat ca ({len(results)})")
        for r in results:
            var = ctk.BooleanVar(value=False)
            self.search_vars.append((var, r))
            row = ctk.CTkFrame(self.search_scroll, corner_radius=8)
            row.pack(fill="x", pady=3)
            cb = ctk.CTkCheckBox(row, text="", variable=var, width=24,
                                 command=self._update_add_ticked_label)
            cb.pack(side="left", padx=(8, 2), pady=8)
            txt = ctk.CTkFrame(row, fg_color="transparent")
            txt.pack(side="left", fill="x", expand=True, pady=6)
            title_lbl = ctk.CTkLabel(txt, text=r["title"],
                font=ctk.CTkFont(size=13, weight="bold"), anchor="w")
            title_lbl.pack(anchor="w")
            sub = f"{r['handle_id']}  •  {r.get('type','')}"
            if r.get("detail"):
                sub += f"  •  {r['detail']}"
            sub_lbl = ctk.CTkLabel(txt, text=sub, font=ctk.CTkFont(size=11),
                         text_color=GREY, anchor="w", wraplength=560,
                         justify="left")
            sub_lbl.pack(anchor="w")
            ctk.CTkButton(row, text="＋ Them", width=72, height=30,
                          fg_color="transparent", border_width=1,
                          command=lambda rr=r: self._add_link(rr["url"], title=rr["title"])
                          ).pack(side="right", padx=8)
            # Tick nhanh: bam vao bat cu cho nao tren dong (tru nut Them)
            # cung tick/bo tick, khoi phai nham dung o checkbox nho.
            def _toggle_row(_e=None, v=var):
                v.set(not v.get())
                self._update_add_ticked_label()
            for w in (row, txt, title_lbl, sub_lbl):
                w.bind("<Button-1>", _toggle_row)
                self._bind_wheel(w, self.search_scroll)
            self._bind_wheel(cb, self.search_scroll)
        self._update_add_ticked_label()

    def _update_add_ticked_label(self):
        n = sum(1 for v, _r in self.search_vars if v.get())
        self.btn_add_ticked.configure(
            text=f"＋ Them {n} muc da tick vao hang doi" if n else "＋ Them muc da tick vao hang doi")

    def _set_all_search(self, value: bool):
        for var, _r in self.search_vars:
            var.set(value)
        self._update_add_ticked_label()

    def _add_ticked_to_queue(self):
        picked = [r for v, r in self.search_vars if v.get()]
        if not picked:
            messagebox.showinfo("Chua tick muc nao", "Tick ☑ vao tai lieu can tai truoc.")
            return
        added = sum(1 for r in picked if self._add_link(r["url"], title=r["title"]))
        self.log(f"Da them {added}/{len(picked)} tai lieu tu ket qua tim kiem vao hang doi.", "ok")
        for var, _r in self.search_vars:
            var.set(False)
        self._update_add_ticked_label()

    def _add_all_to_queue(self):
        """Them TOAN BO ket qua dang hien (sau khi loc theo loai / ky thi /
        nam hoc) vao hang doi, khoi phai tick tung muc. Muc da co san
        trong hang doi thi bo qua, khong them trung."""
        results = self._filtered_results()
        if not results:
            messagebox.showinfo("Chua co ket qua",
                "Tim tai lieu truoc (VD: BUS 328) roi bam nut nay.")
            return
        existing = {i.url for i in self.items}
        added = 0
        for r in results:
            if r["url"] in existing:
                continue
            if self._add_link(r["url"], title=r["title"]):
                added += 1
                existing.add(r["url"])
        skipped = len(results) - added
        msg = f"Da them {added}/{len(results)} tai lieu vao hang doi."
        if skipped:
            msg += f" ({skipped} muc da co san, bo qua.)"
        self.log(msg, "ok")
        for var, _r in self.search_vars:
            var.set(False)
        self._update_add_ticked_label()

    def _open_browser(self):
        user = self.ent_user.get().strip()
        pw = self.ent_pass.get().strip()
        if not user or not pw:
            messagebox.showwarning("Thieu thong tin",
                "Nhap MSSV va mat khau o muc ① truoc de trinh duyet tu dang nhap.")
            return
        save_credentials(user, pw)
        try:
            from eiu_browser import open_eiu_browser
        except ImportError as e:
            messagebox.showerror("Thieu thu vien", f"Khong nap duoc eiu_browser.py:\n{e}")
            return
        ok, err = open_eiu_browser(user, pw)
        if ok:
            self.log("Da mo trang EIU - trinh duyet se tu dang nhap bang TK/MK da luu.", "ok")
        else:
            messagebox.showerror("Khong mo duoc trinh duyet",
                f"{err}\n\nThu: pip install pywebview\n"
                "Tren Windows can them WebView2 Runtime (thuong co san).")
            self.log(f"Khong mo duoc trinh duyet EIU: {err}", "err")

    def _import_browser_links(self):
        try:
            from eiu_browser import read_picked_links
        except ImportError as e:
            messagebox.showerror("Thieu file", f"Khong nap duoc eiu_browser.py:\n{e}")
            return
        links = read_picked_links()
        if not links:
            messagebox.showinfo("Chua co link nao",
                "Trong trinh duyet EIU, mo 1 tai lieu roi bam nut xanh "
                "“＋ Them tai lieu nay vao hang doi tai” o goc duoi phai, "
                "sau do quay lai day bam lai nut nay.")
            return
        added = sum(1 for u in links if self._add_link(u))
        self.log(f"Da lay {added}/{len(links)} link tu trinh duyet vao hang doi.", "ok")

    # ------------------------------------------------------------ login ----
    def _test_login(self):
        user = self.ent_user.get().strip()
        pw = self.ent_pass.get().strip()
        if not user or not pw:
            messagebox.showwarning("Thieu thong tin", "Nhap MSSV va mat khau truoc.")
            return
        self.btn_test_login.configure(state="disabled", text="Dang kiem tra...")
        self.login_msg.configure(text="Dang ket noi toi OpenAthens EIU...")
        threading.Thread(target=self._test_login_thread, args=(user, pw), daemon=True).start()

    def _test_login_thread(self, user, pw):
        try:
            dl = EIUDownloader(username=user, password=pw)
            ok = dl.login(log_callback=lambda m: self.log(m))
            self.login_ok = ok
            if ok:
                save_credentials(user, pw)
                self.after(0, lambda: self.login_msg.configure(
                    text="✔ Dang nhap thanh cong. Tai khoan da luu.", text_color=GREEN))
                self._set_login_pill(True, "Da dang nhap")
            else:
                self.after(0, lambda: self.login_msg.configure(
                    text="✘ Dang nhap that bai. Kiem tra lai MSSV / mat khau.", text_color=RED))
                self._set_login_pill(False, "Dang nhap that bai")
        finally:
            self.after(0, lambda: self.btn_test_login.configure(
                state="normal", text="Kiem tra dang nhap"))

    # ------------------------------------------------------------ download -
    def _start_download(self):
        if self.is_running:
            return
        user = self.ent_user.get().strip()
        pw = self.ent_pass.get().strip()
        if not user or not pw:
            messagebox.showwarning("Thieu thong tin", "Nhap MSSV va mat khau thu vien truoc.")
            return
        pending = [i for i in self.items if i.status in ("waiting", "failed")]
        if not pending:
            messagebox.showwarning("Chua co link", "Them it nhat 1 link tai lieu EIU vao hang doi.")
            return
        save_credentials(user, pw)
        # Chot tuy chon gop PDF ngay luc bam nut (doc tu UI thread cho an toan)
        self._merge_on = self.merge_var.get()
        self._merged_name = self.ent_merged_name.get().strip() or "EIU_Tai-lieu-gop.pdf"
        self._keep_singles = self.keep_singles_var.get()
        self.is_running = True
        self.stop_requested = False
        self.started_at = time.time()
        self.btn_start.configure(state="disabled", text="⏳ Dang tai...")
        self.btn_stop.configure(state="normal")
        self.overall_bar.set(0)
        self.lbl_overall.configure(text="Dang ket noi & dang nhap...")
        threading.Thread(target=self._run_thread,
                         args=(user, pw, pending, self.ent_dir.get().strip()),
                         daemon=True).start()

    def _stop_download(self):
        self.stop_requested = True
        self.lbl_overall.configure(text="Dang dung sau tai lieu hien tai...")
        self.log("Da nhan Dung - se dung sau tai lieu dang tai xong.", "warn")

    def _find_pdf_for(self, item: QueueItem, out_dir: str):
        """Tim file PDF vua tai xong theo handle_id (moi nhat trong thu muc)."""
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

    def _run_thread(self, user, pw, pending, out_dir):
        total = len(pending)
        done_count = 0
        try:
            dl = EIUDownloader(username=user, password=pw,
                               max_workers=int(self.thread_var.get()))
            self.after(0, lambda: self.lbl_overall.configure(text="Dang ket noi & dang nhap EIU..."))
            if not dl.login(log_callback=lambda m: self._log_with_parse(m, None)):
                self.after(0, lambda: self.lbl_overall.configure(text="❌ Dang nhap that bai"))
                self.after(0, lambda: messagebox.showerror(
                    "Loi dang nhap",
                    "Khong dang nhap duoc OpenAthens EIU.\nKiem tra lai MSSV / mat khau."))
                self._set_login_pill(False, "Dang nhap that bai")
                return
            self._set_login_pill(True, "Da dang nhap")
            self.login_ok = True

            for idx, item in enumerate(pending, 1):
                if self.stop_requested:
                    self.log("Da dung theo yeu cau.", "warn")
                    break
                item.status = "downloading"
                item.progress = 0.0
                item.pages_done = 0
                item.pages_total = 0
                self._update_item(item)
                self.after(0, lambda i=idx: self.lbl_overall.configure(
                    text=f"Dang tai tai lieu [{i}/{total}]..."))
                self.log(f"[{idx}/{total}] {item.url}", "info")

                def page_progress(cur, tot, it=item):
                    it.pages_done = cur
                    it.pages_total = tot
                    it.progress = (cur / tot) if tot else 0
                    self._update_item(it)

                ok = dl.download_url(
                    item.url, output_dir=out_dir,
                    log_callback=lambda m, it=item: self._log_with_parse(m, it),
                    progress_callback=page_progress,
                )
                if ok:
                    item.status = "done"
                    item.progress = 1.0
                    pdf = self._find_pdf_for(item, out_dir)
                    if pdf:
                        item.filepath = pdf
                        item.size_mb = os.path.getsize(pdf) / (1024 * 1024)
                    done_count += 1
                else:
                    item.status = "failed"
                    item.error = "khong tai duoc - xem log"
                self._update_item(item)
                overall = idx / total
                self.after(0, lambda v=overall: (
                    self.overall_bar.set(v),
                    self.lbl_overall_pct.configure(text=f"{v*100:.0f}%")))
                self.after(0, lambda d=done_count, t=total: self.lbl_detail.configure(
                    text=f"Da xong {d}/{t} tai lieu  •  {time.time()-self.started_at:.0f}s"))

            # --- Gop thanh 1 file PDF (chi khi user bat switch o tren) ---
            merged_path = ""
            if getattr(self, "_merge_on", False) and done_count:
                singles = [it.filepath for it in pending
                           if it.status == "done" and it.filepath
                           and os.path.exists(it.filepath)]
                if singles:
                    name = getattr(self, "_merged_name", "EIU_Tai-lieu-gop.pdf")
                    if not name.lower().endswith(".pdf"):
                        name += ".pdf"
                    name = sanitize_filename(name, max_length=120)
                    merged_path = os.path.join(out_dir, name)
                    base, ext = os.path.splitext(merged_path)
                    n = 1
                    while os.path.exists(merged_path):
                        n += 1
                        merged_path = f"{base} ({n}){ext}"
                    self.after(0, lambda: self.lbl_overall.configure(
                        text="Dang gop cac file thanh 1 file PDF..."))
                    if merge_pdfs(singles, merged_path,
                                  log_callback=lambda m: self.log(m)):
                        self.merged_filepath = merged_path
                        self.after(0, lambda: self.btn_open_merged.configure(state="normal"))
                        if not getattr(self, "_keep_singles", False):
                            for p in singles:
                                try:
                                    os.remove(p)
                                except Exception:
                                    pass
                            self.log("Da xoa cac file le, chi giu file gop.", "info")
                    else:
                        merged_path = ""

            self.after(0, lambda: self.lbl_overall.configure(
                text=f"🎉 Hoan thanh: {done_count}/{total} tai lieu"
                     + ("  •  Da gop 1 file PDF" if merged_path else "")))
            self.after(0, lambda: self.lbl_detail.configure(
                text=f"File gop: {merged_path}" if merged_path else f"File PDF luu tai: {out_dir}"))
            self.log(f"Hoan tat: {done_count}/{total} tai lieu.", "ok" if done_count == total else "warn")
            if done_count:
                done_msg = f"Da tai thanh cong {done_count}/{total} tai lieu!\n{out_dir}"
                if merged_path:
                    done_msg = (f"Da tai {done_count} tai lieu va gop thanh 1 file:\n"
                                f"{merged_path}")
                self.after(0, lambda m=done_msg: messagebox.showinfo("Tai hoan tat", m))
                if self.auto_open_var.get():
                    self.after(0, self._open_output_dir)
        except Exception as e:  # noqa: BLE001
            self.log(f"Loi phat sinh: {e}", "err")
            self.log(traceback.format_exc(), "err")
        finally:
            self.is_running = False
            self.after(0, lambda: self.btn_start.configure(
                state="normal", text="▶  BAT DAU TAI PDF"))
            self.after(0, lambda: self.btn_stop.configure(state="disabled"))

    def _log_with_parse(self, msg: str, item: QueueItem | None):
        """Ghi log + boc tieu de / so trang tu log cua eiu_downloader."""
        self.log(msg)
        if item is None:
            return
        m = re.search(r"Tieu de:\s*(.+)", msg)
        if m and m.group(1).strip() not in ("Tai lieu EIU",):
            item.title = m.group(1).strip()
            self._update_item(item)
        m = re.search(r"gom (\d+) trang", msg)
        if m:
            item.pages_total = int(m.group(1))
            self._update_item(item)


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
            messagebox.showerror("Loi chuong trinh",
                f"Xay ra loi khi chay giao dien:\n{e}\n\nXem chi tiet tai gui_error.log")
        except Exception:
            print(e)


if __name__ == "__main__":
    main()

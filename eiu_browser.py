"""
Cua so trinh duyet EIU nhung trong app (pywebview - Edge WebView2 tren Windows).

- Mo trang chu ir.eiu.edu.vn, tu dong dang nhap bang TK/MK nguoi dung da nhap
  trong UI chinh (TK/MK da duoc luu vao config.json de lan sau khoi nhap lai).
- Luong dang nhap: mo /login/oa/dologin.jsp -> chuyen toi trang OpenAthens,
  JS se dien username/password roi bam Dang nhap. Neu trang hien form
  DSpace (/password-login) thi dien login_email/login_password.
- Tren trang chi tiet tai lieu (/handle/EIU/...) se hien nut noi
  "＋ Them tai lieu nay vao hang doi tai" - bam la link duoc ghi vao file
  browser_picked_links.txt, ben UI chinh bam "Lay link tu trinh duyet"
  de dua vao hang doi (khong can copy-paste thu cong).

Neu chua cai pywebview:  pip install pywebview
Tren Windows can WebView2 Runtime (Windows 10/11 thuong co san).
"""

import json
import os
import threading

BASE_URL = "https://ir.eiu.edu.vn"
LOGIN_URL = f"{BASE_URL}/login/oa/dologin.jsp?redirecturi=/"
QUEUE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "browser_picked_links.txt")


def build_autofill_js(username: str, password: str) -> str:
    """JS dien TK/MK vao form dang nhap (OpenAthens hoac DSpace) roi submit.

    Chi tu submit 1 lan cho moi trang (co window.__eiu_autologin_done),
    va chi khi ca 2 o deu co gia tri sau khi dien.
    """
    u = json.dumps(username or "")
    p = json.dumps(password or "")
    return f"""
(function() {{
  if (window.__eiu_autologin_done) return;
  var user = document.querySelector('input[name="username"]')
          || document.querySelector('input[name="login_email"]')
          || document.querySelector('input[type="text"][id*="user" i]')
          || document.querySelector('input[type="text"][id*="login" i]');
  var pass = document.querySelector('input[name="password"]')
          || document.querySelector('input[name="login_password"]')
          || document.querySelector('input[type="password"]');
  if (!user || !pass) return;
  if (!user.value) {{
    user.value = {u};
    user.dispatchEvent(new Event('input', {{bubbles: true}}));
    user.dispatchEvent(new Event('change', {{bubbles: true}}));
  }}
  if (!pass.value) {{
    pass.value = {p};
    pass.dispatchEvent(new Event('input', {{bubbles: true}}));
    pass.dispatchEvent(new Event('change', {{bubbles: true}}));
  }}
  if (user.value && pass.value) {{
    window.__eiu_autologin_done = true;
    setTimeout(function() {{
      var form = user.closest('form') || pass.closest('form');
      if (form) form.submit();
    }}, 600);
  }}
}})();
"""


def build_handle_button_js() -> str:
    """JS them nut 'Them vao hang doi tai' tren trang chi tiet /handle/."""
    return """
(function() {
  if (!/\\/handle\\//.test(location.pathname)) return;
  if (document.getElementById('eiu-add-queue-btn')) return;
  var btn = document.createElement('button');
  btn.id = 'eiu-add-queue-btn';
  btn.textContent = '＋ Thêm tài liệu này vào hàng đợi tải';
  btn.style.cssText = 'position:fixed;right:18px;bottom:18px;z-index:99999;'
    + 'background:#16A34A;color:#fff;border:none;border-radius:10px;'
    + 'padding:12px 16px;font-size:15px;font-weight:700;cursor:pointer;'
    + 'box-shadow:0 4px 16px rgba(0,0,0,.35);';
  btn.onclick = function() {
    pywebview.api.add_link(location.href).then(function(ok) {
      btn.textContent = ok ? '✔ Đã thêm vào hàng đợi!' : '✘ Thêm thất bại';
      btn.style.background = ok ? '#0057B8' : '#DC2626';
    });
  };
  document.body.appendChild(btn);
})();
"""


class _Api:
    """Cau noi JS -> Python: ghi link duoc chon tu trinh duyet vao file."""

    def add_link(self, url):
        try:
            url = (url or "").strip()
            if "ir.eiu.edu.vn" not in url:
                return False
            existing = set()
            if os.path.exists(QUEUE_FILE):
                with open(QUEUE_FILE, encoding="utf-8") as f:
                    existing = {line.strip() for line in f if line.strip()}
            if url in existing:
                return True
            with open(QUEUE_FILE, "a", encoding="utf-8") as f:
                f.write(url + "\n")
            return True
        except Exception:
            return False


def read_picked_links():
    """Doc + xoa file link da chon tu trinh duyet. Tra ve list URL."""
    if not os.path.exists(QUEUE_FILE):
        return []
    with open(QUEUE_FILE, encoding="utf-8") as f:
        links = [line.strip() for line in f if line.strip()]
    try:
        os.remove(QUEUE_FILE)
    except Exception:
        pass
    return links


def open_eiu_browser(username: str, password: str):
    """Mo cua so trinh duyet EIU (chay thread rieng, khong chan UI chinh).

    Tra ve (True, "") neu mo duoc, (False, ly do) neu thieu pywebview/WebView2.
    """
    try:
        import webview
    except ImportError:
        return False, "Chua cai pywebview. Chay: pip install pywebview"
    api = _Api()
    autofill = build_autofill_js(username, password)
    handle_btn = build_handle_button_js()

    def _run():
        try:
            window = webview.create_window(
                "EIU Library - ir.eiu.edu.vn (tu dong dang nhap)",
                LOGIN_URL, width=1100, height=780, js_api=api)
            # Moi lan tai xong trang: dien TK/MK (neu la trang login)
            # + gan nut them vao hang doi (neu la trang /handle/).
            def _on_loaded():
                try:
                    window.evaluate_js(autofill)
                    window.evaluate_js(handle_btn)
                except Exception:
                    pass
            window.events.loaded += _on_loaded
            webview.start()
        except Exception as e:
            print(f"[eiu_browser] Loi mo trinh duyet: {e}")

    threading.Thread(target=_run, daemon=True).start()
    return True, ""

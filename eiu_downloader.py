"""
EIU Library PDF Downloader (Tự động tải tài liệu từ Thư viện EIU - ir.eiu.edu.vn)
Tác giả: Nguyễn Quốc Hưng
"""

import os
import re
import io
import sys
import time
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin, parse_qs, urlparse

# Hỗ trợ hiển thị tiếng Việt và Unicode trên Windows console
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

import json
import requests
from bs4 import BeautifulSoup
from PIL import Image

BASE_URL = "https://ir.eiu.edu.vn"
LOGIN_URL = f"{BASE_URL}/login/oa/dologin.jsp?redirecturi=/"


def _base_dir():
    """Thu muc co dinh cua app: ben canh file exe khi chay ban exe
    (sys.frozen), ben canh file .py khi chay bang Python. Can thiet
    vi ban exe PyInstaller onefile giai nen vao thu muc tam _MEIPASS
    (moi lan chay la mot thu muc khac) nen file tai ve / config ma
    de o do se bien mat sau khi tat app."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DEFAULT_OUTPUT_DIR = os.path.join(_base_dir(), "tai_lieu_pdf")
CONFIG_PATH = os.path.join(_base_dir(), "config.json")


def load_saved_credentials():
    """Đọc tài khoản mật khẩu lưu ở file config.json cục bộ"""
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("username", ""), data.get("password", "")
        except Exception:
            pass
    return "", ""


def save_credentials(username: str, password: str):
    """Lưu tài khoản mật khẩu vào config.json cục bộ để lần sau không cần nhập lại"""
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"username": username, "password": password}, f, indent=4)
    except Exception:
        pass


def sanitize_filename(name: str, max_length: int = 150) -> str:
    """Loại bỏ ký tự không hợp lệ cho tên file trên Windows/Linux"""
    clean = re.sub(r'[\\/*?:"<>|]', '_', name)
    clean = re.sub(r'\s+', ' ', clean).strip(' ._')
    if len(clean) > max_length:
        clean = clean[:max_length].rstrip(' ._')
    return clean or "Tai_Lieu_EIU"


class EIUDownloader:
    def __init__(self, username: str = None, password: str = None, max_workers: int = 6):
        saved_user, saved_pass = load_saved_credentials()
        self.username = username or saved_user
        self.password = password or saved_pass
        self.max_workers = max_workers
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': (
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/120.0.0.0 Safari/537.36'
            ),
            'Accept-Language': 'vi,en-US;q=0.9,en;q=0.8',
        })
        self.is_logged_in = False

    def login(self, log_callback=None) -> bool:
        """Thực hiện đăng nhập qua hệ thống OpenAthens SAML của trường EIU"""
        def log(msg):
            if log_callback:
                log_callback(msg)
            else:
                try:
                    print(msg)
                except Exception:
                    print(msg.encode('ascii', 'replace').decode('ascii'))

        log("[*] Đang kết nối tới cổng đăng nhập EIU (OpenAthens)...")
        try:
            r1 = self.session.get(LOGIN_URL, timeout=20, allow_redirects=True)
            if r1.status_code != 200:
                log(f"[-] Không thể truy cập trang đăng nhập (HTTP {r1.status_code})")
                return False

            soup = BeautifulSoup(r1.text, 'html.parser')
            form = soup.find('form')
            if not form:
                # Có thể đã có session đăng nhập hợp lệ
                if "mydspace" in r1.url or "profile" in r1.text:
                    self.is_logged_in = True
                    log("[+] Đã đăng nhập sẵn từ phiên trước!")
                    return True
                log("[-] Không tìm thấy form đăng nhập OpenAthens!")
                return False

            action = form.get('action') or r1.url
            if not action.startswith('http'):
                action = urljoin(r1.url, action)

            data = {}
            for inp in form.find_all('input'):
                name = inp.get('name')
                if not name:
                    continue
                val = inp.get('value', '')
                if name == 'username':
                    val = self.username
                elif name == 'password':
                    val = self.password
                data[name] = val

            log(f"[*] Đang xác thực tài khoản: {self.username}...")
            r2 = self.session.post(action, data=data, timeout=20, allow_redirects=True)

            # Kiểm tra xem có nhận được SAMLResponse để chuyển về DSpace không
            if 'SAMLResponse' in r2.text:
                soup2 = BeautifulSoup(r2.text, 'html.parser')
                saml_form = soup2.find('form')
                saml_action = saml_form.get('action') if saml_form else f"{BASE_URL}/login/oa/acs.jsp"
                saml_data = {}
                for inp in (saml_form.find_all('input') if saml_form else []):
                    n = inp.get('name')
                    if n:
                        saml_data[n] = inp.get('value', '')

                r3 = self.session.post(saml_action, data=saml_data, timeout=20, allow_redirects=True)
                final_resp = r3
            else:
                final_resp = r2

            # Kiểm tra trạng thái đã đăng nhập
            r_check = self.session.get(f"{BASE_URL}/mydspace", timeout=15)
            if "Edit Profile" in r_check.text or "mydspace" in r_check.url or "Đăng xuất" in r_check.text or "logout" in r_check.text.lower():
                self.is_logged_in = True
                log("[+] Đăng nhập thư viện EIU thành công!")
                return True
            else:
                log("[-] Đăng nhập thất bại! Vui lòng kiểm tra lại tài khoản hoặc mật khẩu.")
                return False

        except Exception as e:
            log(f"[-] Lỗi khi đăng nhập: {e}")
            return False

    def get_document_meta(self, item_url: str):
        """Lấy thông tin tài liệu từ trang handle (tiêu đề, các link xem online)"""
        r = self.session.get(item_url, timeout=20)
        if r.status_code != 200:
            return None, []

        soup = BeautifulSoup(r.text, 'html.parser')
        
        # Tiêu đề
        title = None
        meta_title = soup.find('meta', attrs={'name': ['DC.title', 'citation_title']})
        if meta_title and meta_title.get('content'):
            title = meta_title['content'].strip()
        if not title:
            h2 = soup.find('h2', class_='ds-div-head')
            if h2:
                title = h2.get_text(strip=True)
        if not title:
            title_tag = soup.find('title')
            title = title_tag.get_text(strip=True) if title_tag else "Document"

        # Lấy tất cả link viewer / view online
        viewer_links = []
        for a in soup.find_all('a', href=True):
            href = a['href']
            if '/viewer/' in href or 'simple_document.php' in href:
                full_viewer_url = urljoin(BASE_URL, href)
                if full_viewer_url not in viewer_links:
                    viewer_links.append(full_viewer_url)

        return title, viewer_links

    def download_viewer_document(self, viewer_url: str, output_path: str, log_callback=None, progress_callback=None) -> bool:
        """Tải các trang từ viewer FlowPaper và xuất ra file PDF"""
        def log(msg):
            if log_callback:
                log_callback(msg)
            else:
                print(msg)

        r_viewer = self.session.get(viewer_url, timeout=20)
        if r_viewer.status_code != 200:
            log(f"[-] Khong mo duoc trang viewer: {viewer_url} (HTTP {r_viewer.status_code})")
            return False

        # Phân tích thông tin tài liệu từ script FlowPaper
        # 1. Số trang (numPages)
        m_pages = re.search(r'var\s+numPages\s*=\s*(\d+)', r_viewer.text)
        num_pages = int(m_pages.group(1)) if m_pages else 0

        # 2. doc ID
        m_doc = re.search(r'var\s+startDocument\s*=\s*[\"\']([^\"\']+)[\"\']', r_viewer.text)
        if not m_doc:
            m_doc = re.search(r'doc=([a-zA-Z0-9_-]+)', r_viewer.url)
        doc_id = m_doc.group(1) if m_doc else ""

        # 3. subfolder
        m_sub = re.search(r'subfolder=([^\"\'&]+)', r_viewer.text)
        if not m_sub:
            m_sub = re.search(r'subfolder=([^\"\'&]+)', r_viewer.url)
        subfolder = m_sub.group(1) if m_sub else ""

        if not doc_id or not subfolder or num_pages <= 0:
            log(f"[-] Khong phan tich duoc thong so tai lieu (doc={doc_id}, pages={num_pages})")
            return False

        log(f"[+] Tim thay tai lieu gom {num_pages} trang. Dang tai song song...")

        def fetch_page(p_num):
            url = f"{BASE_URL}/viewer/services/view.php?doc={doc_id}&format=png&page={p_num}&subfolder={subfolder}"
            for retry in range(3):
                try:
                    res = self.session.get(url, timeout=25)
                    if res.status_code == 200 and len(res.content) > 1000:
                        return p_num, res.content
                except Exception:
                    time.sleep(1)
            return p_num, None

        page_data = {}
        completed_count = 0

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_page = {executor.submit(fetch_page, p): p for p in range(1, num_pages + 1)}
            for future in as_completed(future_to_page):
                p_num, content = future.result()
                if content:
                    page_data[p_num] = content
                completed_count += 1
                if progress_callback:
                    progress_callback(completed_count, num_pages)

        if len(page_data) < num_pages:
            missing = set(range(1, num_pages + 1)) - set(page_data.keys())
            log(f"[!] Canh bao: Tai duoc {len(page_data)}/{num_pages} trang (Thieu: {sorted(missing)})")

        if not page_data:
            log("[-] Khong tai duoc trang nao cua tai lieu!")
            return False

        # Chuyển đổi thành PDF bằng Pillow
        log(f"[*] Dang dong goi {len(page_data)} trang vao file PDF: {os.path.basename(output_path)} ...")
        images = []
        for p in range(1, num_pages + 1):
            if p in page_data:
                try:
                    img = Image.open(io.BytesIO(page_data[p])).convert('RGB')
                    images.append(img)
                except Exception as e:
                    log(f"[!] Loi doc anh trang {p}: {e}")

        if not images:
            log("[-] Khong the nen hinh anh vao PDF!")
            return False

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        images[0].save(
            output_path,
            save_all=True,
            append_images=images[1:],
            resolution=100.0,
            quality=95
        )
        file_size_mb = os.path.getsize(output_path) / (1024 * 1024)
        log(f"[OK] Da luu thanh cong: {output_path} ({file_size_mb:.2f} MB)")
        return True

    def download_url(self, raw_url: str, output_dir: str = DEFAULT_OUTPUT_DIR, log_callback=None, progress_callback=None) -> bool:
        """Xử lý tải một URL bất kỳ (có thể là link handle hoặc link viewer)"""
        def log(msg):
            if log_callback:
                log_callback(msg)
            else:
                print(msg)

        if not self.is_logged_in:
            if not self.login(log_callback=log_callback):
                return False

        url = raw_url.strip()
        if not url:
            return False

        log(f"\n" + "=" * 50)
        log(f"[*] Dang xu ly: {url}")

        # Trường hợp 1: Link trực tiếp tới viewer (simple_document.php hoặc /viewer/?bitsid=)
        if "viewer" in url:
            safe_name = f"EIU_Viewer_Doc_{int(time.time())}"
            output_path = os.path.join(output_dir, f"{safe_name}.pdf")
            return self.download_viewer_document(url, output_path, log_callback=log_callback, progress_callback=progress_callback)

        # Trường hợp 2: Link handle (ví dụ: https://ir.eiu.edu.vn/handle/EIU/4251)
        if "handle" in url:
            match_id = re.search(r'handle/(?:EIU/)?(\d+)', url)
            handle_suffix = match_id.group(1) if match_id else "unknown"

            title, viewer_links = self.get_document_meta(url)
            log(f"[*] Tieu de: {title or 'Tai lieu EIU'}")

            if not viewer_links:
                # Thử tự ghép đường dẫn viewer nếu không parse được qua HTML
                log("[!] Khong thay nut View Online truc tiep, dang tim bitstream...")
                r = self.session.get(url, timeout=15)
                m_bit = re.search(r'bitstream-id=([a-zA-Z0-9-]+)', r.text)
                if m_bit:
                    viewer_links = [f"{BASE_URL}/viewer/?bitsid={m_bit.group(1)}"]

            if not viewer_links:
                log("[-] Khong tim thay tai lieu View Online cho link nay.")
                return False

            success_any = False
            for idx, v_link in enumerate(viewer_links):
                safe_title = sanitize_filename(title or f"EIU_{handle_suffix}")
                if len(viewer_links) > 1:
                    filename = f"{safe_title} - Phan_{idx + 1} [EIU_{handle_suffix}].pdf"
                else:
                    filename = f"{safe_title} [EIU_{handle_suffix}].pdf"
                output_path = os.path.join(output_dir, filename)

                ok = self.download_viewer_document(
                    v_link, output_path,
                    log_callback=log_callback,
                    progress_callback=progress_callback
                )
                if ok:
                    success_any = True

            return success_any

        # Không khớp định dạng quen thuộc
        log(f"[!] Link khong dung dinh dang EIU quen thuoc: {url}")
        return False

    def download_batch(self, urls: list, output_dir: str = DEFAULT_OUTPUT_DIR, log_callback=None, overall_progress_callback=None):
        """Tải một danh sách hàng loạt URL"""
        def log(msg):
            if log_callback:
                log_callback(msg)
            else:
                print(msg)

        if not self.is_logged_in:
            if not self.login(log_callback=log_callback):
                log("[-] Khong the dang nhap. Dung xu ly.")
                return

        total = len(urls)
        log(f"[*] Bat dau tai hang loat {total} tai lieu vao thu muc: {output_dir}")
        success_count = 0

        for i, url in enumerate(urls, 1):
            log(f"\n[{i}/{total}] Dang xu ly link {i}...")
            ok = self.download_url(url, output_dir=output_dir, log_callback=log_callback)
            if ok:
                success_count += 1
            if overall_progress_callback:
                overall_progress_callback(i, total)

        log("\n" + "=" * 50)
        log(f"[OK] DA HOAN TAT: Tai thanh cong {success_count}/{total} tai lieu!")
        log(f"[*] Thu muc chua file: {output_dir}")

    def search_documents(self, query: str, rpp: int = 50, log_callback=None,
                         max_pages: int = 20):
        """Tim tai lieu tren EIU theo ma mon (VD: BUS 328) hoac ten mon.

        Lay HET tat ca cac trang ket qua (phan trang start=0, rpp, 2*rpp...)
        chu khong chi trang dau - VD: BUS 328 co hon 20 tai lieu thi van
        lay du. Dung khi het trang (trang tra ve it hon rpp muc, hoac
        khong co muc moi) hoac het max_pages (mac dinh 20 trang).
        Dung chinh session da dang nhap (neu co) de thay ca tai lieu chi
        hien khi dang nhap; neu chua dang nhap thi van tim duoc muc cong khai.
        Tra ve list dict: {title, url, handle_id, type, detail}
        """
        def log(msg):
            if log_callback:
                log_callback(msg)
            else:
                print(msg)

        query = (query or "").strip()
        if not query:
            return []
        url = f"{BASE_URL}/simple-search"
        log(f"[*] Dang tim '{query}' tren thu vien EIU (lay het cac trang)...")
        results, seen = [], set()
        start = 0
        for page in range(1, max_pages + 1):
            try:
                r = self.session.get(
                    url, params={"query": query, "rpp": rpp, "start": start},
                    timeout=20)
            except Exception as e:
                log(f"[-] Loi khi tim kiem (trang {page}): {e}")
                break
            if r.status_code != 200:
                log(f"[-] Tim kiem that bai (HTTP {r.status_code})")
                break
            soup = BeautifulSoup(r.text, 'html.parser')
            blocks = soup.select("div.browse-list-content")
            new_on_page = 0
            for block in blocks:
                a = block.select_one("div.browse-titles a[href*='/handle/']")
                if not a:
                    continue
                href = a.get('href', '')
                full_url = urljoin(BASE_URL, href)
                if full_url in seen:
                    continue
                seen.add(full_url)
                new_on_page += 1
                title_el = a.find('strong')
                title = (title_el.get_text(strip=True) if title_el
                         else a.get_text(strip=True))
                type_el = block.select_one("div.browse-type")
                doc_type = type_el.get_text(strip=True) if type_el else ""
                details = []
                for sel in ("div.browse-date-scholastic", "div.browse-semester",
                            "div.browse-semester-term", "div.browse-examcode",
                            "div.browse-author", "div.browse-date"):
                    el = block.select_one(sel)
                    if el:
                        t = el.get_text(" ", strip=True)
                        if t:
                            details.append(t)
                m = re.search(r'handle/(?:EIU/)?(\d+)', href)
                # Nam hoc bat dau, VD: "Academic year: 2023-2024" hay
                # "Nam hoc: 2023-2024" -> 2023 (de loc tu nam - den nam).
                m_year = re.search(r"(\d{4})\s*-\s*(\d{4})", " ".join(details))
                year = int(m_year.group(1)) if m_year else None
                results.append({
                    "title": title or "Tai lieu EIU",
                    "url": full_url,
                    "handle_id": f"EIU_{m.group(1)}" if m else "EIU",
                    "type": doc_type,
                    "detail": "  •  ".join(details),
                    "year": year,
                })
            log(f"[*] Trang {page}: +{new_on_page} tai lieu (tong {len(results)})")
            # Het trang: trang cuoi co it tai lieu MOI hon rpp (dung so muc
            # moi sau khi khu trung, vi HTML tra ve moi muc 2 lan), hoac
            # khong co muc moi nao.
            if new_on_page < rpp:
                break
            start += rpp
        log(f"[+] Tim thay {len(results)} tai lieu cho '{query}'.")
        return results


def merge_pdfs(pdf_paths: list, output_path: str, log_callback=None) -> bool:
    """Gop nhieu file PDF thanh 1 file, giu nguyen thu tu trong list.

    Can pypdf (pip install pypdf). Tra ve True neu gop xong.
    """
    def log(msg):
        if log_callback:
            log_callback(msg)
        else:
            print(msg)

    pdf_paths = [p for p in pdf_paths if p and os.path.exists(p)]
    if not pdf_paths:
        log("[-] Khong co file PDF nao de gop.")
        return False
    if len(pdf_paths) == 1:
        # Chi 1 file thi copy thanh file gop cho dong nhat
        import shutil
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        shutil.copyfile(pdf_paths[0], output_path)
        log(f"[OK] Chi 1 tai lieu, da luu: {output_path}")
        return True
    try:
        from pypdf import PdfWriter
    except ImportError:
        log("[-] Thieu thu vien pypdf. Chay: pip install pypdf")
        return False
    try:
        writer = PdfWriter()
        total_pages = 0
        for p in pdf_paths:
            reader_pages = 0
            # PdfWriter.append tu dong dem so trang
            writer.append(p)
            try:
                from pypdf import PdfReader
                reader_pages = len(PdfReader(p).pages)
            except Exception:
                reader_pages = 0
            total_pages += reader_pages
            log(f"[*] Da gop: {os.path.basename(p)} ({reader_pages} trang)")
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "wb") as f:
            writer.write(f)
        writer.close()
        size_mb = os.path.getsize(output_path) / (1024 * 1024)
        log(f"[OK] Da gop {len(pdf_paths)} file ({total_pages} trang) -> "
            f"{output_path} ({size_mb:.2f} MB)")
        return True
    except Exception as e:
        log(f"[-] Loi khi gop PDF: {e}")
        return False


def main():
    saved_user, saved_pass = load_saved_credentials()
    parser = argparse.ArgumentParser(description="Tự động tải PDF tài liệu thư viện EIU (ir.eiu.edu.vn)")
    parser.add_argument("urls", nargs="*", help="Danh sách link tài liệu (cách nhau bởi dấu cách)")
    parser.add_argument("-f", "--file", help="File txt chứa danh sách link (mỗi dòng 1 link)")
    parser.add_argument("-u", "--username", default=saved_user, help="Tài khoản đăng nhập (mặc định lấy từ config)")
    parser.add_argument("-p", "--password", default=saved_pass, help="Mật khẩu đăng nhập (mặc định lấy từ config)")
    parser.add_argument("-o", "--output", default=DEFAULT_OUTPUT_DIR, help="Thư mục lưu PDF")

    args = parser.parse_args()

    # Lưu lại nếu người dùng truyền username/pass mới
    if args.username and args.password:
        save_credentials(args.username, args.password)

    links = []
    if args.urls:
        links.extend(args.urls)

    if args.file:
        if os.path.exists(args.file):
            with open(args.file, "r", encoding="utf-8") as f:
                for line in f:
                    url = line.strip()
                    if url and not url.startswith("#"):
                        links.append(url)
        else:
            print(f"❌ Không tìm thấy file: {args.file}")
            sys.exit(1)

    # Nếu không truyền argument nào qua CLI, vào chế độ tương tác
    if not links:
        print("=" * 60)
        print("        CÔNG CỤ TỰ ĐỘNG TẢI TÀI LIỆU THƯ VIỆN EIU")
        print("=" * 60)
        print(f"Tài khoản sử dụng: {args.username}")
        print("Nhập danh sách link cần tải (mỗi dòng 1 link).")
        print("Nhấn Enter ở một dòng trống hoặc gõ 'done' để bắt đầu tải:\n")

        while True:
            try:
                line = input().strip()
                if not line or line.lower() == 'done':
                    break
                links.append(line)
            except (EOFError, KeyboardInterrupt):
                break

    if not links:
        print("⚠️ Không có link nào được cung cấp. Đang thoát.")
        return

    downloader = EIUDownloader(username=args.username, password=args.password)
    downloader.download_batch(links, output_dir=args.output)


if __name__ == "__main__":
    main()

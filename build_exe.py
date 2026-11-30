"""Build exe tren GitHub Actions (Windows) - chay: python build_exe.py
1. Cython-bien dich 3 module chinh thanh .pyd: eiu_downloader, eiu_browser,
   gui_modern. Trong exe se khong con source .py doc duoc - ban be giai
   nen exe bang tool thong thuong se khong lay duoc source dang Python
   (chi con ma may .pyd, muon doc phai dich nguoc ma may, kho hon rat
   nhieu). Luu y that: khong co cach nao chong lay source 100% - exe
   nao cung co the bi phan tich, day la muc bao ve thuc te nhat.
2. Xoa .py goc, chay PyInstaller (onefile, windowed - khong hien
   cua so console).
Neu buoc Cython loi thi dung lai ngay, khong build ban exe khong ma hoa.
"""
import glob
import os
import subprocess
import sys

MODULES = ["eiu_downloader", "eiu_browser", "gui_modern"]
EXE_NAME = "EIU-Library-Downloader"


def run(cmd):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run(cmd, check=True)


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    # 1. Cython -> .pyd
    run([sys.executable, "setup_cython.py"])
    for m in MODULES:
        pyd = glob.glob(f"{m}.*.pyd") + glob.glob(f"{m}.pyd")
        if not pyd:
            print(f"LOI: khong tao duoc {m}.pyd", file=sys.stderr)
            sys.exit(1)
        print(f"OK: {pyd[0]}", flush=True)
    # 2. Xoa .py goc de PyInstaller chi dong goi .pyd
    for m in MODULES:
        os.remove(f"{m}.py")
    # 3. PyInstaller
    cmd = [sys.executable, "-m", "PyInstaller", "--onefile", "--windowed",
           "--name", EXE_NAME,
           "--collect-all", "customtkinter",
           "--collect-all", "webview",
           "--hidden-import", "eiu_downloader",
           "--hidden-import", "eiu_browser",
           "--hidden-import", "requests",
           "--hidden-import", "bs4",
           "--hidden-import", "PIL",
           "--hidden-import", "PIL.ImageTk",
           "--hidden-import", "pypdf",
           "--hidden-import", "clr",
           "--hidden-import", "darkdetect",
           "--hidden-import", "packaging",
           "--add-data", "version.txt;.",
           "--add-data", "assets;assets",
           "--clean", "--noconfirm", "run.py"]
    run(cmd)
    exe = os.path.join("dist", EXE_NAME + ".exe")
    if not os.path.exists(exe):
        print("LOI: khong thay file exe sau khi build", file=sys.stderr)
        sys.exit(1)
    print(f"OK: {exe} ({os.path.getsize(exe) / 1024 / 1024:.1f} MB)", flush=True)


if __name__ == "__main__":
    main()

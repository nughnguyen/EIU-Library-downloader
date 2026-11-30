"""Bien dich cac module chinh thanh .pyd (Cython) de source khong con
o dang .py doc duoc trong ban exe. Chi dung trong build_exe.py."""
from setuptools import Extension, setup
from Cython.Build import cythonize

setup(
    name="eiu-library-downloader-cython",
    ext_modules=cythonize(
        [Extension(m, [f"{m}.py"]) for m in
         ("eiu_downloader", "eiu_browser", "gui_modern")],
        language_level=3,
    ),
    script_args=["build_ext", "--inplace"],
)

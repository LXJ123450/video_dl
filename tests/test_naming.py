"""Task 3 测试：Windows 文件名清洗。"""

from src.core import naming


def test_illegal_chars_replaced():
    assert naming.sanitize_filename('a/b\\c:d*e?f"g<h>i|j') == "a_b_c_d_e_f_g_h_i_j"


def test_long_title_keeps_length_budget():
    out = naming.sanitize_filename("标" * 300)
    assert len(out) <= 120


def test_empty_title_falls_back():
    assert naming.sanitize_filename("   ") == "video"


def test_trailing_dot_and_space_removed():
    assert naming.sanitize_filename("  标题.  ") == "标题"


def test_outtmpl_contains_outdir():
    assert naming.build_outtmpl(r"D:\视频").startswith("D:")

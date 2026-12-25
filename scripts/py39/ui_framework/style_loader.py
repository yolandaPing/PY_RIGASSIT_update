# -*- coding: utf-8 -*-
# .FileName:style_loader
# .@Author : Yolanda Ping (You P)
# .Date....: 2026-12-25
"""统一的 style.qss 加载入口。

新窗口接入样式只需两步：
    from ui_framework.style_loader import apply_style
    ...
    apply_style(self)   # __init__ 里 _build_ui() 之后调用
"""
import io
import os
import sys

try:
    from saveRootPath import scripts_dir
except ImportError:
    scripts_dir = None

__all__ = ["apply_style", "load_style_qss", "qss_path"]

_WARNED = False


def qss_path():
    """返回 scripts/styles/style.qss 的完整路径，无法定位时返回空串。"""
    if not scripts_dir:
        return ""
    return os.path.join(scripts_dir, "styles", "style.qss")


def load_style_qss():
    """读取工具统一的 scripts/styles/style.qss，找不到时返回空串。

    用 io.open 而不是内置 open：Maya 2019 是 Python 2.7，内置 open
    不接受 encoding 参数，会抛 TypeError 并被下面的 except 吞掉。
    """
    global _WARNED
    path = qss_path()
    if not path or not os.path.isfile(path):
        return ""
    try:
        with io.open(path, "r", encoding="utf-8-sig") as f:
            return f.read()
    except Exception as exc:
        if not _WARNED:
            _WARNED = True
            sys.stderr.write("[style_loader] read qss failed: {} ({})\n".format(
                path, type(exc).__name__))
        return ""


def apply_style(widget):
    """把 style.qss 应用到工具窗口（含所有子控件）。

    不缓存 qss，每次调用都重读文件，所以改过样式后重开窗口即可生效。
    """
    qss = load_style_qss()
    if qss:
        widget.setStyleSheet(qss)

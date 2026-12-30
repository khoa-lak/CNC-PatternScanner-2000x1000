# -*- coding: utf-8 -*-
"""
Native Desktop GUI Launcher for LAK Pattern Scanner Studio
Opens a standalone Windows / Raspberry Pi OS Desktop Application window directly
(NO web browser, NO background web server!).
Includes a single-instance localhost lock so duplicate windows never fight over RTSP / Board HTTP.
"""

import socket
import sys
import tkinter as tk
from tkinter import messagebox

from lak_app.lak_desktop_gui import launch_lak_desktop_app

_INSTANCE_LOCK_SOCKET = None


def _acquire_single_instance_lock(port: int = 47891) -> bool:
    global _INSTANCE_LOCK_SOCKET
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        s.bind(("127.0.0.1", port))
        s.listen(1)
        _INSTANCE_LOCK_SOCKET = s
        return True
    except OSError:
        return False


if __name__ == "__main__":
    if not _acquire_single_instance_lock():
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo(
            "LAK Studio Đang Chạy",
            "Cửa sổ phần mềm LAK Studio đã được mở sẵn trên máy tính!\n"
            "Vui lòng chuyển sang cửa sổ LAK Studio hiện có trên thanh Taskbar.",
        )
        root.destroy()
        sys.exit(0)
    launch_lak_desktop_app()

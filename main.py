#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PC 清理助手 - 电脑清理应用
用于扫描大文件、查找重复文件、清理临时文件、查看磁盘空间使用情况
"""

import tkinter as tk
from gui.main_window import MainWindow


def main():
    """应用入口"""
    root = tk.Tk()
    # 设置样式
    try:
        # 尝试使用系统主题
        from tkinter import ttk
        style = ttk.Style()
        style.theme_use('vista')  # Windows 主题
    except:
        pass

    app = MainWindow(root)
    app.run()


if __name__ == '__main__':
    main()
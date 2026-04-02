import tkinter as tk
from tkinter import ttk
from .scan_tab import ScanTab
from .duplicates_tab import DuplicatesTab
from .temp_clean_tab import TempCleanTab


class MainWindow:
    """主窗口"""

    def __init__(self, root):
        self.root = root
        self.root.title("PC 清理助手")
        self.root.geometry("900x650")
        self.root.resizable(True, True)

        # 创建主框架
        self.main_frame = ttk.Frame(self.root, padding="10")
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        self._create_drive_selector()
        self._create_notebook()
        self._create_status_bar()

    def _create_drive_selector(self):
        """创建驱动器选择器"""
        drive_frame = ttk.Frame(self.main_frame)
        drive_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(drive_frame, text="选择驱动器:").pack(side=tk.LEFT, padx=(0, 10))

        self.drive_var = tk.StringVar(value="C:\\")
        self.drive_combo = ttk.Combobox(
            drive_frame,
            textvariable=self.drive_var,
            state='readonly',
            width=10
        )
        self.drive_combo.pack(side=tk.LEFT)

        # 获取可用驱动器
        from core.disk_usage import get_all_drives_usage
        drives = get_all_drives_usage()
        if drives:
            self.drive_combo['values'] = [d['drive'] for d in drives]
            if drives:
                self.drive_var.set(drives[0]['drive'])

        self.drive_combo.bind('<<ComboboxSelected>>', self._on_drive_changed)

    def _create_notebook(self):
        """创建Notebook（Tab容器）"""
        self.notebook = ttk.Notebook(self.main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # 创建各Tab页
        self.scan_tab = ScanTab(self.notebook, lambda: self.drive_var.get())
        self.duplicates_tab = DuplicatesTab(self.notebook, lambda: self.drive_var.get())
        self.temp_clean_tab = TempCleanTab(self.notebook)

        self.notebook.add(self.scan_tab.frame, text="大文件扫描")
        self.notebook.add(self.duplicates_tab.frame, text="重复文件")
        self.notebook.add(self.temp_clean_tab.frame, text="临时文件清理")

    def _create_status_bar(self):
        """创建状态栏"""
        self.status_frame = ttk.Frame(self.main_frame)
        self.status_frame.pack(fill=tk.X, pady=(10, 0))

        self.status_label = ttk.Label(
            self.status_frame,
            text="就绪",
            relief=tk.SUNKEN,
            anchor=tk.W
        )
        self.status_label.pack(fill=tk.X)

        self._update_disk_status()

    def _on_drive_changed(self, event=None):
        """驱动器改变时的回调"""
        self._update_disk_status()

    def _update_disk_status(self):
        """更新磁盘状态显示"""
        from core.disk_usage import get_disk_usage, format_size

        drive = self.drive_var.get()
        usage = get_disk_usage(drive)

        if usage:
            status_text = (
                f"驱动器 {drive} - "
                f"总容量: {format_size(usage['total'])} | "
                f"已使用: {format_size(usage['used'])} ({usage['percent']:.1f}%) | "
                f"可用空间: {format_size(usage['free'])}"
            )
        else:
            status_text = f"无法获取驱动器 {drive} 的信息"

        self.status_label.config(text=status_text)

    def set_status(self, text):
        """设置状态栏文本"""
        self.status_label.config(text=text)

    def run(self):
        """运行应用"""
        self.root.mainloop()
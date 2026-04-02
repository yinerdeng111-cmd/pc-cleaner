import tkinter as tk
from tkinter import ttk
import threading
from core.temp_cleaner import get_temp_files, clean_files
from core.scanner import format_size


class TempCleanTab:
    """临时文件清理Tab页"""

    def __init__(self, parent):
        self.parent = parent
        self.temp_files = []
        self.is_scanning = False

        # 创建主框架
        self.frame = ttk.Frame(parent)

        # 创建控件区域
        control_frame = ttk.Frame(self.frame)
        control_frame.pack(fill=tk.X, pady=5)

        self.scan_btn = ttk.Button(control_frame, text="扫描临时文件", command=self._start_scan)
        self.scan_btn.pack(side=tk.LEFT)

        self.clean_btn = ttk.Button(
            control_frame,
            text="一键清理",
            command=self._start_clean,
            state=tk.DISABLED
        )
        self.clean_btn.pack(side=tk.LEFT, padx=(10, 0))

        self.select_all_btn = ttk.Button(
            control_frame,
            text="全选",
            command=self._select_all
        )
        self.select_all_btn.pack(side=tk.LEFT, padx=(10, 0))

        self.deselect_btn = ttk.Button(
            control_frame,
            text="取消全选",
            command=self._deselect_all
        )
        self.deselect_btn.pack(side=tk.LEFT)

        # 统计信息
        self.info_label = ttk.Label(control_frame, text="")
        self.info_label.pack(side=tk.RIGHT)

        # 进度条
        self.progress_frame = ttk.Frame(self.frame)
        self.progress_frame.pack(fill=tk.X, pady=5)
        self.progress_label = ttk.Label(self.progress_frame, text="")
        self.progress_label.pack(anchor=tk.W)
        self.progress_bar = ttk.Progressbar(self.progress_frame, mode='indeterminate')

        # 创建Treeview表格
        tree_frame = ttk.Frame(self.frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        # 列定义
        columns = ('select', 'path', 'size', 'category')
        self.tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=20)

        self.tree.heading('select', text='')
        self.tree.heading('path', text='文件路径')
        self.tree.heading('size', text='大小')
        self.tree.heading('category', text='类别')

        self.tree.column('select', width=30)
        self.tree.column('path', width=550)
        self.tree.column('size', width=100, anchor=tk.E)
        self.tree.column('category', width=100)

        # 滚动条
        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        # 绑定复选框事件
        self.tree.bind('<Button-1>', self._on_tree_click)

    def _start_scan(self):
        """开始扫描临时文件"""
        if self.is_scanning:
            return

        # 清空现有结果
        for item in self.tree.get_children():
            self.tree.delete(item)

        self.is_scanning = True
        self.scan_btn.config(state=tk.DISABLED)
        self.clean_btn.config(state=tk.DISABLED)
        self.progress_bar.pack(fill=tk.X)
        self.progress_bar.start(10)
        self.progress_label.config(text="正在扫描临时文件...")

        # 在后台线程执行扫描
        thread = threading.Thread(target=self._scan_worker)
        thread.daemon = True
        thread.start()

    def _scan_worker(self):
        """后台扫描线程"""
        try:
            results = get_temp_files()
            self.temp_files = results
            self.frame.after(0, self._update_results, results)
        except Exception as e:
            self.frame.after(0, self._scan_error, str(e))

    def _update_results(self, results):
        """更新扫描结果"""
        self.is_scanning = False
        self.scan_btn.config(state=tk.NORMAL)
        self.progress_bar.stop()

        if not results:
            self.progress_label.config(text="未找到临时文件")
            return

        total_size = sum(size for _, size, _ in results)
        self.progress_label.config(
            text=f"找到 {len(results)} 个临时文件，共 {format_size(total_size)}"
        )
        self.info_label.config(text=f"总大小: {format_size(total_size)}")

        category_names = {
            'user_temp': '用户临时文件',
            'system_temp': '系统临时文件',
            'browser_cache': '浏览器缓存',
        }

        for path, size, category in results:
            category_display = category_names.get(category, category)
            # 添加带复选框的行
            item = self.tree.insert('', tk.END, values=('', path, format_size(size), category_display))
            # 默认选中
            self.tree.selection_add(item)

        self.clean_btn.config(state=tk.NORMAL)

    def _scan_error(self, error_msg):
        """扫描错误处理"""
        self.is_scanning = False
        self.scan_btn.config(state=tk.NORMAL)
        self.progress_bar.stop()
        self.progress_label.config(text=f"扫描出错: {error_msg}")

    def _start_clean(self):
        """开始清理"""
        selection = self.tree.selection()
        if not selection:
            return

        # 获取选中的文件路径
        file_paths = []
        for item in selection:
            values = self.tree.item(item)['values']
            file_paths.append(values[1])

        self.clean_btn.config(state=tk.DISABLED)
        self.progress_bar.start(10)
        self.progress_label.config(text=f"正在清理 {len(file_paths)} 个文件...")

        # 在后台线程执行清理
        thread = threading.Thread(target=self._clean_worker, args=(file_paths,))
        thread.daemon = True
        thread.start()

    def _clean_worker(self, file_paths):
        """后台清理线程"""
        def progress_callback(current, total):
            self.frame.after(0, self.progress_label.config,
                           f"正在清理: {current}/{total}...")

        try:
            success, failed, freed = clean_files(file_paths, progress_callback)
            self.frame.after(0, self._clean_done, success, failed, freed)
        except Exception as e:
            self.frame.after(0, self._clean_error, str(e))

    def _clean_done(self, success, failed, freed):
        """清理完成"""
        self.is_scanning = False
        self.clean_btn.config(state=tk.NORMAL)
        self.progress_bar.stop()
        self.progress_label.config(
            text=f"清理完成！成功删除 {success} 个文件，释放 {format_size(freed)} 空间"
        )
        # 刷新列表
        self._start_scan()

    def _clean_error(self, error_msg):
        """清理错误处理"""
        self.is_scanning = False
        self.clean_btn.config(state=tk.NORMAL)
        self.progress_bar.stop()
        self.progress_label.config(text=f"清理出错: {error_msg}")

    def _select_all(self):
        """全选"""
        for item in self.tree.get_children():
            self.tree.selection_add(item)

    def _deselect_all(self):
        """取消全选"""
        self.tree.selection_remove(*self.tree.get_children())

    def _on_tree_click(self, event):
        """处理Treeview点击事件（用于切换复选框状态）"""
        # 这个实现较为复杂，可以后续完善
        pass
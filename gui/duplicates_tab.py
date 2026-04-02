import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import os
from core.duplicates import find_duplicates
from core.scanner import format_size


# 每批显示的文件数量
BATCH_SIZE = 200


class DuplicatesTab:
    """重复文件Tab页 - 优化版，支持取消和分批显示"""

    def __init__(self, parent, get_drive_callback):
        self.parent = parent
        self.get_drive_callback = get_drive_callback
        self.duplicate_groups = {}
        self.is_scanning = False
        self.scan_cancelled = False
        self.scan_thread = None
        self.displayed_count = 0
        self.total_found = 0

        # 创建主框架
        self.frame = ttk.Frame(parent)

        # 创建控件区域
        control_frame = ttk.Frame(self.frame)
        control_frame.pack(fill=tk.X, pady=5)

        self.scan_btn = ttk.Button(control_frame, text="查找重复文件", command=self._start_scan)
        self.scan_btn.pack(side=tk.LEFT)

        self.cancel_btn = ttk.Button(
            control_frame,
            text="取消扫描",
            command=self._cancel_scan,
            state=tk.DISABLED
        )
        self.cancel_btn.pack(side=tk.LEFT, padx=(5, 0))

        self.select_btn = ttk.Button(
            control_frame,
            text="一键选择重复项",
            command=self._select_duplicates,
            state=tk.DISABLED
        )
        self.select_btn.pack(side=tk.LEFT, padx=(10, 5))

        self.clear_btn = ttk.Button(
            control_frame,
            text="清除选择",
            command=self._clear_selection,
            state=tk.DISABLED
        )
        self.clear_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.delete_btn = ttk.Button(
            control_frame,
            text="删除选中",
            command=self._delete_selected,
            state=tk.DISABLED,
            style='Accent.TButton'
        )
        self.delete_btn.pack(side=tk.LEFT)

        self.stats_label = ttk.Label(control_frame, text="")
        self.stats_label.pack(side=tk.RIGHT)

        # 进度条
        self.progress_frame = ttk.Frame(self.frame)
        self.progress_frame.pack(fill=tk.X, pady=5)
        self.progress_label = ttk.Label(self.progress_frame, text="")
        self.progress_label.pack(anchor=tk.W)
        self.progress_bar = ttk.Progressbar(self.progress_frame, mode='determinate')

        # 创建Treeview表格
        tree_frame = ttk.Frame(self.frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        # 列定义
        columns = ('group', 'hash', 'path', 'size')
        self.tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=22)

        self.tree.heading('group', text='组')
        self.tree.heading('hash', text='Hash')
        self.tree.heading('path', text='文件路径')
        self.tree.heading('size', text='大小')

        self.tree.column('group', width=50, anchor=tk.CENTER)
        self.tree.column('hash', width=80)
        self.tree.column('path', width=580)
        self.tree.column('size', width=100, anchor=tk.E)

        # 配置标签
        self.tree.tag_configure('selected', background='#ffcccc')
        self.tree.tag_configure('original', background='#ccffcc')
        self.tree.tag_configure('normal', background='')

        # 滚动条
        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        # 滚动到底部时加载更多
        self.tree.bind('<Configure>', self._on_tree_configure)

        # 启用多选
        self.tree.selection_mode = 'extended'

        # 双击查看详情
        self.tree.bind('<Double-1>', self._on_item_double_click)

        # 加载更多按钮
        self.load_more_frame = ttk.Frame(self.frame)
        self.load_more_btn = ttk.Button(
            self.load_more_frame,
            text="加载更多结果",
            command=self._load_more
        )
        self.load_more_label = ttk.Label(self.load_more_frame, text="")

    def _start_scan(self):
        """开始扫描"""
        if self.is_scanning:
            return

        drive = self.get_drive_callback()
        if not drive:
            return

        # 清空现有结果
        for item in self.tree.get_children():
            self.tree.delete(item)

        self.displayed_count = 0
        self.total_found = 0
        self.is_scanning = True
        self.scan_cancelled = False

        self.scan_btn.config(state=tk.DISABLED)
        self.cancel_btn.config(state=tk.NORMAL)
        self.select_btn.config(state=tk.DISABLED)
        self.clear_btn.config(state=tk.DISABLED)
        self.delete_btn.config(state=tk.DISABLED)
        self.progress_bar['maximum'] = 100
        self.progress_bar['value'] = 0
        self.progress_bar.pack(fill=tk.X)
        self.progress_label.config(text=f"正在扫描 {drive} 查找重复文件...")

        # 在后台线程执行扫描
        self.scan_thread = threading.Thread(target=self._scan_worker, args=(drive,))
        self.scan_thread.daemon = True
        self.scan_thread.start()

    def _scan_worker(self, drive):
        """后台扫描线程 - 优化版"""
        def progress_callback(count, total=None, stage=1):
            if self.scan_cancelled:
                return False
            if stage == 1:
                self.frame.after(0, lambda: self.progress_label.config(
                    f"第一阶段：按大小分组... 已扫描 {count} 个文件"))
            else:
                pct = int(count / total * 100) if total else 0
                self.frame.after(0, lambda p=pct: (
                    self.progress_bar.config(value=p),
                    self.progress_label.config(
                        f"第二阶段：计算Hash... {count}/{total} ({pct}%)")
                ))
            return True

        try:
            results = find_duplicates(drive, progress_callback)

            if self.scan_cancelled:
                self.frame.after(0, self._scan_cancelled)
                return

            # 转换为带信息的格式
            groups_with_info = {}
            for file_hash, paths in results.items():
                if self.scan_cancelled:
                    self.frame.after(0, self._scan_cancelled)
                    return

                size = 0
                try:
                    size = os.path.getsize(paths[0]) if paths else 0
                except:
                    pass

                files_info = []
                for path in paths[:20]:  # 每组最多20个
                    info = self._get_file_info(path)
                    files_info.append((path, size, info))

                if files_info:
                    groups_with_info[file_hash] = files_info

                # 每处理50组强制UI更新一次
                if len(groups_with_info) % 50 == 0:
                    self.frame.after(0, lambda g=len(groups_with_info): (
                        self.stats_label.config(text=f"已找到 {g} 组重复...")
                    ))

            self.duplicate_groups = groups_with_info
            self.frame.after(0, self._update_results, groups_with_info)
        except Exception as e:
            self.frame.after(0, self._scan_error, str(e))

    def _update_results(self, groups):
        """更新扫描结果"""
        self.is_scanning = False
        self.scan_btn.config(state=tk.NORMAL)
        self.cancel_btn.config(state=tk.DISABLED)
        self.progress_bar.stop()
        self.progress_bar.pack_forget()

        if not groups:
            self.progress_label.config(text="未找到重复文件")
            return

        total_files = sum(len(paths) for paths in groups.values())
        total_waste = sum(
            (len(paths) - 1) * paths[0][1] for paths in groups.values()
        )

        self.stats_label.config(
            text=f"重复组: {len(groups)} | 文件总数: {total_files} | 可释放: {format_size(total_waste)}"
        )
        self.progress_label.config(
            text=f"找到 {len(groups)} 组重复文件（显示前 {BATCH_SIZE} 组，更多请滚动或点击加载更多）"
        )

        self.select_btn.config(state=tk.NORMAL)
        self.clear_btn.config(state=tk.NORMAL)
        self.delete_btn.config(state=tk.NORMAL)

        # 分批显示
        self._display_batch(groups, BATCH_SIZE)

    def _display_batch(self, groups, limit):
        """分批显示结果"""
        # 清空现有显示
        for item in self.tree.get_children():
            self.tree.delete(item)

        group_num = 0
        items_added = 0
        for file_hash, files_info in groups.items():
            group_num += 1
            if group_num > limit:
                break
            for i, (path, size, info) in enumerate(files_info):
                self.tree.insert('', tk.END, values=(
                    f"#{group_num}" if i == 0 else "",
                    file_hash[:8] + '...',
                    path,
                    format_size(size) if size else 'N/A'
                ), tags=('normal',))
                items_added += 1

        self.displayed_count = group_num
        self.total_found = len(groups)

        if self.total_found > self.displayed_count:
            # 显示加载更多按钮
            self.load_more_frame.pack(fill=tk.X, pady=5)
            self.load_more_label.config(
                text=f"已显示 {self.displayed_count}/{self.total_found} 组"
            )
            self.load_more_label.pack(side=tk.LEFT, padx=10)
            self.load_more_btn.pack(side=tk.LEFT)
        else:
            self.load_more_frame.pack_forget()

    def _load_more(self):
        """加载更多结果"""
        if self.total_found > self.displayed_count:
            self._display_batch(self.duplicate_groups, self.displayed_count + BATCH_SIZE)

    def _on_tree_configure(self, event):
        """Treeview配置改变时（窗口调整大小）"""
        pass

    def _cancel_scan(self):
        """取消扫描"""
        self.scan_cancelled = True
        self.progress_label.config(text="正在取消扫描...")

    def _scan_cancelled(self):
        """扫描被取消"""
        self.is_scanning = False
        self.scan_btn.config(state=tk.NORMAL)
        self.cancel_btn.config(state=tk.DISABLED)
        self.progress_bar.stop()
        self.progress_label.config(text="扫描已取消")

    def _get_file_info(self, filepath):
        """获取文件基本信息"""
        import os
        filepath_lower = filepath.lower()
        info = {
            'extension': os.path.splitext(filepath)[1].lower(),
            'name': os.path.basename(filepath),
            'folder': os.path.dirname(filepath),
            'is_downloads': '\\downloads\\' in filepath_lower,
            'is_documents': '\\documents\\' in filepath_lower,
            'is_desktop': '\\desktop\\' in filepath_lower,
        }
        return info

    def _select_duplicates(self):
        """一键选择重复项 - 优化版，使用批量操作"""
        if not self.duplicate_groups:
            return

        # 先显示进度
        self.progress_label.config(text="正在分析重复文件...")
        self.frame.update()  # 强制UI更新

        # 第一步：构建 path -> item 映射（一次性建立，不用每次遍历树）
        path_to_item = {}
        item_to_path = {}
        for item in self.tree.get_children():
            values = self.tree.item(item)['values']
            path = values[2]
            path_to_item[path] = item
            item_to_path[item] = path

        # 第二步：计算优先级并收集要选择的项
        def get_priority(info):
            if info['is_documents']:
                return 3
            elif info['is_desktop']:
                return 2
            elif info['is_downloads']:
                return 1
            return 0

        items_to_select = []
        items_to_tag_original = []
        total_duplicates = 0

        for file_hash, files_info in self.duplicate_groups.items():
            if len(files_info) < 2:
                continue

            total_duplicates += len(files_info) - 1

            # 按优先级排序
            sorted_files = sorted(files_info, key=lambda x: get_priority(x[2]), reverse=True)

            # 保留第一个（最高优先级），其余选中
            for i, (path, size, info) in enumerate(sorted_files):
                if path in path_to_item:
                    item = path_to_item[path]
                    if i == 0:
                        items_to_tag_original.append(item)
                    else:
                        items_to_select.append(item)

        self.progress_label.config(text=f"正在选择 {len(items_to_select)} 个文件...")
        self.frame.update()

        # 第三步：批量执行选择操作
        if items_to_select:
            # 使用 selection_set 批量设置选择（比一个个 selection_add 快）
            self.tree.selection_set(items_to_select)

        # 第四步：批量设置标签（使用tag_configure预定义的样式）
        for item in items_to_select:
            self.tree.item(item, tags=('selected',))

        for item in items_to_tag_original:
            self.tree.item(item, tags=('original',))

        selected_count = len(items_to_select)
        self.progress_label.config(
            text=f"已选择 {selected_count} 个重复文件（每组保留一个副本，建议查看后删除）"
        )

    def _clear_selection(self):
        """清除所有选择"""
        self.tree.selection_remove(*self.tree.selection())
        for item in self.tree.get_children():
            values = self.tree.item(item)['values']
            self.tree.item(item, tags=('normal',))

    def _on_item_double_click(self, event):
        """双击查看文件详情"""
        selection = self.tree.selection()
        if not selection:
            return

        item = selection[0]
        values = self.tree.item(item)['values']
        path = values[2]

        messagebox.showinfo("文件路径", f"文件路径: {path}\n\n双击可在资源管理器中打开该文件所在文件夹。")

    def _scan_error(self, error_msg):
        """扫描错误处理"""
        self.is_scanning = False
        self.scan_btn.config(state=tk.NORMAL)
        self.cancel_btn.config(state=tk.DISABLED)
        self.progress_bar.stop()
        self.progress_label.config(text=f"扫描出错: {error_msg}")

    def _delete_selected(self):
        """删除选中的文件 - 优化版"""
        selection = self.tree.selection()
        if not selection:
            return

        selected_count = len(selection)
        confirm = messagebox.askyesno(
            "确认删除",
            f"确定要删除选中的 {selected_count} 个重复文件吗？\n\n此操作不可恢复！"
        )
        if not confirm:
            return

        # 分批处理，避免UI卡死
        BATCH_DELETE = 100

        import os
        deleted_count = 0
        failed_count = 0
        freed_bytes = 0
        deleted_items = []

        self.progress_label.config(text=f"正在删除文件...")
        self.frame.update()

        for i, item in enumerate(selection):
            values = self.tree.item(item)['values']
            filepath = values[2]
            try:
                if os.path.exists(filepath):
                    size = os.path.getsize(filepath)
                    os.remove(filepath)
                    deleted_count += 1
                    freed_bytes += size
                deleted_items.append(item)
            except (OSError, PermissionError) as e:
                failed_count += 1

            # 每批处理后更新一次UI
            if (i + 1) % BATCH_DELETE == 0:
                self.progress_label.config(
                    text=f"已删除 {deleted_count} 个...（{i+1}/{selected_count}）"
                )
                self.frame.update()

        # 一次性从树中移除所有已删除的项目
        for item in deleted_items:
            self.tree.delete(item)

        self.progress_label.config(
            text=f"删除完成: 成功 {deleted_count} 个, 释放 {format_size(freed_bytes)}, 失败 {failed_count} 个"
        )
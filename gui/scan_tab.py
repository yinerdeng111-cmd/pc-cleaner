import tkinter as tk
from tkinter import ttk, messagebox
import threading
from core.scanner import scan_large_files, format_size, get_file_info


# 每批显示的文件数量
BATCH_SIZE = 300


class ScanTab:
    """大文件扫描Tab页 - 优化版，支持取消和分批显示"""

    def __init__(self, parent, get_drive_callback):
        self.parent = parent
        self.get_drive_callback = get_drive_callback
        self.scan_results = []
        self.is_scanning = False
        self.scan_cancelled = False
        self.scan_thread = None
        self.displayed_count = 0

        # 创建主框架
        self.frame = ttk.Frame(parent)

        # 创建控件区域
        control_frame = ttk.Frame(self.frame)
        control_frame.pack(fill=tk.X, pady=5)

        ttk.Label(control_frame, text="最小文件大小 (MB):").pack(side=tk.LEFT, padx=(0, 5))
        self.min_size_var = tk.StringVar(value="100")
        self.min_size_entry = ttk.Entry(control_frame, textvariable=self.min_size_var, width=10)
        self.min_size_entry.pack(side=tk.LEFT, padx=(0, 10))

        self.scan_btn = ttk.Button(control_frame, text="开始扫描", command=self._start_scan)
        self.scan_btn.pack(side=tk.LEFT, padx=(0, 5))

        self.cancel_btn = ttk.Button(
            control_frame,
            text="取消扫描",
            command=self._cancel_scan,
            state=tk.DISABLED
        )
        self.cancel_btn.pack(side=tk.LEFT, padx=(5, 0))

        self.select_delete_btn = ttk.Button(
            control_frame,
            text="选择建议删除项",
            command=self._select_suggested_delete,
            state=tk.DISABLED
        )
        self.select_delete_btn.pack(side=tk.LEFT, padx=(10, 5))

        self.select_save_btn = ttk.Button(
            control_frame,
            text="选择建议保留项",
            command=self._select_suggested_save,
            state=tk.DISABLED
        )
        self.select_save_btn.pack(side=tk.LEFT, padx=(0, 5))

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

        # 统计标签
        self.stats_label = ttk.Label(control_frame, text="")
        self.stats_label.pack(side=tk.RIGHT)

        # 进度条
        self.progress_frame = ttk.Frame(self.frame)
        self.progress_frame.pack(fill=tk.X, pady=5)
        self.progress_label = ttk.Label(self.progress_frame, text="")
        self.progress_label.pack(anchor=tk.W)
        self.progress_bar = ttk.Progressbar(self.progress_frame, mode='indeterminate')

        # 创建Treeview表格
        tree_frame = ttk.Frame(self.frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        # 列定义：警告、建议、路径、大小、类型、评分、最后访问
        columns = ('warning', 'suggest', 'path', 'size', 'type', 'score', 'last_access')
        self.tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=22)

        self.tree.heading('warning', text='')
        self.tree.heading('suggest', text='建议')
        self.tree.heading('path', text='文件路径')
        self.tree.heading('size', text='大小')
        self.tree.heading('type', text='类型')
        self.tree.heading('score', text='评分')
        self.tree.heading('last_access', text='最后访问')

        self.tree.column('warning', width=35, anchor=tk.CENTER)
        self.tree.column('suggest', width=70, anchor=tk.CENTER)
        self.tree.column('path', width=320)
        self.tree.column('size', width=90, anchor=tk.E)
        self.tree.column('type', width=100)
        self.tree.column('score', width=50, anchor=tk.CENTER)
        self.tree.column('last_access', width=130)

        # 配置标签颜色
        self.tree.tag_configure('delete', background='#ffcccc')
        self.tree.tag_configure('save', background='#ccffcc')
        self.tree.tag_configure('normal', background='')

        # 滚动条
        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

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

        try:
            min_size = int(self.min_size_var.get())
        except ValueError:
            min_size = 100

        drive = self.get_drive_callback()
        if not drive:
            return

        # 清空现有结果
        for item in self.tree.get_children():
            self.tree.delete(item)

        self.displayed_count = 0
        self.scan_results = []
        self.is_scanning = True
        self.scan_cancelled = False

        self.scan_btn.config(state=tk.DISABLED)
        self.cancel_btn.config(state=tk.NORMAL)
        self.select_delete_btn.config(state=tk.DISABLED)
        self.select_save_btn.config(state=tk.DISABLED)
        self.clear_btn.config(state=tk.DISABLED)
        self.delete_btn.config(state=tk.DISABLED)
        self.progress_bar.pack(fill=tk.X)
        self.progress_bar.start(10)
        self.progress_label.config(text=f"正在扫描 {drive} ...")

        # 在后台线程执行扫描
        self.scan_thread = threading.Thread(target=self._scan_worker, args=(drive, min_size))
        self.scan_thread.daemon = True
        self.scan_thread.start()

    def _scan_worker(self, drive, min_size):
        """后台扫描线程"""
        try:
            # 扫描大文件
            results = scan_large_files(drive, min_size)

            if self.scan_cancelled:
                self.frame.after(0, self._scan_cancelled)
                return

            # 整理结果
            processed_results = []
            for i, result in enumerate(results):
                if self.scan_cancelled:
                    self.frame.after(0, self._scan_cancelled)
                    return

                path, size, modified, accessed, score, reasons = result
                try:
                    info = get_file_info(path)
                except:
                    info = {
                        'extension': '',
                        'file_type': '未知',
                        'company': '',
                        'product': '',
                        'description': '',
                        'version': '',
                        'is_executable': False,
                        'is_system_file': False
                    }
                processed_results.append((path, size, modified, accessed, score, reasons, info))

                # 每100个文件更新一次UI
                if i % 100 == 0:
                    self.frame.after(0, lambda c=i, t=len(results): self.progress_label.config(
                        text=f"正在分析文件... {c}/{t}"
                    ))

            self.scan_results = processed_results
            self.frame.after(0, self._update_results, processed_results)
        except Exception as e:
            self.frame.after(0, self._scan_error, str(e))

    def _update_results(self, results):
        """更新扫描结果"""
        self.is_scanning = False
        self.scan_btn.config(state=tk.NORMAL)
        self.cancel_btn.config(state=tk.DISABLED)
        self.progress_bar.stop()
        self.progress_bar.pack_forget()

        if not results:
            self.progress_label.config(text="未找到大于指定大小的文件")
            return

        # 统计
        total_size = sum(r[1] for r in results)
        delete_suggested = [r for r in results if r[4] < 40]
        save_suggested = [r for r in results if r[4] >= 70]
        dangerous = [r for r in results if r[6]['is_executable'] or r[6]['is_system_file']]

        delete_size = sum(r[1] for r in delete_suggested)
        save_size = sum(r[1] for r in save_suggested)

        self.stats_label.config(
            text=f"总大小: {format_size(total_size)} | "
                 f"建议删除: {len(delete_suggested)}个({format_size(delete_size)}) | "
                 f"建议保留: {len(save_suggested)}个({format_size(save_size)})"
        )

        self.progress_label.config(
            text=f"找到 {len(results)} 个大文件（显示前 {BATCH_SIZE} 个，更多请滚动或点击加载更多）"
        )

        # 启用按钮
        self.select_delete_btn.config(state=tk.NORMAL)
        self.select_save_btn.config(state=tk.NORMAL)
        self.clear_btn.config(state=tk.NORMAL)
        self.delete_btn.config(state=tk.NORMAL)

        # 分批显示
        self._display_batch(results, BATCH_SIZE)

    def _display_batch(self, results, limit):
        """分批显示结果"""
        # 清空现有显示
        for item in self.tree.get_children():
            self.tree.delete(item)

        for i, item in enumerate(results):
            if i >= limit:
                break

            path, size, modified, accessed, score, reasons, info = item

            # 生成警告和建议
            warning = ''
            if info['is_system_file']:
                warning = '⚠️系统'
            elif info['is_executable']:
                warning = '⚠️程序'

            if score >= 70:
                suggest = '✓保留'
                tag = 'save'
            elif score >= 40:
                suggest = '○斟酌'
                tag = 'normal'
            else:
                suggest = '✗删除'
                tag = 'delete'

            display_type = info['description'] or info['file_type']

            self.tree.insert('', tk.END, values=(
                warning,
                suggest,
                path,
                format_size(size),
                display_type,
                score,
                accessed
            ), tags=(tag,))

        self.displayed_count = min(limit, len(results))

        if len(results) > self.displayed_count:
            self.load_more_frame.pack(fill=tk.X, pady=5)
            self.load_more_label.config(text=f"已显示 {self.displayed_count}/{len(results)} 个文件")
            self.load_more_label.pack(side=tk.LEFT, padx=10)
            self.load_more_btn.pack(side=tk.LEFT)
        else:
            self.load_more_frame.pack_forget()

    def _load_more(self):
        """加载更多结果"""
        current = len(self.tree.get_children())
        new_limit = min(current + BATCH_SIZE, len(self.scan_results))
        self._display_batch(self.scan_results, new_limit)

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

    def _select_suggested_delete(self):
        """选择建议删除的文件 - 优化版"""
        items_to_select = []
        for item in self.tree.get_children():
            values = self.tree.item(item)['values']
            if values[1] == '✗删除':
                items_to_select.append(item)

        if items_to_select:
            self._clear_selection()
            self.tree.selection_set(items_to_select)

        self.progress_label.config(text=f"已选择 {len(items_to_select)} 个建议删除的文件")

    def _select_suggested_save(self):
        """选择建议保留的文件 - 优化版"""
        items_to_select = []
        for item in self.tree.get_children():
            values = self.tree.item(item)['values']
            if values[1] == '✓保留':
                items_to_select.append(item)

        if items_to_select:
            self._clear_selection()
            self.tree.selection_set(items_to_select)

        self.progress_label.config(text=f"已选择 {len(items_to_select)} 个建议保留的文件")

    def _clear_selection(self):
        """清除所有选择"""
        self.tree.selection_remove(*self.tree.selection())

    def _on_item_double_click(self, event):
        """双击查看文件详情"""
        selection = self.tree.selection()
        if not selection:
            return

        item = selection[0]
        values = self.tree.item(item)['values']
        path = values[2]
        info = None
        score = None
        reasons = None

        for r in self.scan_results:
            if r[0] == path:
                info = r[6]
                score = r[4]
                reasons = r[5]
                break

        if not info:
            return

        if score is not None:
            if score >= 70:
                suggestion = '✓ 建议保留'
            elif score >= 40:
                suggestion = '○ 可斟酌删除'
            else:
                suggestion = '✗ 建议删除'
        else:
            suggestion = '未知'

        reasons_text = '\n'.join(f'  • {r}' for r in reasons) if reasons else '无'

        detail_text = f"""文件路径: {path}

文件类型: {info['file_type']}
扩展名: {info['extension']}
版本: {info['version']}

公司: {info['company'] or '未知'}
产品: {info['product'] or '未知'}
描述: {info['description'] or '未知'}

━━━━━━━━━━━━━━━━━━━━━━━━━━
价值评分: {score}/100 ({suggestion})

评分依据:
{reasons_text}
━━━━━━━━━━━━━━━━━━━━━━━━━━

危险等级: {'⚠️ 系统文件' if info['is_system_file'] else '⚠️ 可执行文件' if info['is_executable'] else '✓ 普通文件'}"""

        messagebox.showinfo("文件详情", detail_text)

    def _scan_error(self, error_msg):
        """扫描错误处理"""
        self.is_scanning = False
        self.scan_btn.config(state=tk.NORMAL)
        self.cancel_btn.config(state=tk.DISABLED)
        self.progress_bar.stop()
        self.progress_label.config(text=f"扫描出错: {error_msg}")

    def _delete_selected(self):
        """删除选中的文件 - 优化版，分批处理"""
        selection = self.tree.selection()
        if not selection:
            return

        selected_count = len(selection)

        dangerous_files = []
        safe_files = []
        for item in selection:
            values = self.tree.item(item)['values']
            if values[0]:
                dangerous_files.append(values[2])
            else:
                safe_files.append(values[2])

        if dangerous_files:
            confirm = messagebox.askyesno(
                "确认删除",
                f"您选中了 {selected_count} 个文件：\n"
                f"• {len(dangerous_files)} 个系统/可执行文件（⚠️危险）\n"
                f"• {len(safe_files)} 个普通文件\n\n"
                f"删除系统文件可能导致程序无法运行或系统异常！\n\n"
                f"您确定要继续吗？"
            )
            if not confirm:
                return
        else:
            confirm = messagebox.askyesno(
                "确认删除",
                f"确定要删除选中的 {selected_count} 个文件吗？\n\n此操作不可恢复！"
            )
            if not confirm:
                return

        import os
        deleted_count = 0
        failed_count = 0
        failed_files = []
        deleted_items = []
        deleted_paths = []
        BATCH_DELETE = 100

        self.progress_label.config(text=f"正在删除文件...")
        self.frame.update()

        for i, item in enumerate(selection):
            values = self.tree.item(item)['values']
            filepath = values[2]
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
                    deleted_count += 1
                    deleted_paths.append(filepath)
                deleted_items.append(item)
            except (OSError, PermissionError) as e:
                failed_count += 1
                failed_files.append(f"{os.path.basename(filepath)}: {e}")

            # 每批处理后更新UI
            if (i + 1) % BATCH_DELETE == 0:
                self.progress_label.config(
                    text=f"已删除 {deleted_count} 个...（{i+1}/{selected_count}）"
                )
                self.frame.update()

        # 一次性从树中移除所有已删除的项目
        for item in deleted_items:
            self.tree.delete(item)

        # 更新scan_results（从内存中移除已删除的文件）
        self.scan_results = [r for r in self.scan_results if r[0] not in deleted_paths]

        msg = f"删除完成: 成功 {deleted_count} 个, 失败 {failed_count} 个"
        if failed_files:
            msg += f"\n失败文件:\n" + "\n".join(failed_files[:5])
            if len(failed_files) > 5:
                msg += f"\n...还有 {len(failed_files) - 5} 个"

        self.progress_label.config(text=msg)
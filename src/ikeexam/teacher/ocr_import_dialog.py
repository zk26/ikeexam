# -*- coding: utf-8 -*-
"""
OCR 题目导入对话框
支持拍照/图片导入，预览识别结果，编辑后导入题库。
"""
import os
import tkinter as tk
from tkinter import filedialog, messagebox as mb, ttk
import threading

from ikeexam.shared import ui_theme

try:
    from .ocr_import import recognize_and_parse, format_question_preview
except ImportError:
    import ocr_import
    recognize_and_parse = ocr_import.recognize_and_parse
    format_question_preview = ocr_import.format_question_preview

FONT = ("Microsoft YaHei UI", 10)
BG = "#F0F4FF"
CARD = "#FFFFFF"
INK = "#1E293B"
GRAY = "#64748B"
BLUE = "#3B82F6"
BLUE_D = "#2563EB"
BLUE_L = "#DBEAFE"
GREEN = "#16A34A"
RED = "#DC2626"
ORANGE = "#F59E0B"
LINE = "#E2E8F0"


class OcrImportDialog:
    """OCR 题目导入对话框"""
    
    def __init__(self, parent, api, on_import=None):
        self.api = api
        self.on_import = on_import
        self.questions = []
        self.raw_lines = []
        self.ocr_engine = tk.StringVar(value="cnocr")
        
        self.top = tk.Toplevel(parent)
        self.top.title("OCR 题目识别导入")
        self.top.transient(parent)
        width, height = ui_theme.fit_window(self.top, 1000, 720)
        self.top.geometry(f"{width}x{height}")
        self.top.minsize(860, 600)
        self.top.configure(bg=BG)
        self.top.protocol("WM_DELETE_WINDOW", self._close)
        
        try:
            icon_path = os.path.join(os.path.dirname(__file__), "app.ico")
            if os.path.isfile(icon_path):
                self.top.iconbitmap(icon_path)
        except Exception:
            pass
        
        self._build()
        ui_theme.center_on_parent(self.top, parent)
    
    def _build(self):
        # 顶部工具栏
        toolbar = ttk.Frame(self.top, padding=(12, 10))
        toolbar.pack(fill="x")
        
        ttk.Label(toolbar, text="图片文件:", font=FONT).pack(side="left")
        self.path_var = tk.StringVar()
        ttk.Entry(toolbar, textvariable=self.path_var, width=50,
                  state="readonly").pack(side="left", padx=(4, 8))
        
        ttk.Button(toolbar, text="选择图片…",
                   command=self._select_image).pack(side="left", padx=2)
        ttk.Button(toolbar, text="识别题目",
                   command=self._start_recognize).pack(side="left", padx=2)
        
        # OCR 引擎选择
        engine_frame = ttk.LabelFrame(toolbar, text="OCR 引擎", padding=4)
        engine_frame.pack(side="left", padx=(16, 4))
        ttk.Radiobutton(engine_frame, text="cnocr（推荐）",
                        variable=self.ocr_engine,
                        value="cnocr").pack(side="left", padx=4)
        ttk.Radiobutton(engine_frame, text="PaddleOCR",
                        variable=self.ocr_engine,
                        value="paddle").pack(side="left", padx=4)
        
        # 状态栏
        self.status_var = tk.StringVar(value="请选择图片文件")
        status_bar = ttk.Frame(self.top, padding=(12, 4))
        status_bar.pack(fill="x")
        self.status_label = ttk.Label(status_bar, textvariable=self.status_var,
                                      foreground=GRAY, font=FONT)
        self.status_label.pack(side="left")
        
        # 进度条
        self.progress = ttk.Progressbar(status_bar, mode="indeterminate",
                                        length=200)
        self.progress.pack(side="right", padx=8)
        
        # 主内容区：左侧图片预览 + 右侧识别结果
        main_pane = ttk.PanedWindow(self.top, orient="horizontal")
        main_pane.pack(fill="both", expand=True, padx=12, pady=(4, 8))
        
        # 左侧：识别结果
        left_frame = ttk.LabelFrame(main_pane, text="识别结果（可编辑）", padding=8)
        main_pane.add(left_frame, weight=3)
        
        self.result_text = tk.Text(left_frame, wrap="word", font=(FONT, ui_theme.fs(10)),
                                   bg=CARD, fg=INK, relief="solid", bd=1,
                                   undo=True)
        scrollbar = ttk.Scrollbar(left_frame, command=self.result_text.yview)
        self.result_text.configure(yscrollcommand=scrollbar.set)
        self.result_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # 右侧：题目列表
        right_frame = ttk.LabelFrame(main_pane, text="解析出的题目", padding=8)
        main_pane.add(right_frame, weight=2)
        
        self.question_list = tk.Listbox(right_frame, font=(FONT, ui_theme.fs(10)),
                                        selectmode="extended",
                                        relief="solid", bd=1, bg=CARD, fg=INK)
        list_scroll = ttk.Scrollbar(right_frame,
                                    command=self.question_list.yview)
        self.question_list.configure(yscrollcommand=list_scroll.set)
        self.question_list.pack(side="left", fill="both", expand=True)
        list_scroll.pack(side="right", fill="y")
        
        # 底部按钮
        bottom = ttk.Frame(self.top, padding=(12, 8))
        bottom.pack(fill="x")
        
        ttk.Button(bottom, text="重新解析",
                   command=self._reparse).pack(side="left", padx=4)
        ttk.Button(bottom, text="删除所选",
                   command=self._delete_selected).pack(side="left", padx=4)
        
        ttk.Button(bottom, text="全选",
                   command=self._select_all).pack(side="right", padx=4)
        ttk.Button(bottom, text="导入题库",
                   command=self._import).pack(side="right", padx=4)
        ttk.Button(bottom, text="取消",
                   command=self._close).pack(side="right", padx=4)
    
    def _select_image(self):
        """选择图片文件"""
        filetypes = [
            ("图片文件", "*.png *.jpg *.jpeg *.bmp *.tiff"),
            ("PNG 文件", "*.png"),
            ("JPEG 文件", "*.jpg *.jpeg"),
            ("所有文件", "*.*"),
        ]
        path = filedialog.askopenfilename(
            parent=self.top, title="选择题目图片",
            filetypes=filetypes)
        if path:
            self.path_var.set(path)
            self.status_var.set(f"已选择: {os.path.basename(path)}")
            # 自动开始识别
            self._start_recognize()
    
    def _start_recognize(self):
        """开始 OCR 识别"""
        path = self.path_var.get().strip()
        if not path or not os.path.isfile(path):
            mb.showwarning("提示", "请先选择图片文件", parent=self.top)
            return
        
        engine = self.ocr_engine.get()
        self.status_var.set("正在识别中，请稍候…")
        self.progress.start(10)
        
        def worker():
            try:
                questions, lines = recognize_and_parse(path, engine)
                self.top.after(0, lambda: self._on_recognize_done(
                    questions, lines, None))
            except Exception as e:
                self.top.after(0, lambda: self._on_recognize_done(
                    None, None, e))
        
        threading.Thread(target=worker, daemon=True).start()
    
    def _on_recognize_done(self, questions, lines, error):
        """识别完成回调"""
        self.progress.stop()
        
        if error:
            self.status_var.set(f"识别失败: {error}")
            self.status_label.configure(foreground=RED)
            mb.showerror("识别失败", str(error), parent=self.top)
            return
        
        self.questions = questions or []
        self.raw_lines = lines or []
        
        # 显示原始识别文本
        self.result_text.delete("1.0", "end")
        self.result_text.insert("1.0", "\n".join(self.raw_lines))
        
        # 显示解析出的题目
        self._refresh_question_list()
        
        self.status_var.set(
            f"识别完成：共 {len(self.questions)} 道题目，"
            f"可编辑文本后点击「重新解析」")
        self.status_label.configure(foreground=GREEN)
    
    def _refresh_question_list(self):
        """刷新题目列表"""
        self.question_list.delete(0, "end")
        for i, q in enumerate(self.questions):
            preview = format_question_preview(q)
            # 列表项只显示摘要
            stem = q["stem"][:40] + ("…" if len(q["stem"]) > 40 else "")
            self.question_list.insert("end",
                f"{i+1}. [{q['qtype']}] {stem} ({q['score']}分)")
    
    def _reparse(self):
        """重新解析编辑后的文本"""
        text = self.result_text.get("1.0", "end-1c")
        if not text.strip():
            mb.showwarning("提示", "没有识别文本可解析", parent=self.top)
            return
        
        lines = text.split("\n")
        try:
            from ocr_import import parse_questions
            self.questions = parse_questions(lines)
        except ImportError:
            self.questions = ocr_import.parse_questions(lines)
        
        self._refresh_question_list()
        self.status_var.set(f"重新解析完成：共 {len(self.questions)} 道题目")
        self.status_label.configure(foreground=GREEN)
    
    def _delete_selected(self):
        """删除选中的题目"""
        selection = self.question_list.curselection()
        if not selection:
            mb.showinfo("提示", "请先选择要删除的题目", parent=self.top)
            return
        
        for index in reversed(selection):
            if 0 <= index < len(self.questions):
                self.questions.pop(index)
        
        self._refresh_question_list()
        self.status_var.set(f"已删除，剩余 {len(self.questions)} 道题目")
    
    def _select_all(self):
        """全选题目"""
        self.question_list.select_set(0, "end")
    
    def _import(self):
        """导入题库"""
        if not self.questions:
            mb.showwarning("提示", "没有可导入的题目", parent=self.top)
            return
        
        # 确认导入
        count = len(self.questions)
        if not mb.askyesno(
                "确认导入",
                f"确定导入 {count} 道题目到题库吗？\n\n"
                "导入后可在「理论题库」中查看和编辑。",
                parent=self.top):
            return
        
        # 调用导入回调
        if self.on_import:
            self.on_import(self.questions)
        
        self.status_var.set(f"已导入 {count} 道题目")
        self.status_label.configure(foreground=GREEN)
        self._close()
    
    def _close(self):
        self.top.destroy()


def show_ocr_import(parent, api, on_import=None):
    """显示 OCR 导入对话框的便捷函数"""
    OcrImportDialog(parent, api, on_import)

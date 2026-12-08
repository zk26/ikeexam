# -*- coding: utf-8 -*-
"""老师端评讲与图表窗口。"""
import math
import ntpath
import os
import tkinter as tk
from tkinter import messagebox as mb, ttk

from PIL import Image, ImageTk
from ikeexam.shared import ui_theme
from ikeexam.server import runtime

try:
    from .visual_config import ScrollableFrame
except ImportError:
    from visual_config import ScrollableFrame

_UI = ui_theme.LIGHT
FONT = "Microsoft YaHei UI"
BG = _UI["bg"]
CARD = _UI["surface"]
INK = _UI["text"]
GRAY = _UI["text_muted"]
BLUE = _UI["info"]
GREEN = _UI["success"]
ORANGE = _UI["warning"]
RED = _UI["danger"]
LINE = _UI["border"]


def _safe_drawing_path(value):
    """解析画图路径，兼容新旧格式并限制在 uploads/drawing 目录内。"""
    if not isinstance(value, str) or not value or "\x00" in value:
        return None
    if os.path.splitext(value)[1].lower() not in (".png", ".jpg", ".jpeg"):
        return None
    root = os.path.realpath(os.path.join(runtime.UPLOAD_DIR, "drawing"))
    candidates = []
    # 相对路径：uploads/drawing/...
    if not os.path.isabs(value):
        candidates.append(os.path.join(root, value))
        candidates.append(os.path.join(runtime.UPLOAD_DIR, value))
    else:
        # 旧绝对路径：先按原路径找，再取 uploads 后的部分
        candidates.append(value)
        parts = value.replace("\\", "/").split("/uploads/", 1)
        if len(parts) == 2:
            candidates.append(os.path.join(runtime.UPLOAD_DIR, parts[1]))
    for candidate in candidates:
        try:
            path = os.path.realpath(candidate)
            if os.path.commonpath((root, path)) == root and os.path.isfile(path):
                return path
        except (OSError, ValueError):
            continue
    return None


def _iconify(win):
    icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico")
    if os.path.isfile(icon):
        try:
            win.iconbitmap(icon)
        except tk.TclError:
            pass


def _tree(parent, columns, headings, widths, stretch=None, height=12):
    holder = ttk.Frame(parent)
    holder.rowconfigure(0, weight=1)
    holder.columnconfigure(0, weight=1)
    tree = ttk.Treeview(holder, columns=columns, show="headings", height=height)
    vertical = ttk.Scrollbar(holder, orient="vertical", command=tree.yview)
    horizontal = ttk.Scrollbar(holder, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    ui_theme.bind_mousewheel(tree, tree)
    tree.grid(row=0, column=0, sticky="nsew")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    for index, (column, heading, width) in enumerate(zip(columns, headings, widths)):
        tree.heading(column, text=heading)
        tree.column(column, width=width, minwidth=40,
                    anchor="w", stretch=(column == stretch))
    return holder, tree


def _text(parent, height=8):
    widget = tk.Text(parent, height=height, wrap="word", font=(FONT, ui_theme.fs(10)),
                     bg=CARD, fg=INK, relief="solid", borderwidth=1,
                     highlightthickness=0)
    ui_theme.bind_mousewheel(widget, widget)
    return widget


class ReviewWindow:
    def __init__(self, main, exam):
        self.main = main
        self.app = main.app
        self.api = main.api
        self.exam = exam
        self.eid = exam["id"]
        self.controls = []
        self.cards = []
        self.visible_answers = set()
        self.practice_details = {}
        self.typing_details = {}
        self.drawing_photos = []
        self.top = tk.Toplevel(main.root)
        self.top.title(f"试卷评讲 · {exam.get('title', '')}")
        # 不用 transient：Windows 上 transient 窗口只有关闭按钮，没有最大化和最小化。
        self.top.resizable(True, True)
        width, height = ui_theme.fit_window(
            self.top, 1440, min(860, self.top.winfo_screenheight() - 60))
        self.top.geometry(f"{width}x{height}")
        self.top.minsize(min(1100, self.top.winfo_screenwidth() - 40),
                         min(700, self.top.winfo_screenheight() - 40))
        self.top.configure(bg=BG)
        _iconify(self.top)
        self.top.protocol("WM_DELETE_WINDOW", self._close)
        self._build()
        ui_theme.apply_to_tk(self.top, getattr(main.app, "ui_tokens", _UI))
        ui_theme.center_on_parent(self.top, main.root)
        self._load()

    def _build(self):
        outer = ttk.Frame(self.top, padding=16)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(3, weight=1)
        head = ttk.Frame(outer)
        head.grid(row=0, column=0, sticky="ew")
        ttk.Label(head, text=self.exam.get("title") or "试卷评讲",
                  font=(FONT, ui_theme.fs(16), "bold")).pack(side="left")
        self.tip = ttk.Label(head, text="正在加载评讲数据…", style="Muted.TLabel")
        self.tip.pack(side="right")
        self.summary = ttk.Label(outer, text="", style="Muted.TLabel")
        self.summary.grid(row=1, column=0, sticky="w", pady=6)

        # 数据概览卡片
        self.stat_cards = {}
        stats_frame = ttk.Frame(outer)
        stats_frame.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        for col in range(4):
            stats_frame.columnconfigure(col, weight=1)
        for col, (key, label, color) in enumerate((
                ("attended", "参考人数", BLUE),
                ("submitted", "已交卷", GREEN),
                ("avg_score", "平均得分", ORANGE),
                ("question_count", "题目数量", _UI["purple"]))):
            card = ttk.Frame(stats_frame, padding=10, relief="solid", borderwidth=1)
            card.grid(row=0, column=col, sticky="nsew", padx=(0, 6))
            ttk.Label(card, text=label, style="Muted.TLabel").pack(anchor="w")
            var = tk.StringVar(value="—")
            value_label = ttk.Label(card, textvariable=var,
                                    font=(FONT, ui_theme.fs(20), "bold"), foreground=color)
            value_label.pack(anchor="w", pady=(4, 0))
            self.stat_cards[key] = var

        bar = ttk.Frame(outer)
        bar.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        ttk.Label(bar, text="理论题排序").pack(side="left")
        self.sort_var = tk.StringVar(value="卷面顺序")
        sort_box = ttk.Combobox(bar, textvariable=self.sort_var, width=12,
                                state="readonly", values=("卷面顺序", "正确率从低到高"))
        sort_box.pack(side="left", padx=4)
        self.only_wrong = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="只看有错的题", variable=self.only_wrong,
                        command=self._render_theory).pack(side="left", padx=8)
        self.project_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="投影大字", variable=self.project_var,
                        command=self._update_detail_font).pack(side="left", padx=8)
        self.controls.extend((sort_box, self.only_wrong, self.project_var))
        ttk.Button(bar, text="全部亮答案", command=lambda: self._all_answers(True)).pack(
            side="left", padx=4)
        ttk.Button(bar, text="全部收起", command=lambda: self._all_answers(False)).pack(
            side="left", padx=4)
        refresh = ttk.Button(bar, text="刷新", command=self._load)
        refresh.pack(side="left", padx=4)
        close = ttk.Button(bar, text="关闭", command=self._close)
        close.pack(side="right")
        self.controls.extend((refresh, close))

        self.notebook = ttk.Notebook(outer, style="Main.TNotebook")
        self.notebook.enable_traversal()
        self.notebook.grid(row=3, column=0, sticky="nsew")
        self._build_theory(ttk.Frame(self.notebook, padding=8))
        self._build_practice(ttk.Frame(self.notebook, padding=8))
        self._build_typing(ttk.Frame(self.notebook, padding=8))
        self._build_drawings(ttk.Frame(self.notebook, padding=8))

    def _build_theory(self, frame):
        self.notebook.add(frame, text="理论题")
        frame.rowconfigure(1, weight=1)
        frame.columnconfigure(0, weight=2)
        frame.columnconfigure(1, weight=3)
        # 左侧题目列表
        left = ttk.Frame(frame)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)
        ttk.Label(left, text="双击题目显示/收起答案 · 点击查看详情",
                  style="Muted.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 4))
        holder, self.theory_tree = _tree(
            left, ("no", "type", "stem", "rate", "answer"),
            ("题号", "题型", "题干", "正确率", "答案"),
            (52, 76, 360, 80, 200), stretch="stem")
        self.theory_tree.tag_configure("rate-high", foreground="#15803D")
        self.theory_tree.tag_configure("rate-mid", foreground="#B45309")
        self.theory_tree.tag_configure("rate-low", foreground="#DC2626")
        holder.grid(row=1, column=0, sticky="nsew")
        self.theory_tree.bind("<<TreeviewSelect>>", lambda event: self._theory_detail())
        self.theory_tree.bind("<Double-1>", lambda event: self._toggle_answer())
        # 右侧详情
        right = ttk.LabelFrame(frame, text="题目详情", padding=8)
        right.grid(row=1, column=1, sticky="nsew")
        right.rowconfigure(1, weight=3)
        right.rowconfigure(4, weight=2)
        right.columnconfigure(0, weight=1)
        nav = ttk.Frame(right)
        nav.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ttk.Button(nav, text="← 上一题", command=self._prev_theory).pack(side="left")
        ttk.Button(nav, text="下一题 →", command=self._next_theory).pack(side="left", padx=4)
        ttk.Button(nav, text="显示答案", command=self._toggle_answer).pack(side="right")
        self.theory_detail = _text(right, 10)
        self.theory_detail.grid(row=1, column=0, sticky="nsew", pady=(0, 6))
        self.rate_canvas = tk.Canvas(right, height=126, bg=CARD,
                                     highlightthickness=0, cursor="hand2")
        self.rate_canvas.grid(row=2, column=0, sticky="ew")
        self.rate_canvas.bind("<Configure>", lambda event: self._draw_rate_chart())
        self.rate_canvas.bind("<Button-1>", self._rate_chart_click)
        self.result_title = ttk.Label(right, text="点击圆图查看做对 / 做错学生",
                                      style="Muted.TLabel")
        self.result_title.grid(row=3, column=0, sticky="w", pady=(4, 2))
        result_holder, self.result_tree = _tree(
            right, ("seat", "name", "answer", "result"),
            ("座位", "姓名", "作答", "判定"), (50, 80, 180, 60),
            stretch="answer", height=5)
        result_holder.grid(row=4, column=0, sticky="nsew")

    def _build_practice(self, frame):
        self.notebook.add(frame, text="实操题")
        frame.rowconfigure(3, weight=1)
        frame.columnconfigure(0, weight=1)
        holder, self.practice_tree = _tree(
            frame, ("task", "seat", "name", "score", "full", "state", "file"),
            ("实操题", "座位", "姓名", "得分", "满分", "状态", "答卷文件"),
            (190, 52, 76, 56, 56, 70, 240), stretch="task")
        holder.grid(row=0, column=0, sticky="nsew")
        self.practice_tree.bind("<<TreeviewSelect>>", lambda event: self._practice_detail())
        ttk.Label(frame, text="选择一行查看该生实操评分点明细。",
                  style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        detail_bar = ttk.Frame(frame)
        detail_bar.grid(row=2, column=0, sticky="ew", pady=(4, 2))
        ttk.Button(detail_bar, text="打开所选答卷",
                   command=self._open_practice_file).pack(side="left")
        self.practice_detail = _text(frame, 8)
        self.practice_detail.grid(row=3, column=0, sticky="nsew", pady=(2, 0))
        frame.rowconfigure(3, weight=1)

    def _build_typing(self, frame):
        self.notebook.add(frame, text="打字排名")
        frame.rowconfigure(2, weight=1)
        frame.columnconfigure(0, weight=1)
        holder, self.typing_tree = _tree(
            frame, ("rank", "seat", "name", "overall", "wpm", "acc", "done"),
            ("名次", "座位", "姓名", "综合评分", "最快速度", "平均正确率", "完成项目"),
            (54, 54, 90, 88, 90, 100, 90), stretch="name")
        holder.grid(row=0, column=0, sticky="nsew")
        self.typing_tree.bind("<<TreeviewSelect>>", lambda event: self._typing_detail())
        ttk.Label(frame, text="综合评分 = 正确率 60% + 速度 40%。",
                  style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        self.typing_detail = _text(frame, 8)
        self.typing_detail.grid(row=2, column=0, sticky="nsew", pady=(4, 0))

    def _build_drawings(self, frame):
        self.notebook.add(frame, text="画图作品")
        scroll = ScrollableFrame(frame)
        scroll.pack(fill="both", expand=True)
        self.drawing_area = scroll.inner
        for column in range(3):
            self.drawing_area.columnconfigure(column, weight=1)
        self.drawing_area.rowconfigure(0, weight=1)

    def _load(self):
        if self.app.busy:
            return

        def success(result):
            try:
                if not self.top.winfo_exists():
                    return
            except tk.TclError:
                return
            if result.get("ok"):
                self._populate(result)
                self.tip.configure(text="评讲数据已更新", foreground=GREEN)
            else:
                self.tip.configure(text=f"加载失败：{result.get('msg', '')}",
                                   foreground=RED)

        self.app.task(lambda: self.api.review(self.eid), success,
                      error=lambda exc: self.tip.configure(
                          text=f"加载失败：{exc}", foreground=RED),
                      controls=self.controls, status=self.tip,
                      busy_text="正在加载评讲数据…")

    def _populate(self, result):
        self.cards = list(result.get("cards") or [])
        attended = int(result.get("n_attended") or 0)
        submitted = int(result.get("n_submitted") or 0)
        # 理论平均得分：按每题正确率 × 分值估算
        avg_score = 0.0
        for card in self.cards:
            rate = card.get("rate")
            if rate is not None:
                avg_score += float(card.get("score") or 0) * float(rate) / 100.0
        self.stat_cards["attended"].set(f"{attended} 人")
        self.stat_cards["submitted"].set(f"{submitted} 人")
        self.stat_cards["avg_score"].set(f"{avg_score:.1f} 分")
        self.stat_cards["question_count"].set(f"{len(self.cards)} 题")
        self.summary.configure(
            text=f"理论满分 {result.get('total_score', 0)} · "
                 f"参考 {attended} 人 · "
                 f"已交卷 {submitted} 人 · "
                 f"答案默认隐藏，双击题目可显示")
        self._render_theory()
        self._render_practice(result.get("task_cards") or [])
        self._render_typing(result.get("typing_rows") or [])
        self._render_drawings(result.get("drawings") or [])

    def _render_theory(self):
        self.theory_tree.delete(*self.theory_tree.get_children())
        cards = list(self.cards)
        if self.sort_var.get() == "正确率从低到高":
            cards.sort(key=lambda card: card.get("rate") if card.get("rate") is not None else 101)
        if self.only_wrong.get():
            cards = [card for card in cards
                     if card.get("rate") is not None and card.get("rate") < 100]
        for card in cards:
            qid = card["q"]["id"]
            shown = qid in self.visible_answers
            rate = card.get("rate")
            rate_tag = ("rate-high" if rate is not None and rate >= 80 else
                        "rate-mid" if rate is not None and rate >= 50 else "rate-low")
            self.theory_tree.insert("", "end", iid=str(qid), tags=(rate_tag,), values=(
                card.get("no"), card.get("qtype"),
                (card["q"].get("stem") or "")[:120],
                f"{rate}%" if rate is not None else "—",
                card.get("answer_text") if shown else "双击显示"))
        if not cards:
            self.theory_tree.insert("", "end", values=("—", "—",
                                                       "没有符合条件的题目", "—", "—"))

    def _selected_card(self):
        selected = self.theory_tree.selection()
        if not selected:
            return None
        return next((card for card in self.cards
                     if str(card["q"]["id"]) == selected[0]), None)

    def _toggle_answer(self):
        card = self._selected_card()
        if not card:
            return
        qid = card["q"]["id"]
        if qid in self.visible_answers:
            self.visible_answers.remove(qid)
        else:
            self.visible_answers.add(qid)
        self._render_theory()
        self.theory_tree.selection_set(str(qid))
        self._theory_detail()

    def _prev_theory(self):
        selected = self.theory_tree.selection()
        children = list(self.theory_tree.get_children())
        if not children:
            return
        index = children.index(selected[0]) if selected and selected[0] in children else 0
        index = max(0, index - 1)
        self.theory_tree.selection_set(children[index])
        self.theory_tree.see(children[index])
        self._theory_detail()

    def _next_theory(self):
        selected = self.theory_tree.selection()
        children = list(self.theory_tree.get_children())
        if not children:
            return
        index = children.index(selected[0]) if selected and selected[0] in children else -1
        index = min(len(children) - 1, index + 1)
        self.theory_tree.selection_set(children[index])
        self.theory_tree.see(children[index])
        self._theory_detail()

    def _all_answers(self, show):
        self.visible_answers = {card["q"]["id"] for card in self.cards} if show else set()
        self._render_theory()
        self._theory_detail()

    def _draw_rate_chart(self):
        canvas = getattr(self, "rate_canvas", None)
        if canvas is None:
            return
        canvas.delete("all")
        self._rate_ranges = []
        card = self._selected_card()
        width = max(320, canvas.winfo_width())
        center_x, center_y, radius = 82, 58, 47
        if not card:
            canvas.create_text(width / 2, 58, text="请选择一道题目", fill=GRAY,
                               font=(FONT, ui_theme.fs(10)))
            return
        counts = (("right", int(card.get("right_n") or 0), GREEN, "做对"),
                  ("wrong", int(card.get("wrong_n") or 0), RED, "做错"),
                  ("blank", int(card.get("blank_n") or 0), GRAY, "没答"))
        total = sum(item[1] for item in counts)
        start = 0
        for kind, count, color, _label in counts:
            extent = count / total * 360 if total else 0
            if extent:
                canvas.create_arc((center_x - radius, center_y - radius,
                                   center_x + radius, center_y + radius),
                                  start=start - 90, extent=extent, fill=color,
                                  outline=CARD, width=2, tags=("result-" + kind,))
                self._rate_ranges.append((start, start + extent, kind))
                canvas.tag_bind("result-" + kind, "<Button-1>",
                                lambda _event, key=kind: self._show_result_students(key))
            start += extent
        canvas.create_oval((center_x - 29, center_y - 29,
                            center_x + 29, center_y + 29), fill=CARD, outline=CARD)
        rate = card.get("rate")
        canvas.create_text(center_x, center_y - 3,
                           text=f"{rate}%" if rate is not None else "—",
                           fill=INK, font=(FONT, ui_theme.fs(18), "bold"))
        canvas.create_text(center_x, center_y + 17, text="正确率", fill=GRAY,
                           font=(FONT, ui_theme.fs(9)))
        legend_x = max(170, width - 125)
        for index, (kind, count, color, label) in enumerate(counts):
            y = 27 + index * 28
            canvas.create_rectangle(legend_x, y - 7, legend_x + 12, y + 5,
                                    fill=color, outline=color)
            canvas.create_text(legend_x + 19, y, anchor="w",
                               text=f"{label} {count} 人", fill=INK,
                               font=(FONT, ui_theme.fs(10)), tags=("result-" + kind,))
            canvas.tag_bind("result-" + kind, "<Button-1>",
                            lambda _event, key=kind: self._show_result_students(key))

    def _rate_chart_click(self, event):
        canvas = getattr(self, "rate_canvas", None)
        if canvas is None:
            return
        center_x, center_y = 82, 58
        distance = math.hypot(event.x - center_x, event.y - center_y)
        if distance > 49 or distance < 28:
            return
        angle = (math.degrees(math.atan2(event.y - center_y,
                                        event.x - center_x)) + 90) % 360
        for start, end, kind in getattr(self, "_rate_ranges", []):
            if start <= angle < end:
                self._show_result_students(kind)
                return

    def _show_result_students(self, kind):
        card = self._selected_card()
        if not card:
            return
        labels = {"right": "做对", "wrong": "做错", "blank": "没答"}
        rows = card.get(kind) or []
        self.result_title.configure(
            text=f"第 {card.get('no')} 题 · {labels.get(kind, kind)}学生（{len(rows)} 人）")
        self.result_tree.delete(*self.result_tree.get_children())
        for index, row in enumerate(rows):
            self.result_tree.insert("", "end", iid=str(index), values=(
                row.get("seat") or "—", row.get("name") or row.get("host") or "—",
                row.get("answer") or "（未作答）", labels.get(kind, kind)))
        if not rows:
            self.result_tree.insert("", "end", values=("—", "无", "—", "—"))

    def _theory_detail(self):
        card = self._selected_card()
        if not card:
            self.theory_detail.delete("1.0", "end")
            self._draw_rate_chart()
            self.result_tree.delete(*self.result_tree.get_children())
            return
        q = card["q"]
        rate = card.get("rate")
        lines = [
            f"第 {card.get('no')} 题 · {card.get('qtype')} · {card.get('score')} 分",
            f"正确率：{rate}%　做对 {card.get('right_n', 0)} 人　"
            f"做错 {card.get('wrong_n', 0)} 人　没答 {card.get('blank_n', 0)} 人",
            "─" * 40,
            q.get("stem") or "",
        ]
        # 选项：显示答案时给正确项加标记
        answer = str(card.get("answer_text") or "").strip()
        for i, option in enumerate(q.get("options") or []):
            letter = chr(65 + i)
            marker = ""
            if q["id"] in self.visible_answers and letter in answer:
                marker = "  ← 正确答案"
            lines.append(f"{letter}. {option}{marker}")
        if q["id"] in self.visible_answers:
            lines.extend(["", f"正确答案：{answer}"])
        else:
            lines.extend(["", "正确答案已隐藏，点击「显示答案」或双击题目查看。"])
        lines.extend(["", "点击下方圆图的“做对 / 做错 / 没答”区域，可查看对应学生明细。"])
        self.theory_detail.delete("1.0", "end")
        self.theory_detail.insert("1.0", "\n".join(lines))
        self._draw_rate_chart()
        self._show_result_students("wrong")

    def _update_detail_font(self):
        size = 22 if self.project_var.get() else 10
        for widget in (self.theory_detail, self.practice_detail, self.typing_detail):
            widget.configure(font=(FONT, size))

    def _render_practice(self, cards):
        self.practice_tree.delete(*self.practice_tree.get_children())
        self.practice_details = {}
        for card in cards:
            task = card.get("t") or {}
            for row in card.get("rows") or []:
                sid = str(row.get("sid"))
                self.practice_details[sid] = row
                self.practice_tree.insert("", "end", iid=sid, values=(
                    task.get("name") or "—", row.get("seat") or "—",
                    row.get("name") or "—",
                    row.get("score") if row.get("score") is not None else "—",
                    row.get("full") or card.get("full") or "—",
                    "缺卷" if row.get("empty") else ("评分中" if row.get("score") is None else "已评分"),
                    row.get("file") or "—"))
        if not self.practice_tree.get_children():
            self.practice_tree.insert("", "end", values=("—", "—", "暂无实操提交", "—", "—", "—", "—"))

    def _practice_detail(self):
        selected = self.practice_tree.selection()
        row = self.practice_details.get(selected[0]) if selected else None
        self.practice_detail.delete("1.0", "end")
        if not row:
            return
        lines = [f"{row.get('seat') or '—'} {row.get('name') or '—'}",
                 f"得分：{row.get('score')} / {row.get('full')}", ""]
        for item in row.get("detail") or []:
            lines.append(f"{item.get('id')}：{item.get('got')} / {item.get('full')} · {item.get('msg')}")
        if not row.get("detail"):
            lines.append("暂无评分点明细")
        self.practice_detail.insert("1.0", "\n".join(lines))

    def _open_practice_file(self):
        selected = self.practice_tree.selection()
        row = self.practice_details.get(selected[0]) if selected else None
        if not row or not row.get("has_file"):
            mb.showinfo("提示", "该生没有可打开的实操答卷文件。", parent=self.top)
            return
        # 优先用服务端的文件接口打开（兼容路径迁移）
        import webbrowser
        sid = row.get("sid")
        url = f"{self.api.base}/exam/{self.eid}/submission/{sid}/file"
        webbrowser.open(url)

    def _render_typing(self, rows):
        self.typing_tree.delete(*self.typing_tree.get_children())
        self.typing_details = {}
        for row in rows:
            key = f"{row.get('participant_id') or 0}:{row.get('host')}"
            self.typing_details[key] = row
            self.typing_tree.insert("", "end", iid=key, values=(
                row.get("rank"), row.get("seat") or "—", row.get("name") or "—",
                row.get("overall"), row.get("wpm"), f"{row.get('acc')}%",
                f"{row.get('done_n')} 项"))
        if not rows:
            self.typing_tree.insert("", "end", values=("—", "—", "暂无打字记录", "—", "—", "—", "—"))

    def _typing_detail(self):
        selected = self.typing_tree.selection()
        row = self.typing_details.get(selected[0]) if selected else None
        self.typing_detail.delete("1.0", "end")
        if not row:
            return
        lines = [f"第 {row.get('rank')} 名 · {row.get('seat') or '—'} {row.get('name') or '—'}",
                 f"综合评分 {row.get('overall')} · 最快 {row.get('wpm')} 字/分 · "
                 f"平均正确率 {row.get('acc')}%", ""]
        for task in row.get("task_rows") or []:
            lines.append(f"{task.get('name')}：{task.get('line')}")
        if not row.get("task_rows"):
            lines.append("还没有练习数据")
        self.typing_detail.insert("1.0", "\n".join(lines))

    def _render_drawings(self, drawings):
        for widget in self.drawing_area.winfo_children():
            widget.destroy()
        self.drawing_photos = []
        if not drawings:
            ttk.Label(self.drawing_area, text="还没有同学提交画图作品。\n学生完成画板或拼豆后，作品会显示在这里。",
                      style="Muted.TLabel", justify="center").grid(
                          row=0, column=0, columnspan=3, sticky="nsew", pady=48)
            return
        section_row = 0
        for kind, title in (("draw", "画图题"), ("beads", "拼豆题")):
            group = [item for item in drawings if (item.get("kind") or "draw") == kind]
            if not group:
                continue
            ttk.Label(self.drawing_area, text=f"{title}（{len(group)} 份）",
                      font=(FONT, ui_theme.fs(13), "bold"), foreground=BLUE).grid(
                          row=section_row, column=0, columnspan=3,
                          sticky="w", padx=8, pady=(12, 4))
            content = ttk.Frame(self.drawing_area)
            content.grid(row=section_row + 1, column=0, columnspan=3,
                         sticky="nsew", padx=4, pady=4)
            for column in range(3):
                content.columnconfigure(column, weight=1)
            for index, drawing in enumerate(group):
                card = ttk.Frame(content, padding=8)
                card.grid(row=index // 3, column=index % 3, sticky="nsew", padx=8, pady=8)
                content.rowconfigure(index // 3, weight=1)
                path = _safe_drawing_path(drawing.get("saved_path"))
                photo = None
                if path:
                    try:
                        with Image.open(path) as source:
                            image = source.convert("RGB")
                        image.thumbnail((240, 160), Image.Resampling.LANCZOS)
                        photo = ImageTk.PhotoImage(image)
                    except Exception:
                        photo = None
                if photo:
                    self.drawing_photos.append(photo)
                    label = tk.Label(card, image=photo, bg=CARD, cursor="hand2")
                    label.pack()
                    label.bind("<Double-1>", lambda event, item=drawing: self._open_drawing(item))
                else:
                    tk.Label(card, text="图片无法预览", bg=CARD, fg=GRAY,
                             width=28, height=10).pack()
                name = f"{drawing.get('seat') or '—'} {drawing.get('name') or drawing.get('hostname') or '—'}"
                tk.Label(card, text=name, bg=CARD, fg=INK, font=(FONT, ui_theme.fs(10))).pack(pady=4)
            section_row += 2

    def _open_drawing(self, drawing):
        win = tk.Toplevel(self.top)
        win.title(f"作品 · {drawing.get('name') or drawing.get('hostname') or ''}")
        win.configure(bg=BG)
        path = _safe_drawing_path(drawing.get("saved_path"))
        if path:
            try:
                with Image.open(path) as source:
                    image = source.convert("RGB")
                image.thumbnail((1000, 700), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(image)
                win._photo = photo
                tk.Label(win, image=photo, bg=CARD).pack(padx=16, pady=16)
            except Exception:
                ttk.Label(win, text="原图不存在或无法读取。").pack(padx=24, pady=24)
        else:
            ttk.Label(win, text="原图不存在或无法读取。").pack(padx=24, pady=24)
        ttk.Button(win, text="关闭", command=win.destroy).pack(pady=(0, 14))
        ui_theme.center_on_parent(win, self.top)

    def _close(self):
        if self.app.busy:
            mb.showinfo("请稍候", "当前操作尚未完成。", parent=self.top)
            return
        self.top.destroy()


class BarChart(tk.Canvas):
    def __init__(self, master, title, items, horizontal=False, suffix="", **kwargs):
        super().__init__(master, bg=CARD, highlightthickness=0, height=220, **kwargs)
        self.title = title
        self.items = list(items or [])
        self.horizontal = horizontal
        self.suffix = suffix
        self.bind("<Configure>", lambda event: self.draw())

    def draw(self):
        self.delete("all")
        width = max(self.winfo_width(), 320)
        height = max(self.winfo_height(), 220)
        if self.title:
            self.create_text(16, 18, text=self.title, anchor="w", fill=INK,
                             font=(FONT, ui_theme.fs(11), "bold"))
        if not self.items:
            self.create_text(width / 2, height / 2, text="暂无数据", fill=GRAY,
                             font=(FONT, ui_theme.fs(10)))
            return
        if self.horizontal:
            self._draw_horizontal(width, height)
        else:
            self._draw_vertical(width, height)

    def _draw_horizontal(self, width, height):
        items = self.items[:24]
        left, right = 150, width - 42
        top, bottom = 42, height - 24
        maximum = max([float(value or 0) for _label, value, _color in items] + [1])
        row_height = (bottom - top) / max(len(items), 1)
        bar_height = min(20, max(8, row_height * 0.55))
        for index, (label, value, color) in enumerate(items):
            y = top + row_height * (index + 0.5)
            self.create_text(left - 10, y, text=str(label)[:18], anchor="e",
                             fill=GRAY, font=(FONT, ui_theme.fs(8)))
            bar_width = max(0, (right - left) * float(value or 0) / maximum)
            self.create_rectangle(left, y - bar_height / 2, left + bar_width,
                                  y + bar_height / 2, fill=color or BLUE, outline="")
            self.create_text(left + bar_width + 6, y,
                             text=f"{value:g}{self.suffix}", anchor="w",
                             fill=INK, font=(FONT, ui_theme.fs(8)))

    def _draw_vertical(self, width, height):
        left, right = 44, width - 24
        top, bottom = 48, height - 52
        maximum = max([float(value or 0) for _label, value, _color in self.items] + [1])
        step = (right - left) / max(len(self.items), 1)
        bar_width = min(54, step * 0.55)
        for index, (label, value, color) in enumerate(self.items):
            x = left + step * (index + 0.5)
            bar_height = max(0, (bottom - top) * float(value or 0) / maximum)
            self.create_rectangle(x - bar_width / 2, bottom - bar_height,
                                  x + bar_width / 2, bottom,
                                  fill=color or BLUE, outline="")
            self.create_text(x, bottom - bar_height - 8, text=f"{value:g}{self.suffix}",
                             anchor="s", fill=INK, font=(FONT, ui_theme.fs(9)))
            self.create_text(x, bottom + 14, text=str(label), anchor="n",
                             fill=GRAY, font=(FONT, ui_theme.fs(8)))


class ChartsWindow:
    def __init__(self, main, exam):
        self.main = main
        self.app = main.app
        self.api = main.api
        self.exam = exam
        self.eid = exam["id"]
        self.controls = []
        self.auto_var = tk.BooleanVar(value=True)
        self.top = tk.Toplevel(main.root)
        self.top.title(f"成绩图表 · {exam.get('title', '')}")
        self.top.transient(main.root)
        width, height = ui_theme.fit_window(
            self.top, 1240, min(800, self.top.winfo_screenheight() - 60))
        self.top.geometry(f"{width}x{height}")
        self.top.minsize(min(1000, self.top.winfo_screenwidth() - 40),
                         min(660, self.top.winfo_screenheight() - 40))
        self.top.configure(bg=BG)
        _iconify(self.top)
        self.top.protocol("WM_DELETE_WINDOW", self._close)
        self._build()
        ui_theme.apply_to_tk(self.top, getattr(main.app, "ui_tokens", _UI))
        ui_theme.center_on_parent(self.top, main.root)
        self._load()
        self._schedule_refresh()

    def _build(self):
        outer = ttk.Frame(self.top, padding=16)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(2, weight=1)
        head = ttk.Frame(outer)
        head.grid(row=0, column=0, sticky="ew")
        ttk.Label(head, text=self.exam.get("title") or "成绩图表",
                  font=(FONT, ui_theme.fs(16), "bold")).pack(side="left")
        self.tip = ttk.Label(head, text="正在加载图表…", style="Muted.TLabel")
        self.tip.pack(side="right")
        bar = ttk.Frame(outer)
        bar.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        ttk.Checkbutton(bar, text="每 5 秒自动刷新", variable=self.auto_var).pack(side="left")
        refresh = ttk.Button(bar, text="立即刷新", command=self._load)
        refresh.pack(side="left", padx=8)
        close = ttk.Button(bar, text="关闭", command=self._close)
        close.pack(side="right")
        self.controls.extend((self.auto_var, refresh, close))
        self.summary = ttk.Frame(outer)
        self.summary.grid(row=1, column=0, sticky="ew", pady=6)
        scroll = ScrollableFrame(outer)
        scroll.grid(row=2, column=0, sticky="nsew")
        self.chart_area = scroll.inner
        self.chart_area.columnconfigure(0, weight=1)
        self.chart_area.columnconfigure(1, weight=1)

    def _load(self):
        if self.app.busy:
            return

        def success(result):
            try:
                if not self.top.winfo_exists():
                    return
            except tk.TclError:
                return
            if result.get("ok"):
                self._populate(result)
                self.tip.configure(text="图表已更新", foreground=GREEN)
            else:
                self.tip.configure(text=f"加载失败：{result.get('msg', '')}",
                                   foreground=RED)

        self.app.task(lambda: self.api.stats(self.eid), success,
                      error=lambda exc: self.tip.configure(
                          text=f"加载失败：{exc}", foreground=RED),
                      controls=self.controls, status=self.tip,
                      busy_text="正在加载成绩图表…")

    def _populate(self, result):
        for widget in self.summary.winfo_children():
            widget.destroy()
        summary = result.get("summary") or {}
        stats = [
            ("学生数", summary.get("count", 0), BLUE),
            ("已交卷", summary.get("submitted", 0), GREEN),
            ("平均得分率", f"{summary.get('avg_pct', 0)}%", BLUE),
            ("及格率", f"{summary.get('pass_rate', 0)}%", GREEN),
            ("优秀率", f"{summary.get('good_rate', 0)}%", ORANGE),
            ("最高分", summary.get("max", 0), BLUE),
        ]
        card_styles = ("Mint.TFrame", "Sky.TFrame", "Lemon.TFrame",
                       "Mint.TFrame", "Coral.TFrame", "Lavender.TFrame")
        for index, (label, value, color) in enumerate(stats):
            card = ttk.Frame(self.summary, style=card_styles[index], padding=10)
            card.grid(row=0, column=index, sticky="ew", padx=5)
            ttk.Label(card, text=str(value), font=(FONT, ui_theme.fs(16), "bold"),
                      foreground=color).pack()
            ttk.Label(card, text=label, style="Muted.TLabel").pack()
            self.summary.columnconfigure(index, weight=1)

        for widget in self.chart_area.winfo_children():
            widget.destroy()
        dist = result.get("dist") or {}
        dist_items = list(zip(dist.get("labels") or [], dist.get("values") or [],
                              [RED, ORANGE, BLUE, "#0891B2", GREEN]))
        question_items = []
        for item in sorted(result.get("questions") or [], key=lambda row: row.get("rate", 0)):
            question_items.append((f"第{item.get('no')}题 {item.get('qtype')}",
                                   item.get("rate") or 0,
                                   GREEN if (item.get("rate") or 0) >= 85 else
                                   BLUE if (item.get("rate") or 0) >= 70 else
                                   ORANGE if (item.get("rate") or 0) >= 60 else RED))
        check_items = [(item.get("name") or "评分点", item.get("rate") or 0,
                        GREEN if (item.get("rate") or 0) >= 85 else
                        BLUE if (item.get("rate") or 0) >= 70 else
                        ORANGE if (item.get("rate") or 0) >= 60 else RED)
                       for item in (result.get("checks") or [])[:14]]
        ranking = sorted(result.get("rows") or [], key=lambda row: row.get("total") or 0,
                         reverse=True)[:20]
        rank_items = [((row.get("seat") or "—") + " " + (row.get("name") or row.get("hostname") or "—"),
                       row.get("total") or 0, BLUE) for row in ranking]

        self._chart_card(0, 0, "分数段分布", dist_items)
        self._chart_card(0, 1, "及格率 / 优秀率", [
            ("及格率", summary.get("pass_rate") or 0, GREEN),
            ("优秀率", summary.get("good_rate") or 0, ORANGE),
        ], suffix="%")
        self._chart_card(1, 0, "各题得分率（得分率低的排前面）", question_items, horizontal=True, suffix="%")
        self._chart_card(1, 1, "实操评分点得分率", check_items, horizontal=True, suffix="%")
        self._chart_card(2, 0, "成绩排名（前 20 名）", list(reversed(rank_items)), horizontal=True)
        live = result.get("live") or {}
        self._chart_card(2, 1, "在线与交卷", [
            ("在线", live.get("online", 0), BLUE),
            ("已交卷", summary.get("submitted", 0), GREEN),
            ("未交卷", max(0, (summary.get("count") or 0) - (summary.get("submitted") or 0)), ORANGE),
        ])

    def _chart_card(self, row, column, title, items, horizontal=False, suffix=""):
        frame = ttk.LabelFrame(self.chart_area, text=title, style="Card.TLabelframe",
                               padding=10)
        frame.grid(row=row, column=column, sticky="nsew", padx=8, pady=8)
        self.chart_area.rowconfigure(row, weight=1)
        chart = BarChart(frame, "", items, horizontal=horizontal, suffix=suffix)
        chart.pack(fill="both", expand=True)

    def _schedule_refresh(self):
        def tick():
            try:
                if not self.top.winfo_exists():
                    return
            except tk.TclError:
                return
            if self.auto_var.get() and not self.app.busy:
                self._load()
            self.top.after(5000, tick)

        self.top.after(5000, tick)

    def _close(self):
        if self.app.busy:
            mb.showinfo("请稍候", "当前操作尚未完成。", parent=self.top)
            return
        self.top.destroy()

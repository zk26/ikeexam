# -*- coding: utf-8 -*-
"""
拼豆创作（beads）—— 学生端

画图题第二种样式：在格子板上一格一粒彩豆拼图（拼豆 / 豆豆画）。
左边：选颜色（含自定义颜色）+ 素材图；中间：拼豆板。
点素材图只出一层灰色底稿标出位置，豆豆要孩子自己按颜色放上去。
内容存在 client.drawing_state()["beads"]（跨标签共享，切页不丢），
导出一张压缩图和自由画走同一条上传链路（drawing_ui.export_state 分发）。
右上角「上一题 / 保存」+ 保存指示灯 + 改动自动保存（AutoSaveMixin 共用）。
"""
import base64
import os
import sys
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

SRC_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)
from ikeexam.shared import ui_theme

from drawing_ui import AutoSaveMixin

_UI = ui_theme.LIGHT
FONT = ui_theme.pick_family()
BG = _UI["bg"]
CARD = _UI["surface"]
BLUE = _UI["primary"]
GREEN = _UI["success"]
RED = _UI["danger"]
GRAY = _UI["text_muted"]
INK = _UI["text_strong"]
LINE = _UI["border"]
# 素材底稿：只标位置，不算作品
GHOST_FILL = "#e5e7eb"
GHOST_LINE = "#cbd5e1"
# 空格子的网格线：淡到不抢眼，但能看出格子在哪
GRID_LINE = "#eef2f7"

# 彩豆颜色（拼豆常见色，挑对比清晰、小孩喜欢的）
BEAD_COLORS = [
    ("红", "#e11d48"), ("橙", "#ea580c"), ("黄", "#f59e0b"), ("浅绿", "#84cc16"),
    ("绿", "#16a34a"), ("青", "#06b6d4"), ("蓝", "#2563eb"), ("深蓝", "#1e3a8a"),
    ("紫", "#7c3aed"), ("粉", "#ec4899"), ("浅粉", "#f9a8d4"), ("棕", "#92400e"),
    ("肤色", "#fcd9b8"), ("黑", "#1f2937"), ("灰", "#9ca3af"), ("白", "#f8fafc"),
    ("米白", "#fef3c7"), ("浅蓝", "#93c5fd"),
]

# ============================================================
# 素材图案（16×16 点阵，一格一豆）：小孩喜欢的常见图案
#   字母 → 颜色；"." = 空格子。点素材图 = 按它起稿，孩子再自由改。
# ============================================================
PATTERNS = [
    {"name": "爱心", "colors": {"R": "#e11d48", "W": "#f9a8d4"}, "grid": [
        "...RRR...RRR....",
        "..RRRRR.RRRRR...",
        ".RRRRRRRRRRRRR..",
        ".RWWRRRRRRRRRR..",
        ".RWWRRRRRRRRRR..",
        ".RRRRRRRRRRRRR..",
        "..RRRRRRRRRRR...",
        "...RRRRRRRRR....",
        "....RRRRRRR.....",
        ".....RRRRR......",
        "......RRR.......",
        ".......R........",
    ]},
    {"name": "星星", "colors": {"Y": "#f59e0b", "W": "#fbbf24"}, "grid": [
        ".......YY.......",
        "......YYYY......",
        ".....WYYYYY.....",
        ".....WYYYYY.....",
        "....YYYYYYYY....",
        "YYYYYYYYYYYYYYYY",
        "YYYYYYYYYYYYYYYY",
        "....YYYYYYYY....",
        "....YYYYYYYY....",
        ".....YYYYYY.....",
        ".....YYYYYY.....",
        "......YYYY......",
        ".......YY.......",
    ]},
    {"name": "小花", "colors": {"P": "#ec4899", "Y": "#f59e0b",
                          "G": "#16a34a", "L": "#84cc16"}, "grid": [
        "......PPPP......",
        ".....PPPPPP.....",
        "....PPPPPPPP....",
        "...PPPPPPPPPP...",
        "...PPPYYYYPPP...",
        "...PPPYYYYPPP...",
        "...PPPYYYYPPP...",
        "...PPPYYYYPPP...",
        "....PPPPPPPP....",
        ".....PPPPPP.....",
        "......PPPP......",
        ".......GG.......",
        ".......GG.......",
        "....LLGGG.......",
        "....LL.GG.......",
        ".......GG.......",
    ]},
    {"name": "小鱼", "colors": {"O": "#ea580c", "Y": "#f59e0b",
                          "W": "#f8fafc", "K": "#1f2937",
                          "B": "#2563eb"}, "grid": [
        "............B...",
        "...........BB...",
        ".....OOOOO......",
        "...OOOOOOOOOO...",
        "..OOOOOOOOOOOO..",
        ".OOYOOOOOOOOOOO.",
        ".OOYKOOOOOOOOOO.",
        ".OOOOOOOOOOOOOO.",
        "..OOOOOOOOOOOO..",
        "...OOOOOOOOOO...",
        ".....OOOOO......",
        "......OOO.......",
        ".......O........",
    ]},
    {"name": "小鸭", "colors": {"Y": "#f59e0b", "W": "#fef3c7",
                          "O": "#ea580c", "K": "#1f2937"}, "grid": [
        "......YYYY......",
        ".....YYYYYY.....",
        ".....YYKYYY.....",
        ".....YYYYYYY....",
        "......OOOO......",
        ".....YYYYYY.....",
        "....YYYYYYYY....",
        "...YYYYYYYYYY...",
        "...YYWYYYYYYY...",
        "...YYWYYYYYYY...",
        "...YYYYYYYYYY...",
        "....YYYYYYYY....",
        ".....YYYYYY.....",
        "....OO..OO......",
        "...OO....OO.....",
    ]},
    {"name": "小猫", "colors": {"O": "#ea580c", "W": "#f8fafc",
                          "P": "#f9a8d4", "K": "#1f2937"}, "grid": [
        "..OO........OO..",
        ".OOOO......OOOO.",
        ".OOOOOOOOOOOOOO.",
        ".OOKOOOOOOOOKOO.",
        ".OOKOOOOOOOOKOO.",
        ".OOOOOOOOOOOOOO.",
        ".OOOOOOWWOOOOOO.",
        ".OOOOOOPKOOOOOO.",
        ".OOOOOOWWOOOOOO.",
        ".OOOOOOOOOOOOOO.",
        "..OOOOOOOOOOOO..",
        "...OOOOOOOOOO...",
        "...K........K...",
    ]},
    {"name": "冰淇淋", "colors": {"P": "#f9a8d4", "R": "#e11d48",
                           "D": "#d97706", "W": "#fef3c7"}, "grid": [
        ".......RR.......",
        "......PPPP......",
        ".....PPPPPP.....",
        "....PPWPPPPP....",
        "...PPPPPPPPPP...",
        "...PPPPPPPPPP...",
        "...PPPPPPPPPP...",
        "....DDDDDDDD....",
        "....DDDDDDDD....",
        ".....DDDDDD.....",
        ".....DDDDDD.....",
        "......DDDD......",
        "......DDDD......",
        ".......DD.......",
    ]},
    {"name": "蘑菇", "colors": {"R": "#e11d48", "W": "#f8fafc",
                          "C": "#fef3c7"}, "grid": [
        ".....RRRRRR.....",
        "...RRRRRRRRRR...",
        "..RRRWRRRRWRRR..",
        ".RRRRRWRRWRRRRR.",
        ".RRRRRRRRRRRRRR.",
        ".RRWRRRRRRRRWRR.",
        ".RRRRRRRRRRRRRR.",
        "..RRRRRWRRRRRR..",
        "...RRRRRRRRRR...",
        "....CCCCCCCC....",
        "....CWCCCCWC....",
        "....CCCCCCCC....",
        "....CCCCCCCC....",
        ".....CCCCCC.....",
    ]},
]


# ============================================================
# 导出 / 缩略图
# ============================================================
def render_beads_png(board, cell=24):
    """拼豆板 → 压缩 PNG（白底淡格子 + 一格一粒圆豆）→ (bytes, ".png")"""
    import io
    from PIL import Image, ImageDraw
    rows = len(board)
    cols = len(board[0]) if rows else 0
    if not rows or not cols:
        cols = rows = 1
        board = [[None]]
    pad = max(6, cell // 2)
    w = cols * cell + pad * 2
    h = rows * cell + pad * 2
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    for c in range(cols + 1):
        x = pad + c * cell
        d.line([x, pad, x, pad + rows * cell], fill="#e2e8f0")
    for r in range(rows + 1):
        y = pad + r * cell
        d.line([pad, y, pad + cols * cell, y], fill="#e2e8f0")
    m = max(1, cell // 9)
    for r in range(rows):
        for c in range(cols):
            col = board[r][c]
            if not col:
                continue
            x0, y0 = pad + c * cell, pad + r * cell
            d.ellipse([x0 + m, y0 + m, x0 + cell - m, y0 + cell - m],
                      fill=col, outline="#94a3b8")
    d.rectangle([pad, pad, pad + cols * cell, pad + rows * cell],
                outline="#cbd5e1", width=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue(), ".png"


def _pattern_board(pat):
    colors = pat.get("colors") or {}
    return [[colors.get(ch) for ch in line] for line in pat.get("grid") or []]


def pattern_thumb_png(pat, cell=7):
    """素材图缩略图（和拼豆板同一套画法，看起来就是拼好的豆）→ PNG bytes"""
    return render_beads_png(_pattern_board(pat), cell=cell)[0]


def _photo(png):
    return tk.PhotoImage(data=base64.b64encode(png))


# ============================================================
# 素材图（参考图也并在这里）：点一下只出灰色底稿，豆豆要自己放
# ============================================================
def assets_dir():
    """素材图目录（PyInstaller 打包后在临时目录里，源码运行在本文件旁）"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "beads_assets")


def list_reference_images():
    """beads_assets 里所有 PNG/JPG → [(文件名, 完整路径), ...]，按名字排序"""
    d = assets_dir()
    if not os.path.isdir(d):
        return []
    out = []
    for fn in sorted(os.listdir(d)):
        if fn.lower().endswith((".png", ".jpg", ".jpeg", ".gif")):
            out.append((os.path.splitext(fn)[0], os.path.join(d, fn)))
    return out


def _ref_thumb(path, max_px=88):
    """素材图缩略图 PhotoImage（等比缩到 max_px 内）"""
    from PIL import Image
    img = Image.open(path).convert("RGB")
    img.thumbnail((max_px, max_px))
    import io
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()))


def _image_ghost_grid(path, n):
    """把一张图片压成 n×n 底稿：不是白底的像素都算「这里要放豆」。"""
    try:
        from PIL import Image
        img = Image.open(path).convert("RGBA")
    except Exception:
        return None
    img.thumbnail((n, n))
    w, h = img.size
    grid = [[False] * n for _ in range(n)]
    top, left = max(0, (n - h) // 2), max(0, (n - w) // 2)
    px = img.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 40 or (r > 235 and g > 235 and b > 235):
                continue
            if top + y < n and left + x < n:
                grid[top + y][left + x] = True
    return grid


# ============================================================
# 面板
# ============================================================
class BeadPanel(tk.Frame, AutoSaveMixin):
    # 上传用的小题类型：beads=拼豆题
    kind = "beads"

    def __init__(self, parent, client, cfg, on_save=None, on_prev=None,
                 on_next=None, next_label=None):
        super().__init__(parent, bg=BG)
        self.client = client
        self.cfg = cfg or {}
        self._init_autosave(on_save, on_prev, on_next, next_label)
        self.bind("<Destroy>", self._cleanup)
        self.tool = "fill"                 # fill（放豆）/ eraser（拿走）
        self.color = BEAD_COLORS[0][1]
        self.custom_color = ""
        self._undo_stack = []
        self._last_cell = None

        # 格子数：老师可配（16~36），默认 28×28
        try:
            self.n = max(16, min(36, int(self.cfg.get("grid") or 28)))
        except (TypeError, ValueError):
            self.n = 28
        st = client.drawing_state(self.kind)
        board = st.get("beads")
        if not board or len(board) != self.n or len(board[0]) != self.n:
            board = [[None] * self.n for _ in range(self.n)]
            st["beads"] = board
        self.board = board
        self.ghost = [[False] * self.n for _ in range(self.n)]

        brief = (self.cfg.get("brief") or "").strip()
        if brief:
            tip = tk.Label(self, text="画题要求：" + brief, bg="#eff6ff",
                           fg="#1d4ed8", font=(FONT, ui_theme.fs(12)), justify="left",
                           wraplength=1100, anchor="w")
            tip.pack(fill="x", padx=12, pady=(10, 2))

        self._build_toolbar()
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=12, pady=6)
        self._build_side_panel(body)

        self.cell = self._fit_cell(600, 600)
        board_wrap = tk.Frame(body, bg=BG)
        board_wrap.pack(side="left", fill="both", expand=True)
        self.board_wrap = board_wrap
        # 画布保持正方形并居中：格子按可用空间的短边算，右边不会空出一大块。
        self.canvas = tk.Canvas(
            board_wrap, width=self.n * self.cell, height=self.n * self.cell,
            bg="white", highlightthickness=2, highlightbackground=LINE,
            cursor="crosshair")
        self.canvas.pack(anchor="center", expand=True)
        self.canvas.bind("<Button-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag_paint)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Button-3>", self._erase_at_event)
        self.canvas.bind("<Control-z>", lambda e: self._undo())
        board_wrap.bind("<Configure>", self._resize_grid)
        self._draw_grid()

        self.status = tk.Label(self, text="", bg=BG, fg=GRAY, font=(FONT, ui_theme.fs(11)))
        self.status.pack(fill="x", padx=14, pady=(2, 8))
        self._set_status("点格子放豆豆（按住拖可以连着放）；左边点素材图只出灰色底稿，"
                         "照着底稿把豆豆放上去；改动会自动保存")
        if self._has_art():
            self._touch()                  # 切回来先补存一份
        else:
            self._set_save_dot("empty")

    # ---------- 界面 ----------
    def _build_toolbar(self):
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=12, pady=(8, 2))
        self.tool_btns = {}
        for key, label in (("fill", "放豆豆"), ("eraser", "橡皮（拿走）")):
            b = tk.Button(bar, text=label, command=lambda k=key: self._set_tool(k),
                          bg="white", fg=INK, font=(FONT, ui_theme.fs(10)), padx=8, pady=3,
                          relief="solid", bd=1, cursor="hand2")
            b.pack(side="left", padx=2)
            self.tool_btns[key] = b
        tk.Button(bar, text="撤销一步", command=self._undo, bg="white", fg=INK,
                  font=(FONT, ui_theme.fs(10)), padx=8, pady=3, relief="solid", bd=1,
                  cursor="hand2").pack(side="left", padx=(12, 2))
        tk.Button(bar, text="清空画布", command=self._clear, bg="white", fg=RED,
                  font=(FONT, ui_theme.fs(10)), padx=8, pady=3, relief="solid", bd=1,
                  cursor="hand2").pack(side="left", padx=2)
        tk.Button(bar, text="清除底稿", command=self._clear_ghost, bg="white", fg=INK,
                  font=(FONT, ui_theme.fs(10)), padx=8, pady=3, relief="solid", bd=1,
                  cursor="hand2").pack(side="left", padx=2)
        self._build_save_cluster(bar)      # 右上角：上一题 / 保存 / 保存指示灯
        self._set_tool("fill")

    def _build_side_panel(self, body):
        panel = tk.Frame(body, bg=CARD, width=250, highlightthickness=1,
                         highlightbackground=LINE)
        panel.pack(side="left", fill="y", padx=(0, 8))
        panel.pack_propagate(False)

        tk.Label(panel, text="选颜色", bg=CARD, fg=INK,
                 font=(FONT, ui_theme.fs(12), "bold")).pack(anchor="w", padx=10, pady=(10, 4))
        grid = tk.Frame(panel, bg=CARD)
        grid.pack(padx=8)
        self.color_btns = []
        for i, (name, hexv) in enumerate(BEAD_COLORS):
            b = tk.Button(grid, bg=hexv, width=2,
                          command=lambda h=hexv: self._set_color(h),
                          relief="solid", bd=1, cursor="hand2",
                          activebackground=hexv)
            b.grid(row=i // 6, column=i % 6, padx=2, pady=2)
            self.color_btns.append((hexv, b))
        custom = tk.Frame(panel, bg=CARD)
        custom.pack(anchor="w", padx=10, pady=(6, 0))
        self.custom_swatch = tk.Button(
            custom, bg="white", width=2, relief="solid", bd=1, cursor="hand2",
            command=self._pick_custom_color)
        self.custom_swatch.pack(side="left")
        tk.Button(custom, text="自定义颜色", command=self._pick_custom_color,
                  bg="white", fg=INK, font=(FONT, ui_theme.fs(10)), padx=6, pady=2,
                  relief="solid", bd=1, cursor="hand2").pack(side="left", padx=4)

        tk.Label(panel, text="素材图（点一下出底稿）", bg=CARD, fg=INK,
                 font=(FONT, ui_theme.fs(12), "bold")).pack(anchor="w", padx=10,
                                               pady=(12, 2))
        tk.Label(panel, text="底稿只是用灰色标出位置，豆豆要自己按颜色放上去",
                 bg=CARD, fg=GRAY, font=(FONT, ui_theme.fs(9)), justify="left",
                 wraplength=220).pack(anchor="w", padx=10, pady=(0, 4))
        # 素材图数量不定（内置图案 + 全部参考图），放进可滚动的区域，窗口矮也都能点到
        holder = tk.Frame(panel, bg=CARD)
        holder.pack(fill="both", expand=True, padx=6, pady=(0, 8))
        scroller = tk.Canvas(holder, bg=CARD, highlightthickness=0, bd=0)
        bar = ttk.Scrollbar(holder, orient="vertical", command=scroller.yview)
        scroller.configure(yscrollcommand=bar.set)
        scroller.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        grid2 = tk.Frame(scroller, bg=CARD)
        _win = scroller.create_window((0, 0), window=grid2, anchor="nw")
        grid2.bind("<Configure>",
                   lambda e: scroller.configure(scrollregion=scroller.bbox("all")))
        scroller.bind("<Configure>",
                      lambda e: scroller.itemconfigure(_win, width=e.width))
        ui_theme.bind_mousewheel(scroller, scroller, recursive=True)
        self._thumb_photos = []
        materials = [("pattern", pat) for pat in PATTERNS]
        materials += [("image", ref) for ref in list_reference_images()]
        for i, (kind, data) in enumerate(materials):
            try:
                if kind == "pattern":
                    ph = _photo(pattern_thumb_png(data, cell=5))
                    title = data.get("name") or "?"
                else:
                    ph = _ref_thumb(data[1])
                    title = data[0]
                self._thumb_photos.append(ph)
                b = tk.Button(grid2, image=ph,
                              command=lambda k=kind, d=data: self._pick_material(k, d),
                              relief="solid", bd=1, cursor="hand2", bg="white",
                              activebackground=LINE)
            except Exception as e:
                print(f"[拼豆] 素材图加载失败 {kind}: {e}", flush=True)
                title = (data.get("name") if kind == "pattern" else data[0]) or "?"
                b = tk.Button(grid2, text=title, width=8,
                              command=lambda k=kind, d=data: self._pick_material(k, d),
                              relief="solid", bd=1, cursor="hand2")
            b.grid(row=i // 2, column=i % 2, padx=3, pady=3)

    def _pick_custom_color(self):
        chosen = colorchooser.askcolor(color=self.color, parent=self)[1]
        if not chosen:
            return
        self.custom_color = chosen.lower()
        self.custom_swatch.config(bg=self.custom_color,
                                  activebackground=self.custom_color)
        self._set_color(self.custom_color)

    def _pick_material(self, kind, data):
        """点素材图：只出灰色底稿，不直接画好。"""
        if kind == "pattern":
            self._apply_ghost(_pattern_board(data), data.get("name") or "素材")
        else:
            title, path = data
            grid = _image_ghost_grid(path, self.n)
            if grid is None:
                self._set_status(f"「{title}」读不出来，换一张素材试试")
                return
            self._apply_ghost(grid, title)

    def _apply_ghost(self, grid, name):
        rows = len(grid)
        cols = len(grid[0]) if rows else 0
        top = max(0, (self.n - rows) // 2)
        left = max(0, (self.n - cols) // 2)
        ghost = [[False] * self.n for _ in range(self.n)]
        for r in range(rows):
            for c in range(cols):
                if grid[r][c] and top + r < self.n and left + c < self.n:
                    ghost[top + r][left + c] = True
        self.ghost = ghost
        self._draw_grid()
        self._set_status(f"已显示「{name}」的灰色底稿，照着它把豆豆放上去")

    def _clear_ghost(self):
        if not any(any(row) for row in self.ghost):
            return
        self.ghost = [[False] * self.n for _ in range(self.n)]
        self._draw_grid()
        self._set_status("底稿已清除")

    def _set_status(self, msg):
        if hasattr(self, "status"):      # 建工具栏时状态栏还没创建
            self.status.config(text=msg)

    def _set_tool(self, key):
        self.tool = key
        for k, b in self.tool_btns.items():
            b.config(bg=(BLUE if k == key else "white"),
                     fg=("white" if k == key else INK))
        if hasattr(self, "canvas"):      # 建工具栏时画布还没创建
            self.canvas.config(
                cursor=("circle" if key == "eraser" else "crosshair"))
        self._set_status("橡皮：点格子把豆拿走" if key == "eraser"
                         else "放豆豆：点格子放一粒（按住拖连着放）")

    def _set_color(self, c):
        self.color = c
        self.tool = "fill"
        for k, b in self.tool_btns.items():
            b.config(bg=(BLUE if k == "fill" else "white"),
                     fg=("white" if k == "fill" else INK))
        for cc, b in self.color_btns:
            b.config(relief=("sunken" if cc == c else "solid"))
        if getattr(self, "custom_swatch", None) is not None:
            self.custom_swatch.config(
                relief=("sunken" if c == self.custom_color else "solid"))

    # ---------- 画布 ----------
    def _fit_cell(self, width, height):
        """格子大小自适应可用区域，让整块板子正好是正方形。"""
        return max(8, (min(width, height) - 4) // self.n)

    def _resize_grid(self, event):
        cell = self._fit_cell(event.width, event.height)
        if cell != self.cell:
            self.cell = cell
            self.canvas.configure(width=self.n * cell, height=self.n * cell)
            self._draw_grid()

    def _draw_grid(self):
        cv = self.canvas
        cv.delete("all")
        size = self.n * self.cell
        for i in range(self.n + 1):
            p = i * self.cell
            cv.create_line(p, 0, p, size, fill=GRID_LINE, tags="gridline")
            cv.create_line(0, p, size, p, fill=GRID_LINE, tags="gridline")
        self.cell_items = []
        for r in range(self.n):
            row_items = []
            for c in range(self.n):
                x0, y0 = c * self.cell, r * self.cell
                it = cv.create_oval(x0 + 2, y0 + 2,
                                    x0 + self.cell - 2, y0 + self.cell - 2,
                                    outline="", tags=("cell", f"r{r}c{c}"))
                row_items.append(it)
            self.cell_items.append(row_items)
        for r in range(self.n):
            for c in range(self.n):
                self._refresh_cell(r, c)

    def _refresh_cell(self, r, c):
        """一格的样子：有豆显示豆，有底稿显示灰色底稿，都没有就空着。"""
        it = self.cell_items[r][c]
        col = self.board[r][c]
        if col:
            self.canvas.itemconfig(it, fill=col, outline="#94a3b8")
        elif self.ghost[r][c]:
            self.canvas.itemconfig(it, fill=GHOST_FILL, outline=GHOST_LINE)
        else:
            self.canvas.itemconfig(it, fill="", outline="")

    def _cell_at(self, e):
        c = int(self.canvas.canvasx(e.x) // self.cell)
        r = int(self.canvas.canvasy(e.y) // self.cell)
        if 0 <= r < self.n and 0 <= c < self.n:
            return r, c
        return None

    def _press(self, e):
        self._push_undo()
        self._last_cell = None
        self._paint_at(e)

    def _drag_paint(self, e):
        self._paint_at(e)

    def _paint_at(self, e):
        rc = self._cell_at(e)
        if rc is None or rc == self._last_cell:
            return
        self._last_cell = rc
        r, c = rc
        if self.tool == "eraser":
            if self.board[r][c]:
                self.board[r][c] = None
                self._refresh_cell(r, c)
                self._touch()
        else:
            if self.board[r][c] != self.color:
                self.board[r][c] = self.color
                self._refresh_cell(r, c)
                self._touch()

    def _erase_at_event(self, e):
        rc = self._cell_at(e)
        if rc is None:
            return
        r, c = rc
        if self.board[r][c]:
            self._push_undo()
            self.board[r][c] = None
            self._refresh_cell(r, c)
            self._touch()

    def _release(self, e):
        self._last_cell = None

    def _push_undo(self):
        self._undo_stack.append([row[:] for row in self.board])
        del self._undo_stack[:-30]         # 只留最近 30 步

    def _undo(self):
        if not self._undo_stack:
            return
        self.board[:] = self._undo_stack.pop()
        self._draw_grid()
        self._touch()

    def _clear(self):
        if not self._has_art():
            return
        if messagebox.askyesno("清空画布", "确定清掉所有豆豆？（可以撤销一步找回）"):
            self._push_undo()
            for row in self.board:
                for c in range(self.n):
                    row[c] = None
            self._draw_grid()
            self._touch()

    # ---------- 导出 ----------
    def export_png(self):
        return render_beads_png(self.board)

    def _has_art(self):
        return any(any(row) for row in self.board)

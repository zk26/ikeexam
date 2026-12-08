# -*- coding: utf-8 -*-
"""拼豆 / 画板面板冒烟测试：画布尺寸、灰色底稿、自定义颜色。"""
import os
import sys
import tkinter as tk

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src", "ikeexam", "client"))

from ikeexam.client import beads_ui, drawing_ui  # noqa: E402
from tkinter import colorchooser  # noqa: E402


class FakeClient:
    def __init__(self):
        self._state = {}

    def drawing_state(self, kind):
        return self._state.setdefault(kind, {"items": []})


fails = []


def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + (("  " + extra) if extra else ""))
    if not ok:
        fails.append(name)


root = tk.Tk()
root.geometry("1280x800")
root.update()

# ---------- 拼豆 ----------
bp = beads_ui.BeadPanel(root, FakeClient(), {"grid": 28})
bp.pack(fill="both", expand=True)
root.update()

cw, ch = bp.canvas.winfo_width(), bp.canvas.winfo_height()
check("拼豆画布是正方形", cw == ch and cw > 0, f"{cw}x{ch}")
check("拼豆画布完整（格子铺满）", cw >= bp.n * 6, f"n={bp.n} cell={bp.cell}")
check("拼豆画布没有滚动条", not hasattr(bp, "xscroll") and not hasattr(bp, "yscroll"))

# 底稿：点素材只出灰色底稿，不直接上豆
grid = [[False] * bp.n for _ in range(bp.n)]
grid[3][4] = grid[3][5] = True
bp._apply_ghost(grid, "测试")
root.update()
check("点素材只出底稿，不直接放豆",
      bp.board[3][4] is None and bp.ghost[3][4] is True)
item = bp.cell_items[3][4]
check("底稿显示为灰色",
      bp.canvas.itemcget(item, "fill") == beads_ui.GHOST_FILL,
      bp.canvas.itemcget(item, "fill"))

bp.canvas.event_generate("<Button-1>", x=4 * bp.cell + 2, y=3 * bp.cell + 2)
root.update()
check("在底稿上放豆会盖住灰色",
      bp.board[3][4] == bp.color and
      bp.canvas.itemcget(item, "fill") == bp.color)

bp._clear_ghost()
root.update()
check("清除底稿后灰色消失",
      bp.ghost[3][4] is False and bp.canvas.itemcget(item, "fill") == "")

# 自定义颜色
colorchooser.askcolor = lambda **kw: ((1, 2, 3), "#123456")
bp._pick_custom_color()
root.update()
check("拼豆自定义颜色生效", bp.color == "#123456" and bp.custom_color == "#123456")
check("拼豆自定义色块同步", bp.custom_swatch.cget("bg") == "#123456")

# 参考图已并入素材
check("参考图不再是独立区块", not hasattr(bp, "ref_canvas") and not hasattr(bp, "_show_reference"))

# ---------- 画板 ----------
dp = drawing_ui.DrawingPanel(root, FakeClient(), {})
dp.pack(fill="both", expand=True)
root.update()
check("画板初始化颜色", bool(dp.color))

colorchooser.askcolor = lambda **kw: ((9, 9, 9), "#abcdef")
dp._pick_custom_color()
root.update()
check("画板自定义颜色生效", dp.color == "#abcdef" and dp.custom_color == "#abcdef")
check("画板自定义色块同步", dp.custom_swatch.cget("bg") == "#abcdef")

dp._set_color(drawing_ui.PALETTE[1])
root.update()
check("选预设色后色块恢复普通样式", dp.custom_swatch.cget("relief") == "solid")
dp._set_color("#abcdef")
root.update()
check("选自定义色后色块高亮", dp.custom_swatch.cget("relief") == "sunken")

# ---------- 字号自适应 ----------
from ikeexam.shared import ui_theme  # noqa: E402
scale = ui_theme.font_scale()
check("字号系数在合理范围", 1.0 < scale <= 1.5, f"scale={scale}")
check("fs 放大但不过分", ui_theme.fs(10) >= 10 and ui_theme.fs(24) <= 40,
      f"fs(10)={ui_theme.fs(10)} fs(24)={ui_theme.fs(24)}")

root.destroy()
print("\n失败项：", fails if fails else "无")
sys.exit(1 if fails else 0)

# -*- coding: utf-8 -*-
"""答题卡题号按钮：卡片变窄/字号变大后，每个题号都要完整可见，不被裁掉。"""
import os
import sys
import tkinter as tk
from types import SimpleNamespace

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, os.path.join(SRC_DIR, "ikeexam", "client"))

import gui  # noqa: E402
from ikeexam.shared import ui_theme  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(("  PASS " if ok else "  FAIL ") + name + (("  " + str(detail)) if detail else ""))
    if not ok:
        failures.append(name)


def build_app(frame_width, n_questions=12):
    root = tk.Tk()
    root.geometry("900x500+0+0")
    app = gui.App.__new__(gui.App)
    app.root = root
    app.marked = set()

    def goto(i):
        pass

    app.goto_q = goto
    questions = [{"id": i + 1, "qtype": "single"} for i in range(n_questions)]
    app.sheet = SimpleNamespace(questions=questions, answers=set(), index=0)
    app.cur_types = ("single",)

    holder = tk.Frame(root)
    holder.pack(fill="both", expand=True)
    side = tk.Frame(holder, width=frame_width, height=420, padx=14, pady=14,
                    highlightbackground="#000", highlightthickness=2)
    side.pack(side="left", fill="y")
    side.pack_propagate(False)
    app.sheet_frame = tk.Frame(side, bg="#fff")
    app.sheet_frame.pack(fill="both", expand=True, pady=8)
    app.build_card()
    root.update()
    return root, app


print("== 窄卡片（250px，字号放大后固定 5 列会裁掉最后一个）==")
root, app = build_app(250)
fw = app.sheet_frame.winfo_width()
check("卡片宽度已布局", fw > 1, fw)
check("列数按宽度自适应", app._card_cols in (3, 4), app._card_cols)
ok = True
bad = None
for btn in app.card_btns:
    bx = btn.winfo_rootx() - app.sheet_frame.winfo_rootx()
    bw = btn.winfo_width()
    if bx < 0 or bx + bw > fw:
        ok = False
        bad = (btn.cget("text"), bx, bw, fw)
        break
check("所有题号按钮都完整在卡片内", ok, bad)
root.destroy()

print("== 宽卡片（340px）能放下更多列 ==")
root2, app2 = build_app(340)
check("宽卡片列数不少于窄卡片", app2._card_cols >= app._card_cols,
      (app2._card_cols, app._card_cols))
ok2 = True
for btn in app2.card_btns:
    bx = btn.winfo_rootx() - app2.sheet_frame.winfo_rootx()
    if bx < 0 or bx + btn.winfo_width() > app2.sheet_frame.winfo_width():
        ok2 = False
        break
check("宽卡片题号也完整", ok2)
root2.destroy()

print("== 运行中把卡片压窄会自动重排 ==")
root3, app3 = build_app(320)
before = app3._card_cols
for w in app3.sheet_frame.winfo_children():
    pass
app3.sheet_frame.master.configure(width=200)
app3.sheet_frame.master.pack_propagate(False)
root3.update()
check("变窄后列数减少并重排", app3._card_cols < before or before == 1,
      (before, app3._card_cols))
ok3 = True
fw3 = app3.sheet_frame.winfo_width()
for btn in app3.card_btns:
    bx = btn.winfo_rootx() - app3.sheet_frame.winfo_rootx()
    if bx < 0 or bx + btn.winfo_width() > fw3:
        ok3 = False
        break
check("重排后题号仍完整", ok3)
root3.destroy()

print("\n" + ("[OK] 答题卡自适应通过" if not failures
              else f"[FAIL] {len(failures)} 条未过: {failures}"))
sys.exit(1 if failures else 0)

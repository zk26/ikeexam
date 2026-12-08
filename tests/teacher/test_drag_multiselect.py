# -*- coding: utf-8 -*-
"""多选列表：按住左键拖拽能连续多选（考试列表 / 成绩列表）。"""
import os
import sys
import tkinter as tk

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, os.path.join(SRC_DIR, "ikeexam", "teacher"))

from ikeexam.shared import ui_theme  # noqa: E402
from ikeexam.teacher import teacher_app as ta  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(("  PASS " if ok else "  FAIL ") + name + (("  " + str(detail)) if detail else ""))
    if not ok:
        failures.append(name)


root = tk.Tk()
root.geometry("1200x400+0+0")
ui_theme.apply_theme(root)
root.update()

holder, tree = ta.make_tree(
    root, ("id", "code", "title"), ("ID", "编号", "名称"),
    (50, 150, 300), stretch="title", height=8, selectmode="extended")
holder.pack(fill="both", expand=True)
for i in range(1, 9):
    tree.insert("", "end", iid=str(i), values=(i, f"EX-{i:03d}", f"考试{i}"))
root.update()


def row_y(iid):
    box = tree.bbox(iid, "id")
    return box[1] + box[3] // 2


def drag(from_iid, to_iid):
    y0 = row_y(from_iid)
    tree.event_generate("<Button-1>", x=40, y=y0)
    root.update()
    steps = 6
    y1 = row_y(to_iid)
    for s in range(1, steps + 1):
        yy = int(y0 + (y1 - y0) * s / steps)
        tree.event_generate("<B1-Motion>", x=40, y=yy)
        root.update()
    tree.event_generate("<ButtonRelease-1>", x=40, y=y1)
    root.update()


print("== 向下拖拽 2 → 5 应选中 2,3,4,5 ==")
tree.selection_set("2")
drag("2", "5")
sel = set(tree.selection())
check("选中 2-5", sel == {"2", "3", "4", "5"}, sorted(sel))

print("== 向上拖拽 6 → 3 应选中 3,4,5,6 ==")
drag("6", "3")
sel = set(tree.selection())
check("反向拖拽选中 3-6", sel == {"3", "4", "5", "6"}, sorted(sel))

print("== 拖拽后焦点落在最后一行 ==")
tree.focus("6")
drag("4", "6")
check("focus 在结束行", tree.focus() == "6", tree.focus())

root.destroy()
print("\n" + ("[OK] 拖拽多选通过" if not failures
              else f"[FAIL] {len(failures)} 条未过: {failures}"))
sys.exit(1 if failures else 0)

# -*- coding: utf-8 -*-
"""试卷评讲窗口：必须是独立可缩放窗口，带最大化和最小化按钮。"""
import os
import sys
import tkinter as tk

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, os.path.join(SRC_DIR, "ikeexam", "teacher"))

from ikeexam.shared import ui_theme  # noqa: E402
from ikeexam.teacher import review_charts  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(("  PASS " if ok else "  FAIL ") + name + (("  " + str(detail)) if detail else ""))
    if not ok:
        failures.append(name)


class StubApp:
    busy = True          # 让 _load 直接返回，不去连服务器
    ui_tokens = None


class StubApi:
    def review(self, eid):
        return {"ok": True}


class StubMain:
    def __init__(self, root):
        self.root = root
        self.app = StubApp()
        self.api = StubApi()


root = tk.Tk()
root.geometry("900x600")
ui_theme.apply_theme(root)
root.update()

main = StubMain(root)
win = review_charts.ReviewWindow(main, {"id": 1, "title": "评讲窗口测试"})
top = win.top
top.update()

check("窗口不是 transient（否则 Windows 上没有最大/最小化）",
      not top.wm_transient(), repr(top.wm_transient()))
check("窗口允许缩放（最大化和最小化按钮的前提）",
      bool(top.resizable()) and top.resizable() == (True, True), top.resizable())
check("窗口有标题栏标题", "试卷评讲" in top.title(), top.title())
try:
    top.state("zoomed")
    top.update()
    zoomed = top.state() == "zoomed"
    top.state("normal")
    top.update()
except tk.TclError as exc:
    zoomed = False
    print("       zoom 失败:", exc)
check("可以最大化", zoomed)
try:
    top.iconify()
    top.update()
    minimized = top.state() == "iconic"
    top.deiconify()
    top.update()
except tk.TclError as exc:
    minimized = False
    print("       iconify 失败:", exc)
check("可以最小化", minimized)

# 对照：transient 窗口在 Windows 上确实没有最大/最小化
probe = tk.Toplevel(root)
probe.transient(root)
probe.update()
check("对照：transient 窗口确实被标记为 transient", bool(probe.wm_transient()))
probe.destroy()

top.destroy()
root.destroy()
print("\n" + ("[OK] 评讲窗口装饰按钮通过" if not failures
              else f"[FAIL] {len(failures)} 条未过: {failures}"))
sys.exit(1 if failures else 0)

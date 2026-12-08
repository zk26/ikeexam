# -*- coding: utf-8 -*-
"""题库工具栏：两个输入框必须带说明标签（搜索 / 分类 / 难度），不再分不清。"""
import os
import sys
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace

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


class StubApi:
    def list_questions(self):
        return []

    def list_practice(self):
        return []


class StubApp:
    busy = True
    ui_tokens = None


class StubMain:
    def __init__(self, root):
        self.root = root
        self.app = StubApp()
        self.api = StubApi()
        self.notebook = ttk.Notebook(root)

    def refresh_all(self):
        pass


root = tk.Tk()
root.geometry("1300x600+0+0")
ui_theme.apply_theme(root)
root.update()
main = StubMain(root)

print("== 理论题库工具栏 ==")
qb = ta.QuestionBank(main)
qb.set_data({"questions": []})
root.update()
all_labels = []
def walk(w, out):
    for child in w.winfo_children():
        if isinstance(child, ttk.Label):
            out.append(child.cget("text"))
        walk(child, out)
walk(qb, all_labels)
check("有「搜索」标签", "搜索" in all_labels, all_labels)
check("有「分类」标签", "分类" in all_labels, all_labels)

print("== 实操题库工具栏 ==")
pb = ta.PracticeBank(main)
pb.set_data({"tasks": []})
root.update()
all_labels2 = []
walk(pb, all_labels2)
check("有「搜索」标签", "搜索" in all_labels2, all_labels2)
check("有「难度」标签", "难度" in all_labels2, all_labels2)

root.destroy()
print("\n" + ("[OK] 题库工具栏标签通过" if not failures
              else f"[FAIL] {len(failures)} 条未过: {failures}"))
sys.exit(1 if failures else 0)

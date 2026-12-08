# -*- coding: utf-8 -*-
"""老师端「考试详情（题目清单）」窗口：进行中/已结束也能只读看题。"""
import os
import sys
import tkinter as tk

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, os.path.join(SRC_DIR, "ikeexam", "teacher"))

from ikeexam.shared import ui_theme  # noqa: E402
from ikeexam.teacher import teacher_app  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(("  PASS " if ok else "  FAIL ") + name + (("  " + str(detail)) if detail else ""))
    if not ok:
        failures.append(name)


PAYLOAD = {
    "ok": True,
    "exam": {"id": 7, "title": "详情窗口测试", "status": "stopped"},
    "questions": [
        {"no": 1, "id": 11, "qtype": "single", "stem": "第一题题干",
         "options": ["甲", "乙"], "answer": "A", "score": 3.0},
        {"no": 2, "id": 12, "qtype": "judge", "stem": "第二题题干",
         "options": [], "answer": "对", "score": 2.0},
    ],
    "tasks": [{"no": 1, "id": 21, "name": "实操一", "etype": "word", "full": 5}],
    "theory_full": 5.0,
    "practice_full": 5,
}


class StubApi:
    def exam_detail(self, eid):
        return dict(PAYLOAD, exam=dict(PAYLOAD["exam"], id=eid))


class StubApp:
    busy = False
    ui_tokens = None

    def task(self, work, success, error=None, **kwargs):
        try:
            success(work())
        except Exception as exc:           # noqa: BLE001
            if error:
                error(exc)


class StubMain:
    def __init__(self, root):
        self.root = root
        self.app = StubApp()
        self.api = StubApi()


root = tk.Tk()
root.geometry("1000x700")
ui_theme.apply_theme(root)
root.update()

win = teacher_app.ExamDetailWindow(StubMain(root), {"id": 7, "title": "详情窗口测试",
                                                    "status": "stopped"})
win.top.update()

rows = win.tree.get_children()
check("题目和实操题都列出来", len(rows) == 3, len(rows))
check("第一行是理论题", win.tree.item(rows[0], "values")[2] == "第一题题干",
      win.tree.item(rows[0], "values"))
check("实操题标记为实操题", win.tree.item(rows[2], "values")[1] == "实操题",
      win.tree.item(rows[2], "values"))
check("摘要含状态和满分", "状态" in win.summary.cget("text")
      and "5.0" in win.summary.cget("text"), win.summary.cget("text"))

win.tree.selection_set(rows[0])
win._show_row()
detail = win.detail.get("1.0", "end")
check("选中后显示题干和选项", "第一题题干" in detail and "甲" in detail, detail[:80])
check("详情是只读的", str(win.detail.cget("state")) == "disabled")

win._close()
check("关闭后窗口销毁", not win.top.winfo_exists())
root.destroy()

print("\n" + ("[OK] 老师端考试详情窗口通过" if not failures
              else f"[FAIL] {len(failures)} 条未过: {failures}"))
sys.exit(1 if failures else 0)

# -*- coding: utf-8 -*-
"""心跳循环：等候室机器（未参加上一场）不算断线，不发红色横幅。"""
import os
import sys
import threading
import time

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, os.path.join(SRC_DIR, "ikeexam", "client"))

from ikeexam.client.exam_client import ExamClient  # noqa: E402

failures = []


def check(name, ok, detail=""):
    print(("  PASS " if ok else "  FAIL ") + name + (("  " + str(detail)) if detail else ""))
    if not ok:
        failures.append(name)


def make_client(poll_results, phase="ended"):
    """构造一个只够 heartbeat_loop 跑起来的最小 ExamClient。"""
    c = ExamClient.__new__(ExamClient)
    holder = {"results": list(poll_results), "calls": 0}

    class _Api:
        def poll(self, progress):
            holder["calls"] += 1
            idx = min(holder["calls"] - 1, len(holder["results"]) - 1)
            return holder["results"][idx]

    c.api = _Api()
    c.state = {"phase": phase, "exam": None, "tasks": [], "typing": None,
               "drawing": None, "theory_answered": 0, "theory_total": 0,
               "practice_submitted": False, "confirmed": False}
    c.conn = {"fails": 0, "online": True, "attempt": 0, "last_ok": 0.0,
              "retrying": False}
    c._stop = threading.Event()
    c.on_state = None
    c.on_status = None
    c.on_session_expired = None
    c.conn_events = []
    c.on_conn = lambda online, msg: c.conn_events.append((online, msg))
    c.progress_snapshot = lambda: {}
    c._handle_commands = lambda cmds: None
    c._refresh_identity = lambda: None
    c._bind_api = lambda: None
    c._sync_passwordless_state = lambda payload: None
    c._on_phase_change = lambda phase_: None
    c._holder = holder
    return c


print("== 未参加上一场：心跳保持在线，不发断线横幅 ==")
c = make_client([{"ok": False, "msg": "本机未参加本场考试"}])
t = threading.Thread(target=c.heartbeat_loop, args=(0.05,), daemon=True)
t.start()
time.sleep(0.6)
c._stop.set()
t.join(timeout=3)
check("心跳线程正常退出", not t.is_alive())
check("全程保持在线", c.conn["online"] is True, c.conn)
check("没有触发断线回调", c.conn_events == [], c.conn_events)
check("失败计数一直清零", c.conn["fails"] == 0, c.conn["fails"])

print("== 新服务端 not_participant 标记同样处理 ==")
c2 = make_client([{"ok": False, "not_participant": True, "msg": "本机未参加本场考试"}])
t2 = threading.Thread(target=c2.heartbeat_loop, args=(0.05,), daemon=True)
t2.start()
time.sleep(0.6)
c2._stop.set()
t2.join(timeout=3)
check("保持在线", c2.conn["online"] is True and c2.conn_events == [], c2.conn_events)

print("== 对照：真正的心跳失败仍按断线处理 ==")
c3 = make_client([{"ok": False, "msg": "名单里没有这位同学"}])
t3 = threading.Thread(target=c3.heartbeat_loop, args=(0.05,), daemon=True)
t3.start()
time.sleep(11)
c3._stop.set()
t3.join(timeout=5)
check("连续失败后标记离线", c3.conn["online"] is False, c3.conn)
check("断线回调带原因", any(not on and "名单里没有" in msg for on, msg in c3.conn_events),
      c3.conn_events)

print("\n" + ("[OK] 心跳等候室处理通过" if not failures
              else f"[FAIL] {len(failures)} 条未过: {failures}"))
sys.exit(1 if failures else 0)

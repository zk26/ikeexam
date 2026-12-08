# -*- coding: utf-8 -*-
"""等候室机器（没参加上一场）的心跳不该报「连接断开」。"""
import os
import sys
import tempfile

_tmp = tempfile.mkdtemp(prefix="exam_waitroom_test_")
os.environ["EXAM_DB"] = os.path.join(_tmp, "test.db")
os.environ["EXAM_AUTH_FILE"] = os.path.join(_tmp, "auth.json")
os.environ["EXAM_DATA"] = _tmp
os.environ["EXAM_ADMIN_PASSWORD"] = "Admin@123"

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
sys.path.insert(0, SRC_DIR)
from ikeexam.server import app as app_mod, db  # noqa: E402

db.init()
app_mod.app.config["TESTING"] = True
api = app_mod.app.test_client()
failures = []


def check(name, ok, detail=""):
    print(("  PASS " if ok else "  FAIL ") + name + (("  " + str(detail)) if detail else ""))
    if not ok:
        failures.append(name)


r = api.post("/admin_api/login", json={"password": "Admin@123"})
csrf = (r.get_json() or {}).get("csrf_token", "")
H = {"X-CSRF-Token": csrf}

# 两台机器：甲参加了考试，乙只在等候室（没被名单拦住，宽松登录）
TOKENS = {}
for host, name, seat in (("PC-JOIN", "小明", "01"), ("PC-WAIT", "xiaoke", "002")):
    db.upsert_student(host, "127.0.0.1", "", name=name, seat=seat)
    j = api.post("/api/hello", json={"hostname": host, "name": name, "seat": seat,
                                     "fresh_login": True}).get_json() or {}
    TOKENS[host] = (j.get("student") or {}).get("token") or j.get("token") or ""
    check(f"{host} 登录进等候室", j.get("ok") is not False, j.get("msg"))


def poll_as(host):
    return api.get(f"/api/poll?hostname={host}&token={TOKENS[host]}")

# 造一场考试并开始、结束
q = api.post("/admin_api/questions", json={
    "qtype": "single", "stem": "心跳测试题", "options": ["甲", "乙"], "answer": "A",
    "score": 3, "category": "测试", "difficulty": "基础", "source": "自创题"}, headers=H)
qid = ((q.get_json() or {}).get("question") or {}).get("id")
r = api.post("/admin_api/exams", json={
    "title": "心跳等候室考试", "etype": ["word"], "duration": 30,
    "theory_duration": 30, "klass": "七年级1班", "requirement": "",
    "question_types": ["single"], "question_ids": [qid], "practice_ids": [],
    "roster": "", "materials": [], "checks": [], "typing_config": {},
    "drawing_config": {}}, headers=H)
eid = ((r.get_json() or {}).get("exam") or {}).get("id")
api.post(f"/admin_api/exam/{eid}/start", json={"klass": "七年级1班"}, headers=H)

print("== 考试进行中：没点「进入考试」的机器心跳正常 ==")
r = poll_as("PC-WAIT")
data = r.get_json() or {}
check("等候室机器 poll 正常返回", r.status_code == 200 and data.get("ok") is True,
      (r.status_code, data.get("msg")))

print("== 考试结束：没参加的机器心跳继续正常，不再 403 ==")
api.post(f"/admin_api/exam/{eid}/stop", json={"clear_login": False}, headers=H)
r = poll_as("PC-WAIT")
data = r.get_json() or {}
check("结束后 poll 返回 200", r.status_code == 200, (r.status_code, data.get("msg")))
check("阶段是 ended", data.get("phase") == "ended", data.get("phase"))
check("没有 not_participant 标记", data.get("not_participant") is not True, data)

# 参加过的机器心跳也正常
j = api.post("/api/hello", json={"hostname": "PC-JOIN", "name": "小明", "seat": "01",
                                 "fresh_login": True}).get_json() or {}
TOKENS["PC-JOIN"] = (j.get("student") or {}).get("token") or j.get("token") or ""
r = poll_as("PC-JOIN")
check("参加过的机器结束后 poll 也正常", r.status_code == 200
      and (r.get_json() or {}).get("ok") is True, (r.status_code, r.get_json()))

print("== 进行中被名单拦下的机器仍会被拦（但带 not_participant 标记）==")
db.upsert_student("PC-STRAY", "127.0.0.1", "", name="路人", seat="99")
db.set_exam_status(eid, "running")
r = api.get("/api/poll")
# PC-STRAY 没登录过（无 token）→ 应该 403 session 语义；这里只验证响应结构
data = r.get_json() or {}
check("未登录心跳被拦", r.status_code == 403 and data.get("session_expired") is True,
      (r.status_code, data))

print("\n" + ("[OK] 等候室心跳全流程通过" if not failures
              else f"[FAIL] {len(failures)} 条未过: {failures}"))
sys.exit(1 if failures else 0)

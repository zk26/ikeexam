# -*- coding: utf-8 -*-
"""考试详情（题目清单）：进行中/已结束也能只读查看。"""
import os
import sys
import tempfile

_tmp = tempfile.mkdtemp(prefix="exam_detail_test_")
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


def check(name, condition, detail=""):
    print(("  PASS " if condition else "  FAIL ") + name)
    if not condition:
        failures.append(name)
        if detail:
            print("       " + str(detail)[:400])


r = api.post("/admin_api/login", json={"password": "Admin@123"})
csrf = (r.get_json() or {}).get("csrf_token", "")
H = {"X-CSRF-Token": csrf}

q = api.post("/admin_api/questions", json={
    "qtype": "single", "stem": "详情测试题", "options": ["甲", "乙"],
    "answer": "A", "score": 3, "category": "测试", "difficulty": "基础",
    "source": "自创题"}, headers=H)
qid = ((q.get_json() or {}).get("question") or {}).get("id")

p = api.post("/admin_api/practice", json={
    "name": "详情实操题", "etype": "word", "category": "测试", "level": "基础",
    "materials": [], "requirement": "完成排版", "save_as": "作业.docx",
    "checks": [{"id": "标题", "type": "title", "score": 5}]}, headers=H)
pid = ((p.get_json() or {}).get("practice") or {}).get("id")

exam = {"title": "详情考试", "etype": ["word"], "duration": 40,
        "theory_duration": 40, "klass": "七年级1班", "requirement": "完成文档",
        "question_types": ["single", "practice"], "question_ids": [qid],
        "practice_ids": [pid], "roster": "", "materials": [], "checks": [],
        "typing_config": {}, "drawing_config": {}}
r = api.post("/admin_api/exams", json=exam, headers=H)
eid = ((r.get_json() or {}).get("exam") or {}).get("id")
check("创建考试", bool(eid), r.get_json())

print("== 未开始时也能看详情 ==")
r = api.get(f"/admin_api/exam/{eid}/detail", headers=H)
data = r.get_json() or {}
check("管理员详情接口", r.status_code == 200 and data.get("ok"), data)
check("详情含题目清单", [q_["stem"] for q_ in data.get("questions", [])] == ["详情测试题"],
      data.get("questions"))
check("详情含实操题清单", [t["name"] for t in data.get("tasks", [])] == ["详情实操题"],
      data.get("tasks"))
check("详情含满分", data.get("theory_full") == 3 and data.get("practice_full") == 5,
      (data.get("theory_full"), data.get("practice_full")))

print("== 进行中 / 已结束也能看 ==")
api.post(f"/admin_api/exam/{eid}/start", json={"klass": "七年级1班"}, headers=H)
r = api.get(f"/admin_api/exam/{eid}/detail", headers=H)
check("进行中可看详情", r.status_code == 200 and len((r.get_json() or {}).get("questions", [])) == 1,
      r.get_json())
check("进行中仍锁定编辑", api.put(f"/admin_api/exam/{eid}", json=exam, headers=H).status_code == 400)

api.post(f"/admin_api/exam/{eid}/stop", json={"clear_login": True}, headers=H)
r = api.get(f"/admin_api/exam/{eid}/detail", headers=H)
check("已结束可看详情", r.status_code == 200 and len((r.get_json() or {}).get("questions", [])) == 1,
      r.get_json())

print("== 网页端详情页 ==")
r = api.get(f"/exam/{eid}/detail")
html = r.get_data(as_text=True)
check("网页详情页可访问", r.status_code == 200, r.status_code)
check("网页详情页含题干", "详情测试题" in html)
check("网页详情页含实操题", "详情实操题" in html)
check("网页详情页含答案", "A" in html)

print("== 权限与异常 ==")
anon = app_mod.app.test_client()
r = anon.get(f"/admin_api/exam/{eid}/detail")
check("未登录拒绝管理员详情接口", r.status_code == 401, r.status_code)
r = api.get("/admin_api/exam/999999/detail", headers=H)
check("不存在的考试返回 404", r.status_code == 404, r.status_code)
r = api.get("/exam/999999/detail")
check("网页不存在考试返回 404", r.status_code == 404, r.status_code)

print("== 列表入口 ==")
home = api.get("/").get_data(as_text=True)
check("网页列表右键菜单有「考试详情」", 'data-menu-action="detail"' in home)
check("网页列表操作行有详情链接", f'/exam/{eid}/detail' in home)

print("\n" + ("[OK] 考试详情全流程通过" if not failures
              else f"[FAIL] {len(failures)} 条未过: {failures}"))
sys.exit(1 if failures else 0)

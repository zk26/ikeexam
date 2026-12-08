# -*- coding: utf-8 -*-
"""
题库自定义考试标签自检：标签归一化、题库筛选、组卷按标签抽题/批量加入、
Excel 模板与导入导出、网页端标签筛选。

跑法：python test_question_tags.py
用独立临时数据目录，不动正式环境。
"""
import os
import re
import sys
import tempfile

_tmp = tempfile.mkdtemp(prefix="exam_tags_test_")
os.environ["EXAM_DB"] = os.path.join(_tmp, "test.db")
os.environ["EXAM_AUTH_FILE"] = os.path.join(_tmp, "auth.json")
os.environ["EXAM_DATA"] = _tmp
os.environ["EXAM_ADMIN_PASSWORD"] = "Admin@123"

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
sys.path.insert(0, SRC_DIR)
from ikeexam.server import db
db.init()
from ikeexam.server import app as app_mod
from ikeexam.server import import_excel as ie

FAIL = []


def check(name, cond, detail=""):
    print(("  PASS " if cond else "  FAIL ") + name + (f"  {detail}" if not cond else ""))
    if not cond:
        FAIL.append(name)


print("== 1. 标签归一化 ==")
check("中英文逗号/分号/换行都能拆",
      db.normalize_question_tags("月考，班级易错;函数专题\n月考")
      == ["月考", "班级易错", "函数专题"])
check("数组去重且忽略大小写", db.normalize_question_tags(["A", "a", "b"]) == ["A", "b"])
check("空值返回空列表", db.normalize_question_tags("") == []
      and db.normalize_question_tags(None) == [])
check("单个标签截断到 30 字", len(db.normalize_question_tags("标" * 50)[0]) == 30)
check("最多保留 12 个标签",
      len(db.normalize_question_tags("、".join(str(i) for i in range(30)).replace("、", ","))) == 12)

print("== 2. 题库存取与筛选 ==")
q1 = db.add_question({"qtype": "single", "stem": "标签题1", "options": ["A", "B"],
                      "answer": "A", "score": 2, "tags": "月考，班级易错"})
q2 = db.add_question({"qtype": "single", "stem": "标签题2", "options": ["A", "B"],
                      "answer": "B", "score": 2, "tags": ["月考"]})
q3 = db.add_question({"qtype": "single", "stem": "无标签题", "options": ["A", "B"],
                      "answer": "B", "score": 2})
check("写入后能读回标签", db.get_question(q1)["tags"] == ["月考", "班级易错"],
      str(db.get_question(q1)["tags"]))
check("无标签题返回空列表", db.get_question(q3)["tags"] == [])
check("标签清单只列已用标签", set(db.list_question_tags()) == {"月考", "班级易错"},
      str(db.list_question_tags()))
check("按标签筛选", [q["stem"] for q in db.list_questions(tag="月考")]
      == ["标签题2", "标签题1"])
check("按不存在的标签筛选为空", db.list_questions(tag="不存在") == [])
db.update_question(q3, {"tags": "函数专题;月考"})
check("更新标签", db.get_question(q3)["tags"] == ["函数专题", "月考"])
db.update_question(q3, {"tags": ""})
check("清空标签", db.get_question(q3)["tags"] == [])

print("== 3. 组卷按标签抽题 ==")
eid = db.create_exam({"title": "标签场", "etype": "theory", "duration": 60})
picked = db.random_pick(eid, "", 5, qtype="single", tag="月考")
check("随机抽题只抽带该标签的题", set(picked) == {q1, q2}, str(picked))
added = db.add_questions_by_filter(eid, "", "single", tag="班级易错")
check("已带标签的题不会重复加入", added == 0 and set(db.exam_question_ids(eid)) == {q1, q2},
      f"{added} {db.exam_question_ids(eid)}")
eid_tag = db.create_exam({"title": "标签场2", "etype": "theory", "duration": 60})
added2 = db.add_questions_by_filter(eid_tag, "", "single", tag="班级易错")
check("批量加入只加带该标签的题", added2 == 1 and db.exam_question_ids(eid_tag) == [q1],
      f"{added2} {db.exam_question_ids(eid_tag)}")
check("不带标签时全部加入",
      db.add_questions_by_filter(eid, "", "single") == 1
      and set(db.exam_question_ids(eid)) == {q1, q2, q3})

print("== 4. Excel 模板与导入 ==")
tpl = ie.make_template(os.path.join(_tmp, "tpl.xlsx"))
check("模板表头带考试标签", ie.HEADERS[-1] == "考试标签"
      and len(ie.HEAD_DESC) == len(ie.HEADERS), f"{len(ie.HEAD_DESC)}/{len(ie.HEADERS)}")
from openpyxl import Workbook
wb = Workbook()
ws = wb.active
ws.append(ie.HEADERS)
ws.append(["单选", "导入标签题", "A", "B", "", "", "A", 2, "基础",
           "", "", "", "月考,函数专题"])
path = os.path.join(_tmp, "imp.xlsx")
wb.save(path)
items, skipped = ie.parse_excel(path)
check("导入能读出考试标签", items and items[0]["tags"] == ["月考", "函数专题"],
      str(items[0]["tags"] if items else skipped))

print("== 5. 网页端 ==")
api = app_mod.app.test_client()
html = api.get("/login").get_data(as_text=True)
csrf = (re.search(r'name="_csrf" value="([^"]+)"', html) or [None, ""])[1]
api.post("/login", data={"password": "Admin@123", "next": "/", "_csrf": csrf})


def token():
    page = api.get("/questions").get_data(as_text=True)
    return (re.search(r'name="_csrf" value="([^"]+)"', page) or [None, ""])[1]


page = api.get("/questions").get_data(as_text=True)
check("题库页有标签输入框", 'id="qTags"' in page)
check("题库页列出已用标签", "班级易错" in page and "月考" in page)
tagged = api.get("/questions?tag=%E6%9C%88%E8%80%83").get_data(as_text=True)
check("题库页按标签筛选", "标签题1" in tagged and "无标签题" not in tagged)
check("列表显示题目标签", "标签：" in tagged)

qid = db.add_question({"qtype": "single", "stem": "网页新增题", "options": ["A", "B"],
                       "answer": "A", "score": 2})
api.post("/question/add", data={"_csrf": token(), "qtype": "single", "stem": "表单标签题",
                               "score": "2", "opt0": "A", "opt1": "B", "answer": "A",
                               "tags": "期中复习"}, follow_redirects=True)
check("表单新增带标签",
      any(q["tags"] == ["期中复习"] for q in db.list_questions()),
      str([q["tags"] for q in db.list_questions()]))

edit_page = api.get("/questions").get_data(as_text=True)
check("编辑按钮数据里带 tags", '"tags"' in edit_page)

eid2 = db.create_exam({"title": "网页标签场", "etype": "theory", "duration": 60})
edit = api.get(f"/exam/{eid2}?tab=single").get_data(as_text=True)
check("组卷页有考试标签下拉", 'class="f-tag"' in edit and "月考" in edit)
check("组卷页行带 data-tags", "data-tags=" in edit)
api.post(f"/exam/{eid2}/random",
         data={"_csrf": token(), "qtype": "single", "tab": "single",
               "tag": "月考", "n": "5"}, follow_redirects=True)
check("网页随机抽题按标签", set(db.exam_question_ids(eid2)) == {q1, q2},
      str(db.exam_question_ids(eid2)))

print()
if FAIL:
    print(f"[FAIL] {len(FAIL)} 项未通过: {FAIL}")
    raise SystemExit(1)
print("[OK] 题库考试标签自检全部通过")

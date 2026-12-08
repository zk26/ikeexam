# -*- coding: utf-8 -*-
"""审计遗留问题聚焦回归；直接运行本文件，不使用 unittest discover。"""
import json
import os
import sys
import tempfile
import threading
import time
from collections import OrderedDict
from types import SimpleNamespace
from unittest.mock import patch

_tmp = tempfile.mkdtemp(prefix="exam_audit_test_")
os.environ["EXAM_DB"] = os.path.join(_tmp, "test.db")
os.environ["EXAM_AUTH_FILE"] = os.path.join(_tmp, "auth.json")
os.environ["EXAM_DATA"] = _tmp
os.environ["EXAM_ADMIN_PASSWORD"] = "Admin@123"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from docx import Document
from docx.shared import Pt
from openpyxl import Workbook
from pptx import Presentation
from pptx.util import Inches

from ikeexam.graders.excel import ExcelGrader
from ikeexam.graders.ppt import PptGrader
from ikeexam.graders.word import WordGrader
from ikeexam.server import app as app_mod, auto_rule, beacon, db, import_excel, plagiarism

db.init()
FAIL = []


def check(name, cond, detail=""):
    if not cond:
        FAIL.append(name)
        print("FAIL", name, detail)


def new_exam(name, etype="word"):
    eid = db.create_exam({"title": name, "etype": etype, "duration": 30,
                          "theory_duration": 30})
    db.set_exam_status(eid, "running")
    return eid


def execute(sql, args=()):
    c = db.conn()
    try:
        result = c.execute(sql, args)
        c.commit()
        return result
    finally:
        c.close()


# 1. 自动规则去掉空白，word/ppt 定位必须采用同一规则。
check("auto_rule 关键词去空白", auto_rule.trim("甲 乙\n丙") == "甲乙丙")
word_path = os.path.join(_tmp, "space.docx")
doc = Document()
p = doc.add_paragraph("Hello World")
from docx.enum.text import WD_ALIGN_PARAGRAPH
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
doc.save(word_path)
g = WordGrader(word_path)
g.open()
check("word 空白归一化匹配", g.check_font(
    {"contains": "HelloWorld", "expect": {"bold": False}, "score": 2})[0] == 2)
generated_word = auto_rule.analyze_word(word_path, 2)
paragraph_rule = next(c for c in generated_word if c["type"] == "paragraph")
check("auto_rule 生成规则可由 word 评分器匹配", paragraph_rule["contains"] == "HelloWorld"
      and g.check_paragraph(paragraph_rule)[0] == 2)
ppt_path = os.path.join(_tmp, "space.pptx")
prs = Presentation()
slide = prs.slides.add_slide(prs.slide_layouts[5])
slide.shapes.title.text = "Hello World"
prs.save(ppt_path)
g = PptGrader(ppt_path)
g.open()
check("ppt 标题空白归一化匹配", g.check_title(
    {"index": 0, "text": "HelloWorld", "score": 2})[0] == 2)

# 2. 短答案按空位补齐，不能因为少传尾部分隔符整题零分。
check("填空题短答案补空", db.judge(
    {"qtype": "blank", "answer": "甲||乙", "score": 4}, "甲") == (0, 2.0))

# 3. 学生标识冲突时保留两台机器及各自数据。
eid = new_exam("migrate")
execute("INSERT INTO students(hostname,ip,mac,name,seat,last_seen) VALUES(?,?,?,?,?,?)",
        ("OLD", "10.0.0.1", "AA", "旧", "1", db.now()))
execute("INSERT INTO students(hostname,ip,mac,name,seat,last_seen) VALUES(?,?,?,?,?,?)",
        ("NEW", "10.0.0.2", "BB", "新", "2", db.now()))
db._migrate_student_id("NEW", "AA", "10.0.0.1")
check("迁移冲突不覆盖新标识", db.get_student("OLD")["mac"] == "AA"
      and db.get_student("NEW")["mac"] == "BB")
execute("DELETE FROM students")
execute("INSERT INTO students(hostname,ip,mac,name,seat,last_seen) VALUES(?,?,?,?,?,?)",
        ("OLD", "10.0.0.1", "AA", "旧", "1", db.now()))
db._migrate_student_id("NEW", "AA", "10.0.0.1")
check("无冲突迁移仍生效", db.get_student("OLD") is None
      and db.get_student("NEW")["mac"] == "AA")

# 4. Excel 类型别名、五选项和只读流式解析。
xlsx_path = os.path.join(_tmp, "import.xlsx")
wb = Workbook()
ws = wb.active
ws.append(["题型", "题目", "选项A", "选项B", "选项C", "选项D", "选项E",
           "答案", "分值", "标签", "语言", "代码", "运行输入"])
ws.append(["单选", "第五题", "一", "二", "三", "四", "五", "E", 3, "标签"])
ws.append(["code", "程序", "", "", "", "", "", "1||2", 4, "代码", "py",
           "a=____; b=____", "1\n2"])
ws.append(["drag", "拖拽", "", "", "", "", "", "1:A|2:B", 2, "拖拽"])
wb.save(xlsx_path)
items, skipped = import_excel.parse_excel(xlsx_path)
check("导入支持 code 并跳过 drag", {q["qtype"] for q in items} == {"single", "code"}
      and skipped == [(4, "拖拽题请使用题目编辑器新增")], (items, skipped))
check("导入保留第五选项", items[0]["options"][-1] == "E. 五" and items[0]["answer"] == "E")
check("导入按表头读取代码字段", items[1]["code"] == "a=____; b=____"
      and items[1]["stdin_data"] == "1\n2")


class StreamWorksheet:
    def __init__(self):
        self.rows = iter([("题型", "题目", "选项A", "选项B", "选项C", "选项D", "答案"),
                          ("judge", "流式题", "", "", "", "", "正确")])

    def iter_rows(self, values_only=False):
        assert values_only
        return self.rows

    def cell(self, *args, **kwargs):
        raise AssertionError("只读解析不应逐个调用 cell")


class StreamWorkbook:
    active = StreamWorksheet()

    def close(self):
        pass


with patch.object(import_excel, "load_workbook", return_value=StreamWorkbook()):
    streamed, stream_skipped = import_excel.parse_excel(xlsx_path)
check("只读解析使用 iter_rows", len(streamed) == 1 and not stream_skipped)

# 5. 查重必须比较选项。
base = {"stem": "同题干", "qtype": "single", "answer": "A", "score": 2}
check("不同选项不是重复题", db.import_questions([
    dict(base, options=["A.一", "B.二"]), dict(base, options=["A.三", "B.四"])]) == (2, 0))
check("相同选项才跳过", db.import_questions([
    dict(base, options=["A.一", "B.二"])]) == (0, 1))

# 6. 缺期望颜色必须判零并提示配置错误。
color_doc = os.path.join(_tmp, "color.docx")
Document().save(color_doc)
g = WordGrader(color_doc)
g.open()
got, msg = g.check_font({"contains": "x", "expect": {"color": None}, "score": 2})
# 没有 run 时也应优先报告配置错误。
check("word 缺颜色配置判零", got == 0 and "配置错误" in msg, (got, msg))
color_xlsx = os.path.join(_tmp, "color.xlsx")
wb = Workbook()
wb.active["A1"] = "x"
wb.save(color_xlsx)
g = ExcelGrader(color_xlsx)
g.open()
check("excel 填充缺颜色配置判零", g.check_fill(
    {"cell": "A1", "expect": {}, "score": 2})[0] == 0)
check("excel 字体缺颜色配置判零", g.check_font(
    {"cell": "A1", "expect": {"color": ""}, "score": 2})[0] == 0)
g = PptGrader(ppt_path)
g.open()
check("ppt 字体缺颜色配置判零", g.check_font(
    {"index": 0, "expect": {"color": None}, "score": 2})[0] == 0)
check("ppt 背景缺颜色配置判零", g.check_background(
    {"index": 0, "expect": {}, "score": 2})[0] == 0)

# 7. 纸张缺失只判零，不抛 round(None)；行距区分倍数和固定值。
g = WordGrader(word_path)
g.doc = SimpleNamespace(sections=[SimpleNamespace(
    page_width=None, page_height=None, orientation=None,
    top_margin=None, bottom_margin=None, left_margin=None, right_margin=None)])
check("纸张缺失防御", g.check_page_setup(
    {"expect": {"width": 21, "height": 29.7}, "score": 2})[0] == 0)
line_doc = Document()
p = line_doc.add_paragraph("行距")
p.paragraph_format.line_spacing = 1.5
line_path = os.path.join(_tmp, "line.docx")
line_doc.save(line_path)
g = WordGrader(line_path)
g.open()
rule = {"contains": "行距", "expect": {"line_spacing": 1.5}, "score": 2}
check("倍数行距兼容", g.check_paragraph(rule)[0] == 2)
check("固定行距不误判为倍数", g.check_paragraph(
    dict(rule, expect={"line_spacing": "20pt"}))[0] == 0)
p.paragraph_format.line_spacing = Pt(20)
line_doc.save(line_path)
g = WordGrader(line_path)
g.open()
check("固定行距按磅值匹配", g.check_paragraph(
    dict(rule, expect={"line_spacing": "20pt"}))[0] == 2)

# 8. 重判使用版本快照，旧结果不能覆盖保存中的新答案。
eid = new_exam("rejudge")
db.import_questions([{"qtype": "code", "stem": "重判", "answer": "1", "score": 2,
                      "code": "print(____)"}])
qid = execute("SELECT id FROM questions WHERE stem='重判'").fetchone()[0]
db.set_exam_questions(eid, [qid])
execute("""INSERT INTO theory_answers(exam_id,hostname,question_id,answer,correct,got,participant_id,version)
            VALUES(?,?,?,?,?,?,?,?)""", (eid, "PC", qid, "old", 0, 0, 0, 1))

def concurrent_judge(question, answer, cancel_event=None):
    execute("UPDATE theory_answers SET answer='new',correct=1,got=2,version=2 WHERE exam_id=?",
            (eid,))
    return 1, 2


fake_coderun = SimpleNamespace(clear_cache=lambda: None)
with patch.dict(sys.modules, {"coderun": fake_coderun}), patch.object(db, "judge", concurrent_judge):
    check("旧重判结果被版本拦住", db.rejudge_code_answers(eid) == (0, 0))
row = execute("SELECT answer,correct,got,version FROM theory_answers WHERE exam_id=?", (eid,)).fetchone()
check("新答案及分数未被覆盖", tuple(row) == ("new", 1, 2.0, 2))

# 9. 追加实操题使用 MAX(qorder)+1；历史满分取最大值。
eid = new_exam("tasks")
for pid in (1, 2):
    execute("""INSERT INTO practice_questions(id,name,etype,checks) VALUES(?,?,?,?)""",
            (pid, f"p{pid}", "word", "[]"))
db.add_task_to_exam(eid, 1)
execute("UPDATE exam_practice SET qorder=5 WHERE exam_id=? AND practice_id=1", (eid,))
db.add_task_to_exam(eid, 2)
orders = [r["qorder"] for r in execute(
    "SELECT qorder FROM exam_practice WHERE exam_id=? ORDER BY qorder", (eid,))]
check("追加题号使用 MAX+1", orders == [5, 6], orders)
legacy = new_exam("legacy-full")
for full in (10, 20, 20):
    execute("INSERT INTO submissions(exam_id,hostname,full) VALUES(?,?,?)",
            (legacy, f"PC{full}", full))
check("历史满分稳定取最大值", db.practice_full_of(legacy) == 20)

# 10. 打字正确字符数、正确率和速度提升可写回；身份/答案计数倒退仍拒绝。
eid = new_exam("typing")
report = {"task": "typing_zh", "attempt": 1, "typed": 10, "correct_chars": 5,
          "elapsed_ms": 1000, "wpm": 20, "accuracy": 50}
db.save_typing_report(eid, "PC", [report])
db.save_typing_report(eid, "PC", [dict(report, correct_chars=8, wpm=30, accuracy=80)])
row = execute("SELECT correct_chars,wpm,accuracy FROM typing_results WHERE exam_id=?", (eid,)).fetchone()
check("打字提升指标不被拒绝", tuple(row) == (8, 30.0, 80.0), tuple(row))
db.save_typing_report(eid, "PC", [dict(report, attempt=0, typed=99)])
row = execute("SELECT attempt,typed FROM typing_results WHERE exam_id=?", (eid,)).fetchone()
check("旧 attempt 仍被拒绝", tuple(row) == (1, 10), tuple(row))

# 11. Beacon 按最近活跃时间淘汰，并续期被限流源。
buckets = OrderedDict()
beacon._rate_allowed("a", 0, 1, 2, buckets, 2)
beacon._rate_allowed("b", 1, 1, 2, buckets, 2)
beacon._rate_allowed("a", 2, 1, 2, buckets, 2)
beacon._rate_allowed("c", 3, 1, 2, buckets, 2)
check("Beacon 淘汰最久未活跃源", "b" not in buckets and "a" in buckets, list(buckets))
buckets = OrderedDict()
beacon._rate_allowed("a", 0, 0.001, 1, buckets, 2)
beacon._rate_allowed("b", 0, 0.001, 1, buckets, 2)
check("Beacon 限流请求可复现", not beacon._rate_allowed("a", 0.1, 0.001, 1, buckets, 2))
beacon._rate_allowed("c", 0.2, 0.001, 1, buckets, 2)
check("Beacon 限流源活跃时间续期", "b" not in buckets and "a" in buckets, list(buckets))

# 12. 查重只读工作簿始终关闭。
closed = []
real_load = __import__("openpyxl").load_workbook


def tracking_load(*args, **kwargs):
    book = real_load(*args, **kwargs)
    original_close = book.close

    def close():
        closed.append(True)
        return original_close()

    book.close = close
    return book


with patch("openpyxl.load_workbook", side_effect=tracking_load):
    plagiarism.fp_excel(color_xlsx)
check("查重工作簿 finally 关闭", closed == [True])

# 13. full_report 批量读取理论成绩，不再逐人查询。
eid = new_exam("report")
db.import_questions([
    {"qtype": "single", "stem": "报告一", "answer": "A", "score": 2},
    {"qtype": "single", "stem": "报告二", "answer": "B", "score": 3},
])
qids = [r["id"] for r in execute("SELECT id FROM questions WHERE stem LIKE '报告%' ORDER BY id")]
db.set_exam_questions(eid, qids)
p1 = db.add_participant(eid, "PC1", "甲", "1", "10.0.0.1")
p2 = db.add_participant(eid, "PC2", "乙", "2", "10.0.0.2")
execute("INSERT INTO theory_answers(exam_id,hostname,question_id,got,participant_id) VALUES(?,?,?,?,?)",
        (eid, "PC1", qids[0], 2, p1))
execute("INSERT INTO theory_answers(exam_id,hostname,question_id,got,participant_id) VALUES(?,?,?,?,?)",
        (eid, "PC2", qids[1], 3, p2))
with patch.object(db, "theory_score", side_effect=AssertionError("不应逐人查询")):
    rows = db.full_report(eid)
scores = {r["name"]: r["theory"] for r in rows}
check("报告理论成绩批量聚合", scores == {"甲": 2.0, "乙": 3.0}, scores)

# 14. heartbeat 的 execute/commit 处于同一把锁内。
class BlockingConn:
    def __init__(self):
        self.started = threading.Event()
        self.release = threading.Event()

    def execute(self, sql, *args):
        if sql == "BEGIN IMMEDIATE":
            return None
        self.started.set()
        if not self.release.wait(2):
            raise AssertionError("heartbeat 测试超时")
        return None

    def commit(self):
        return None

    def rollback(self):
        return None


blocking = BlockingConn()
errors = []


def run_heartbeat():
    try:
        db.heartbeat("PC", "online")
    except Exception as exc:
        errors.append(exc)


with patch.object(db, "conn", return_value=blocking):
    thread = threading.Thread(target=run_heartbeat)
    thread.start()
    assert blocking.started.wait(1)
    acquired = db._global_lock.acquire(timeout=0.05)
    if acquired:
        db._global_lock.release()
    check("heartbeat 执行与提交同锁", not acquired)
    blocking.release.set()
    thread.join(2)
check("heartbeat 锁测试无异常", not errors, errors)

# 15. runtime 缺失时安全删除函数不抛 ImportError。
with patch.dict(sys.modules, {"runtime": None}):
    db._remove_managed_file(os.path.join(_tmp, "missing.docx"))

# 15. 历史理论与多位参与者成绩分开累计。
eid = new_exam("report-legacy")
db.import_questions([{"qtype": "single", "stem": "历史报告题", "answer": "A", "score": 5}])
qid = execute("SELECT id FROM questions WHERE stem='历史报告题'").fetchone()[0]
db.set_exam_questions(eid, [qid])
p1 = db.add_participant(eid, "SAME-PC", "甲", "1", "10.0.0.1")
p2 = db.add_participant(eid, "SAME-PC", "乙", "2", "10.0.0.1")
for pid, got in ((0, 2), (p1, 3), (p2, 4)):
    execute("INSERT INTO theory_answers(exam_id,hostname,question_id,got,participant_id) VALUES(?,?,?,?,?)",
            (eid, "SAME-PC", qid, got, pid))
rows = {r["participant_id"]: r["theory"] for r in db.full_report(eid)}
check("历史理论分不重复汇总", rows.get(0) == 2 and rows.get(p1) == 3 and rows.get(p2) == 4, rows)

# 16. 暂停时数据库层也拒绝答案写入。
eid = new_exam("paused-write")
db.import_questions([{"qtype": "single", "stem": "暂停题", "answer": "A", "score": 2}])
qid = execute("SELECT id FROM questions WHERE stem='暂停题'").fetchone()[0]
db.set_exam_questions(eid, [qid])
pid = db.add_participant(eid, "PAUSE-PC", "暂停考生", "1", "10.0.0.1")
db.set_exam_status(eid, "paused")
try:
    db.save_theory_answer(eid, "PAUSE-PC", qid, "A", pid)
    paused_write = False
except PermissionError:
    paused_write = True
check("暂停期间拒绝写答案", paused_write)

# 17. 待确认资料命令不阻塞重新登录：换人或换机器可以直接登录，原资料保留到客户端确认。
app_mod.app.config["TESTING"] = True
api = app_mod.app.test_client()
login = api.post("/api/hello", json={"hostname": "PROFILE-PC", "name": "原考生", "seat": "99"})
assert login.status_code == 200, login.get_json()
db.push_command("PROFILE-PC", "update_profile", {"name": "新考生", "seat": "99"})
takeover = api.post("/api/hello", json={"hostname": "PROFILE-PC", "name": "新考生",
                                       "seat": "99", "fresh_login": True})
check("待确认资料命令不阻塞重新登录", takeover.status_code == 200
      and db.get_student("PROFILE-PC")["name"] == "原考生", takeover.get_json())

# 18. 相同非空座位不能被另一台机器占用。
eid = new_exam("seat-conflict")
first = api.post("/api/hello", json={"hostname": "SEAT-PC-1", "name": "张三", "seat": "01"})
second = api.post("/api/hello", json={"hostname": "SEAT-PC-2", "name": "李四", "seat": "01"})
check("同座位不同姓名冲突", first.status_code == 200 and second.status_code == 409,
      (first.status_code, first.get_json(), second.status_code, second.get_json()))

if FAIL:
    print("[FAIL]", len(FAIL), FAIL)
    sys.exit(1)
print("[OK] 审计遗留问题聚焦回归全部通过")

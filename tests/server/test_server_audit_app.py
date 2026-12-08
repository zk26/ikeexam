# -*- coding: utf-8 -*-
"""服务端审计修复的聚焦回归；仅使用临时数据库和合成文件。"""
import io
import json
import os
import sys
import tempfile
import zipfile
from unittest.mock import patch

_tmp = tempfile.TemporaryDirectory(prefix="exam_server_audit_", ignore_cleanup_errors=True)
os.environ["EXAM_DB"] = os.path.join(_tmp.name, "test.db")
os.environ["EXAM_AUTH_FILE"] = os.path.join(_tmp.name, "auth.json")
os.environ["EXAM_DATA"] = _tmp.name
os.environ["EXAM_ADMIN_PASSWORD"] = "Admin@123"

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from ikeexam.server import app as app_mod, db, exam as exm, plagiarism

db.init()
app_mod.app.config["TESTING"] = True
admin = app_mod.app.test_client()
login = admin.post("/admin_api/login", json={"password": "Admin@123"})
csrf = (login.get_json() or {}).get("csrf_token", "")
H = {"X-CSRF-Token": csrf}
FAIL = []


def check(name, condition, detail=""):
    if not condition:
        FAIL.append(name)
        print("FAIL", name, detail)


def sql(statement, args=()):
    c = db.conn()
    try:
        cur = c.execute(statement, args)
        c.commit()
        return cur
    finally:
        c.close()


def make_exam(title, types, running=True, duration=30, roster=None):
    eid = db.create_exam({"title": title, "etype": "", "duration": duration,
                          "theory_duration": duration})
    db.set_question_types(eid, types)
    if roster:
        db.set_roster(eid, roster)
    if running:
        db.set_exam_status(eid, "running")
        db.set_phase(eid, "theory")
    return eid


def hello(host, name, seat, token=None, fresh=False, status=None):
    payload = {"hostname": host, "client_id": host, "mac": "",
               "name": name, "seat": seat, "fresh_login": fresh}
    if token:
        payload["token"] = token
    if status:
        payload["status"] = status
    response = app_mod.app.test_client().post("/api/hello", json=payload)
    return response, response.get_json() or {}


def valid_docx(marker):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", f"<document>{marker}</document>")
    return buf.getvalue()


def add_theory(eid, stem="审计题"):
    qid = db.add_question({"qtype": "single", "stem": stem,
                           "options": ["甲", "乙"], "answer": "A", "score": 2})
    db.set_exam_questions(eid, [qid])
    return qid


def main():
    check("管理员登录", login.status_code == 200 and bool(csrf), login.get_json())

    # 评讲不存在考试时两个入口都应是明确 404。
    check("网页评讲不存在返回 404", admin.get("/exam/999999/review").status_code == 404)
    check("API 评讲不存在返回 404",
          admin.get("/admin_api/exam/999999/review").status_code == 404)

    # 创建考试数据库失败时返回明确 500。
    with patch.object(db, "create_exam", return_value=None):
        response = admin.post("/admin_api/exams", headers=H,
                              json={"title": "创建失败", "duration": 30})
    check("创建考试 None 转 500", response.status_code == 500, response.get_json())

    # 选择题选项上限。
    response = admin.post("/admin_api/questions", headers=H, json={
        "qtype": "single", "stem": "九选项", "options": list("ABCDEFGHI"),
        "answer": "A", "score": 2})
    check("九选项明确拒绝", response.status_code == 400
          and "8" in (response.get_json() or {}).get("msg", ""), response.get_json())

    # 追加名单只解析一次。
    roster_eid = make_exam("名单解析", ["single"], running=False)
    with patch.object(app_mod, "_roster_rows", wraps=app_mod._roster_rows) as parser:
        response = admin.put(f"/admin_api/exam/{roster_eid}/roster", headers=H,
                             json={"text": "甲,01\n乙,02", "mode": "append"})
    check("追加名单只解析一次", response.status_code == 200 and parser.call_count == 1,
          (response.status_code, parser.call_count, response.get_json()))

    # 同名素材使用唯一存储名，不覆盖旧文件。
    material_eid = make_exam("素材唯一名", ["single"], running=False)
    first = admin.post(f"/admin_api/exam/{material_eid}/materials", headers=H,
                       data={"file": (io.BytesIO(valid_docx("first")), "同名.docx")},
                       content_type="multipart/form-data")
    second = admin.post(f"/admin_api/exam/{material_eid}/materials", headers=H,
                        data={"file": (io.BytesIO(valid_docx("second")), "同名.docx")},
                        content_type="multipart/form-data")
    materials = (second.get_json() or {}).get("materials") or []
    check("同名素材生成两个引用", first.status_code == second.status_code == 200
          and len(materials) == 2 and materials[0] != materials[1], materials)
    if len(materials) == 2:
        with open(os.path.join(app_mod.MATERIAL_DIR, materials[0]), "rb") as f:
            check("同名素材不覆盖旧内容", b"first" in f.read())

    # 开考警告通过管理员 API 返回。
    warning_eid = make_exam("开考警告", ["single"], running=False, duration=0)
    add_theory(warning_eid, "警告题")
    response = admin.post(f"/admin_api/exam/{warning_eid}/start", headers=H,
                          json={"klass": "审计班"})
    warning = (response.get_json() or {}).get("warning") or []
    check("开考 API 返回 warning", response.status_code == 200
          and any("时长" in item for item in warning), response.get_json())
    db.set_exam_status(warning_eid, "stopped")

    # 写入状态、客户端状态白名单、答案版本和宽限期状态不降级。
    life_eid = make_exam("写入与状态", ["single"], roster=[("01", "考生甲")])
    life_qid = add_theory(life_eid, "状态题")
    _, student = hello("AUDIT-LIFE", "考生甲", "01", status="working")
    token = student.get("token", "")
    check("考生登录", bool(student.get("ok")) and bool(token), student)

    _, ignored = hello("AUDIT-LIFE", "考生甲", "01", token=token, status="hacked")
    check("hello 拒绝任意状态字符串", ignored.get("ok")
          and db.get_student("AUDIT-LIFE")["status"] != "hacked", ignored)
    poll = app_mod.app.test_client().get(
        "/api/poll?host=AUDIT-LIFE&status=submitted", headers={"X-Exam-Token": token})
    check("poll 不能自报 submitted", poll.status_code == 200
          and db.get_student("AUDIT-LIFE")["status"] != "submitted", poll.get_json())

    submitted = app_mod.app.test_client().post(
        "/api/theory/submit", headers={"X-Exam-Token": token},
        json={"host": "AUDIT-LIFE", "exam_id": life_eid,
              "answers": {str(life_qid): "A"}, "versions": {str(life_qid): 999999999}})
    check("理论提交成功", submitted.status_code == 200, submitted.get_json())
    version1 = sql("SELECT version FROM theory_answers WHERE exam_id=? AND hostname=?",
                   (life_eid, "AUDIT-LIFE")).fetchone()[0]
    check("答案版本不由客户端决定", version1 != 999999999, version1)

    db.pause_exam(life_eid)
    paused = app_mod.app.test_client().post(
        "/api/theory/submit", headers={"X-Exam-Token": token},
        json={"host": "AUDIT-LIFE", "exam_id": life_eid,
              "answers": {str(life_qid): "B"}, "versions": {str(life_qid): 1}})
    check("暂停时拒绝答题写入", paused.status_code == 403, paused.get_json())
    db.resume_exam(life_eid)
    app_mod.app.test_client().post(
        "/api/theory/submit", headers={"X-Exam-Token": token},
        json={"host": "AUDIT-LIFE", "exam_id": life_eid,
              "answers": {str(life_qid): "A"}, "versions": {str(life_qid): 1}})
    version2 = sql("SELECT version FROM theory_answers WHERE exam_id=? AND hostname=?",
                   (life_eid, "AUDIT-LIFE")).fetchone()[0]
    check("服务端答案版本单调递增", version2 > version1, (version1, version2))

    pid = db.current_participant("AUDIT-LIFE", life_eid)
    check("完成后推导 submitted", app_mod._refresh_submission_status(life_eid, "AUDIT-LIFE", pid))
    sql("UPDATE students SET last_seen=0 WHERE hostname=?", ("AUDIT-LIFE",))
    check("运行中禁止清空学生", admin.post("/students/clear", data={"_csrf": csrf}).status_code == 302
          and bool(db.get_student("AUDIT-LIFE")))
    check("运行中禁止清离线学生", admin.post("/students/clear_offline", data={"_csrf": csrf}).status_code == 302
          and bool(db.get_student("AUDIT-LIFE")))

    db.stop_exam(life_eid)
    finish = app_mod.app.test_client().post(
        "/api/theory/finish", headers={"X-Exam-Token": token},
        json={"host": "AUDIT-LIFE", "exam_id": life_eid})
    check("宽限期允许最终提交", finish.status_code == 200, finish.get_json())
    check("宽限期重复交卷不降状态",
          db.participant_snapshot(life_eid, pid)["status"] == "submitted"
          and db.get_student("AUDIT-LIFE")["status"] == "submitted",
          (db.participant_snapshot(life_eid, pid), db.get_student("AUDIT-LIFE")))
    app_mod.app.test_client().get("/api/poll?host=AUDIT-LIFE&status=working",
                                  headers={"X-Exam-Token": token})
    check("心跳不能降级已交卷状态", db.get_student("AUDIT-LIFE")["status"] == "submitted")

    # 换机器续考：同姓名+座位在另一台机器登录会复用 participant_id、迁移作答并作废旧机器凭证。
    identity_eid = make_exam("身份占用", ["single"],
                             roster=[("01", "同一考生"), ("01", "另一考生")])
    identity_qid = add_theory(identity_eid, "身份题")
    _, first = hello("AUDIT-ID-A", "同一考生", "01")
    app_mod.app.test_client().post(
        "/api/theory/submit", headers={"X-Exam-Token": first["token"]},
        json={"host": "AUDIT-ID-A", "exam_id": identity_eid,
              "answers": {str(identity_qid): "A"}})
    resumed, resumed_data = hello("AUDIT-ID-B", "同一考生", "01", fresh=True)
    check("换机器同身份续考放行", resumed.status_code == 200
          and resumed_data.get("participant_id") == first.get("participant_id"),
          resumed_data)
    check("续考迁移已答题目",
          resumed_data.get("exam", {}).get("theory_answered") == 1, resumed_data)
    check("旧机器凭证作废", not db.verify_student("AUDIT-ID-A", first["token"]))
    old_write = app_mod.app.test_client().post(
        "/api/theory/submit", headers={"X-Exam-Token": first["token"]},
        json={"host": "AUDIT-ID-A", "exam_id": identity_eid,
              "answers": {str(identity_qid): "B"}})
    check("旧机器凭证不能再写入", old_write.status_code == 403, old_write.get_json())
    resumed_write = app_mod.app.test_client().post(
        "/api/theory/submit", headers={"X-Exam-Token": resumed_data.get("token", "")},
        json={"host": "AUDIT-ID-B", "exam_id": identity_eid,
              "answers": {str(identity_qid): "A"}})
    check("续考机器可继续作答", resumed_write.status_code == 200,
          resumed_write.get_json())
    reconnect, reconnect_data = hello("AUDIT-ID-A", "同一考生", "01", fresh=True)
    check("换回原机器仍保留参与者", reconnect.status_code == 200
          and reconnect_data.get("participant_id") == first.get("participant_id"),
          reconnect_data)
    squat, squat_data = hello("AUDIT-ID-C", "另一考生", "01", fresh=True)
    check("同座位不同姓名仍拒绝", squat.status_code == 409, squat_data)
    db.set_exam_status(identity_eid, "stopped")
    next_eid = make_exam("下一场同身份", ["single"], roster=[("01", "同一考生")])
    add_theory(next_eid, "下一场题")
    next_login, next_data = hello("AUDIT-ID-B", "同一考生", "01", fresh=True)
    check("同一身份可参加下一场", next_login.status_code == 200
          and next_data.get("exam", {}).get("id") == next_eid, next_data)
    db.set_exam_status(next_eid, "stopped")

    # 多题缺 task_id 明确 400；快照损坏返回 409。
    task_eid = make_exam("多题与快照", ["practice"], roster=[("01", "实操考生")])
    task_ids = []
    for index in range(2):
        task_id, _is_new = db.add_practice({
            "name": f"实操{index}", "etype": "word", "category": "审计",
            "level": "基础", "materials": [], "requirement": "完成",
            "save_as": "答卷.docx", "checks": [{"id": "1", "type": "title", "score": 5}]})
        task_ids.append(task_id)
        db.add_task_to_exam(task_eid, task_id)
    _, task_student = hello("AUDIT-TASK", "实操考生", "01")
    task_token = task_student.get("token", "")
    missing = app_mod.app.test_client().post(
        "/api/upload_empty", headers={"X-Exam-Token": task_token},
        json={"host": "AUDIT-TASK", "exam_id": task_eid})
    check("多题缺卷缺 task_id 返回 400", missing.status_code == 400, missing.get_json())
    upload = app_mod.app.test_client().post(
        "/api/upload", headers={"X-Exam-Token": task_token},
        data={"host": "AUDIT-TASK", "exam_id": task_eid,
              "file": (io.BytesIO(valid_docx("x")), "答卷.docx")},
        content_type="multipart/form-data")
    check("多题上传缺 task_id 返回 400", upload.status_code == 400, upload.get_json())
    sql("UPDATE exam_practice SET snapshot_json='broken' WHERE exam_id=? AND practice_id=?",
        (task_eid, task_ids[0]))
    broken = app_mod.app.test_client().post(
        "/api/upload_empty", headers={"X-Exam-Token": task_token},
        json={"host": "AUDIT-TASK", "exam_id": task_eid, "task_id": task_ids[0]})
    check("损坏快照返回 409", broken.status_code == 409, broken.get_json())
    db.set_exam_status(task_eid, "stopped")

    # CSV 使用唯一临时路径，ZIP/规则/查重 CSV 使用内存流。
    csv_paths = []
    real_csv = db.export_full_csv

    def recording_csv(exam_id, path):
        csv_paths.append(path)
        return real_csv(exam_id, path)

    with patch.object(db, "export_full_csv", side_effect=recording_csv):
        csv1 = admin.get(f"/admin_api/exam/{task_eid}/export?fmt=csv", buffered=False)
        csv2 = admin.get(f"/admin_api/exam/{task_eid}/export?fmt=csv", buffered=False)
    check("并发 CSV 使用唯一临时路径", len(csv_paths) == 2
          and csv_paths[0] != csv_paths[1], csv_paths)
    csv1.close()
    csv2.close()
    for path in csv_paths:
        if os.path.exists(path):
            os.remove(path)
    with app_mod.app.test_request_context():
        cleanup_response = app_mod.scores_csv(task_eid)
    cleanup_response.close()
    check("CSV 临时文件响应后清理",
          not [name for name in os.listdir(app_mod.EXAM_DIR) if name.startswith(".export-")],
          [name for name in os.listdir(app_mod.EXAM_DIR) if name.startswith(".export-")])

    zip_outputs = []
    real_zip = exm.collect_zip

    def recording_zip(exam_id, output, *args, **kwargs):
        zip_outputs.append(output)
        return real_zip(exam_id, output, *args, **kwargs)

    with patch.object(exm, "collect_zip", side_effect=recording_zip):
        zip1 = admin.get(f"/admin_api/exam/{task_eid}/export?fmt=zip")
        zip2 = admin.get(f"/admin_api/exam/{task_eid}/export?fmt=zip")
    check("ZIP 使用独立内存流", len(zip_outputs) == 2
          and all(hasattr(output, "getvalue") for output in zip_outputs)
          and zip_outputs[0] is not zip_outputs[1], zip_outputs)
    zip1.close()
    zip2.close()
    rule1 = admin.get(f"/exam/{task_eid}/rule")
    rule2 = admin.get(f"/exam/{task_eid}/rule")
    check("规则 JSON 可重复导出", rule1.status_code == rule2.status_code == 200
          and not os.path.exists(os.path.join(app_mod.EXAM_DIR, f"评分规则_exam{task_eid}.json")))
    with patch.object(plagiarism, "run", return_value=([], [], {})):
        plagiarism_csv = admin.get(f"/scores/{task_eid}/plagiarism/csv")
    check("查重 CSV 使用内存导出", plagiarism_csv.status_code == 200
          and not os.path.exists(os.path.join(app_mod.EXAM_DIR, f"抄袭检测_exam{task_eid}.csv")),
          plagiarism_csv.status_code)

    # 换题缓存只在写库成功后失效。
    cache_eid = make_exam("缓存顺序", ["single"], running=False)
    q1 = add_theory(cache_eid, "缓存题一")
    q2 = db.add_question({"qtype": "single", "stem": "缓存题二",
                          "options": ["甲", "乙"], "answer": "A", "score": 2})
    observed = []
    with patch.object(db, "invalidate", side_effect=lambda: observed.append(db.exam_question_ids(cache_eid))):
        admin.post(f"/exam/{cache_eid}/delq/{q1}", data={"_csrf": csrf})
    check("删除后失效缓存", bool(observed) and all(q1 not in ids for ids in observed), observed)
    observed = []
    with patch.object(db, "invalidate", side_effect=lambda: observed.append(db.exam_question_ids(cache_eid))):
        admin.post(f"/exam/{cache_eid}/addq", data={"_csrf": csrf, "qids": str(q1)})
    check("新增写库后失效缓存", bool(observed) and all(q1 in ids for ids in observed), observed)
    observed = []
    with patch.object(db, "invalidate", side_effect=lambda: observed.append(db.exam_question_ids(cache_eid))):
        admin.post(f"/exam/{cache_eid}/clearq", data={"_csrf": csrf})
    check("清空后失效缓存", bool(observed) and all(not ids for ids in observed), observed)

    db.set_exam_questions(cache_eid, [q1])
    with patch.object(db, "random_pick", return_value=[q1]):
        response = admin.post(f"/exam/{cache_eid}/random", data={"_csrf": csrf, "n": "5"})
    with admin.session_transaction() as session:
        flashes = " ".join(message for _category, message in session.get("_flashes", []))
    check("随机抽题报告实际新增数", response.status_code == 302
          and "没有新增" in flashes, flashes)

    # 旧 CSV 入口委托当前汇总导出。
    export_path = os.path.join(_tmp.name, "兼容导出.csv")
    check("旧 export_csv 委托现行实现", exm.export_csv(task_eid, export_path) == export_path)
    with open(export_path, "r", encoding="utf-8-sig") as f:
        check("旧 export_csv 使用当前列结构", "座位号" in f.readline())


if __name__ == "__main__":
    try:
        main()
    finally:
        _tmp.cleanup()
    if FAIL:
        print("[FAIL]", len(FAIL), FAIL)
        raise SystemExit(1)
    print("[OK] 服务端审计修复聚焦回归全部通过")

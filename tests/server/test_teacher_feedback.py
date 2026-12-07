# -*- coding: utf-8 -*-
"""教师端反馈回归：离线清理、导出脱敏、评讲分组与 PDF 原卷。"""
import csv
import io
import os
import re
import sys
import tempfile

from PIL import Image

_tmp = tempfile.TemporaryDirectory(prefix="exam_feedback_test_", ignore_cleanup_errors=True)
os.environ["EXAM_DB"] = os.path.join(_tmp.name, "test.db")
os.environ["EXAM_AUTH_FILE"] = os.path.join(_tmp.name, "auth.json")
os.environ["EXAM_DATA"] = _tmp.name
os.environ["EXAM_ADMIN_PASSWORD"] = "Admin@123"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from ikeexam.server import app as app_mod, db  # noqa: E402

db.init()
app_mod.app.config["TESTING"] = True
api = app_mod.app.test_client()


def main():
    db.clear_students()
    db.upsert_student("OLD-OFFLINE", "192.0.2.10", "", name="旧考生", seat="99")
    db.upsert_student("KEEP-ONLINE", "192.0.2.11", "", name="本场考生", seat="01")
    c = db.conn()
    c.execute("UPDATE students SET last_seen=? WHERE hostname='OLD-OFFLINE'",
              (db.now() - db.ONLINE_TIMEOUT - 10,))
    c.commit()
    c.close()
    eid = db.create_exam({"title": "教师反馈回归", "etype": "", "duration": 30,
                          "theory_duration": 30})
    qid = db.add_question({"qtype": "single", "stem": "1+1=?",
                           "options": ["1", "2"], "answer": "B", "score": 5})
    db.set_exam_questions(eid, [qid])
    db.set_question_types(eid, ["single", "drawing"])
    db.set_drawing_config(eid, {"brief": "画图 / 拼豆", "styles": ["draw", "beads"]})
    ok, msg = db.start_exam(eid, "39人测试班", False)
    assert ok, msg
    assert db.get_student("OLD-OFFLINE") is None
    assert db.get_student("KEEP-ONLINE") is not None

    first = api.post("/api/hello", json={"hostname": "KEEP-ONLINE", "name": "本场考生",
                                         "seat": "01", "fresh_login": True}).get_json()
    assert first.get("ok"), first
    token = first["token"]
    pid = first["participant_id"]
    second = api.post("/api/hello", json={"hostname": "SECOND-PC", "name": "第二名",
                                          "seat": "02", "fresh_login": True}).get_json()
    assert second.get("ok"), second
    submitted = api.post("/api/theory/submit", headers={"X-Exam-Token": token},
                         json={"host": "KEEP-ONLINE", "exam_id": eid,
                               "answers": {str(qid): "B"}})
    assert submitted.get_json().get("score") == 5, submitted.get_json()

    image_path = os.path.join(_tmp.name, "drawing.png")
    Image.new("RGB", (180, 120), "skyblue").save(image_path)
    db.save_drawing(eid, "KEEP-ONLINE", "drawing.png", image_path,
                    os.path.getsize(image_path), kind="draw", participant_id=pid)
    db.save_drawing(eid, "KEEP-ONLINE", "beads.png", image_path,
                    os.path.getsize(image_path), kind="beads", participant_id=pid)

    review = app_mod._review_payload(eid)
    assert review["cards"][0]["right_n"] == 1
    assert review["cards"][0]["blank_n"] == 0
    assert [section["kind"] for section in review["drawing_sections"]] == ["draw", "beads"]

    csv_path = os.path.join(_tmp.name, "scores.csv")
    db.export_full_csv(eid, csv_path)
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as stream:
        header = next(csv.reader(stream))
    assert "机器名" not in header and "IP" not in header, header

    html = api.get("/login").get_data(as_text=True)
    csrf = re.search(r'name="_csrf" value="([^"]+)"', html).group(1)
    login = api.post("/login", data={"password": "Admin@123", "next": "/", "_csrf": csrf})
    assert login.status_code == 302, login.status_code
    with api.session_transaction() as session:
        csrf = session["_csrf"]
    refs = [{"participant_id": pid, "hostname": "KEEP-ONLINE"}]
    pdf = api.post(f"/admin_api/exam/{eid}/answers/pdf", json={"students": refs},
                   headers={"X-CSRF-Token": csrf})
    assert pdf.status_code == 200, pdf.get_data(as_text=True)
    assert pdf.data.startswith(b"%PDF-") and len(pdf.data) > 1000, len(pdf.data)

    xlsx = api.get(f"/scores/{eid}/xlsx")
    assert xlsx.status_code == 200
    from openpyxl import load_workbook
    workbook = load_workbook(io.BytesIO(xlsx.data), read_only=True)
    for sheet in workbook:
        headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
        assert "机器标识" not in headers and "IP" not in headers, (sheet.title, headers)
    workbook.close()

    blocked = api.post("/admin_api/students/clear", json={"mode": "all"},
                       headers={"X-CSRF-Token": csrf})
    assert blocked.status_code == 400 and not blocked.get_json().get("ok")
    db.set_exam_status(eid, "stopped")
    cleared = api.post("/admin_api/students/clear", json={"mode": "all"},
                       headers={"X-CSRF-Token": csrf})
    assert cleared.status_code == 200 and cleared.get_json().get("ok")
    assert db.full_report(eid), "清空学生机后历史成绩必须保留"
    print("[OK] 教师端反馈回归全部通过")


if __name__ == "__main__":
    main()

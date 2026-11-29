# -*- coding: utf-8 -*-
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
tmp = tempfile.mkdtemp(prefix="ikeexam_online_test_")
os.environ["EXAM_DB"] = os.path.join(tmp, "test.db")
os.environ["EXAM_AUTH_FILE"] = os.path.join(tmp, "auth.json")
os.environ["EXAM_ADMIN_PASSWORD"] = "Admin@123"

from ikeexam.server import db

db.init()
db.register_student("PC-ONLINE", "127.0.0.1", "", name="合成学生", seat="1")
now = db.now()
c = db.conn()
c.execute("UPDATE students SET last_seen=? WHERE hostname=?", (now - 12, "PC-ONLINE"))
c.commit()
c.close()
assert db.list_students()[0]["online"], "12 秒内的心跳应仍按统一在线阈值判定"

base = os.path.join(ROOT, "src", "ikeexam", "server", "templates")
with open(os.path.join(base, "base.html"), encoding="utf-8") as f:
    assert "::selection{background:#2563eb;color:#fff}" in f.read()
with open(os.path.join(base, "exam_edit.html"), encoding="utf-8") as f:
    text = f.read()
assert "JSON.parse(q.payload" in text and "(payload.slots || [])" in text
assert "绿点题型" not in text
print("[OK] 在线阈值、选择颜色与拖拽题回读回归通过")

# -*- coding: utf-8 -*-
"""安装包直接脚本入口在隔离 Python 环境下也能完成顶层导入。"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_installer_closes_only_own_runtime():
    for filename in ("ikeexam_student.iss", "ikeexam_teacher.iss"):
        text = (ROOT / "installer" / filename).read_text(encoding="utf-8")
        assert "function PrepareToInstall" in text
        assert "'runtime\\pythonw.exe'" in text and "'runtime\\python.exe'" in text
        assert "$expected -contains [IO.Path]::GetFullPath($_.ExecutablePath)" in text
        assert "$root=$args[0]" in text
        assert "SaveStringToFile(ScriptPath, Script, False)" in text
        assert '-ExecutionPolicy Bypass -File "' in text
        assert "请先保存并提交当前答卷" in text
        assert "taskkill" not in text.lower()
        assert "-Im pythonw.exe" not in text
        assert "DefaultDirName={commonpf}\\" in text
        assert "PrivilegesRequired=admin" in text


def test_installed_paths_are_user_writable():
    with tempfile.TemporaryDirectory(prefix="ikeexam_paths_test_") as root:
        env = os.environ.copy()
        env["LOCALAPPDATA"] = root
        env.pop("EXAM_WORK", None)
        code = """
import os, runpy, sys
from unittest.mock import patch
sys.executable = r'C:\\Program Files\\iKeExam\\runtime\\pythonw.exe'
root = sys.argv[2]
client = runpy.run_path(sys.argv[1], run_name='ikeexam_entrypoint_smoke')
work = os.path.join(root, 'ikeexam-student', 'ikee_Exam')
assert client['WORK_ROOT'] == work, client['WORK_ROOT']
with patch.object(client['Config'], 'load', lambda self: None):
    cfg = client['Config']()
assert cfg.FILE == os.path.join(root, 'ikeexam-student', 'config.json'), cfg.FILE
cfg.save()
teacher = runpy.run_path(os.path.join(os.path.dirname(client['CLIENT_DIR']), 'teacher', 'teacher_app.py'), run_name='ikeexam_teacher_smoke')
assert teacher['_CONFIG'] == os.path.join(root, 'ikeexam-teacher', 'config.json'), teacher['_CONFIG']
assert os.environ['EXAM_DATA'] == os.path.join(root, 'ikeexam-teacher'), os.environ.get('EXAM_DATA')
"""
        result = subprocess.run(
            [sys.executable, "-I", "-c", code, str(ROOT / "src/ikeexam/client/exam_client.py"), root],
            cwd=root, env=env, capture_output=True, text=True,
            timeout=30, encoding="utf-8", errors="replace")
        assert result.returncode == 0, (result.stdout, result.stderr)


def main():
    test_installer_closes_only_own_runtime()
    test_installed_paths_are_user_writable()
    code = (
        "import runpy, sys; "
        "runpy.run_path(sys.argv[1], run_name='ikeexam_entrypoint_smoke')"
    )
    with tempfile.TemporaryDirectory(prefix="ikeexam_entrypoint_test_") as root:
        env = os.environ.copy()
        env["EXAM_DATA"] = root
        env["EXAM_WORK"] = os.path.join(root, "work")
        for rel in ("src/ikeexam/teacher/teacher_app.py",
                    "src/ikeexam/client/exam_client.py"):
            result = subprocess.run(
                [sys.executable, "-I", "-c", code, str(ROOT / rel)],
                cwd=root, env=env, capture_output=True, text=True,
                timeout=30, encoding="utf-8", errors="replace")
            assert result.returncode == 0, (
                rel, result.returncode, result.stdout, result.stderr)
    print("[OK] 安装进程范围检查与学生端、老师端直接脚本入口导入通过")


if __name__ == "__main__":
    main()

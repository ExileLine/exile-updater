# -*- coding: utf-8 -*-
# @Time    : 2026-12-01 23:00:00
# @Author  : yangyuexiong
# @File    : test_scaffold.py

import ast
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_built_files():
    """验证已提交的单文件 CLI 与可运行样例均来自当前模板。"""
    subprocess.run([sys.executable, ROOT / "tools/build_scaffold.py", "--check"], check=True)
    assert (ROOT / "BACKEND_GUIDELINES.md").exists()
    assert not (ROOT / "backend-coding-standards.md").exists()
    assert not (ROOT / "app/tasks/scheduler.py").exists()
    assert not (ROOT / "app/models/aps_task.py").exists()


def test_standalone_generation(tmp_path):
    """从独立脚本生成项目，并验证预览、重复生成和强制覆盖语义。"""
    cli = shutil.copy2(ROOT / "init_fastapi_project.sh", tmp_path)
    target = tmp_path / "demo service"
    args = [cli, "--target", target, "--name", "demo-service", "--author", "示例作者", "--table-prefix", "demo_", "--skip-assets"]
    subprocess.run([*args, "--dry-run"], cwd=tmp_path, check=True)
    assert not target.exists()
    before = datetime.now().replace(microsecond=0)
    subprocess.run(args, cwd=tmp_path, check=True)
    after = datetime.now()
    assert (target / "scripts/dev.sh").stat().st_mode & 0o111
    assert 'name = "demo-service"' in (target / "pyproject.toml").read_text()
    assert "demo_service.db" in (target / ".env.development").read_text()
    assert "demo_admin" in (target / "migrations/versions/0001.py").read_text()
    assert not (target / "app/static/swagger-ui.css").exists()
    assert (target / "BACKEND_GUIDELINES.md").exists()
    assert not (target / "backend-coding-standards.md").exists()
    readme_text = (target / "README.md").read_text()
    assert "BACKEND_GUIDELINES.md" in readme_text
    assert "backend-coding-standards.md" not in readme_text
    assert not (target / "app/tasks/scheduler.py").exists()
    assert not (target / "app/models/aps_task.py").exists()
    assert "aps_tasks" not in (target / "migrations/versions/0001.py").read_text()
    assert "apscheduler" not in (target / "pyproject.toml").read_text()
    stamp = (target / "app/__init__.py").read_text().splitlines()[1].removeprefix("# @Time    : ")
    variables = {
        "PROJECT_NAME": "demo-service",
        "PROJECT_IDENTIFIER": "demo_service",
        "AUTHOR": "示例作者",
        "CURRENT_TIME": stamp,
        "TABLE_PREFIX": "demo_",
    }
    for template in (ROOT / "templates/fastapi").rglob("*.tmpl"):
        output = target / template.relative_to(ROOT / "templates/fastapi").with_suffix("")
        expected = re.sub(r"@@([A-Z_]+)@@", lambda match: variables[match[1]], template.read_text())
        assert output.read_text() == expected, output
    for source in target.rglob("*.py"):
        lines = source.read_text().splitlines()
        assert lines[0] == "# -*- coding: utf-8 -*-" and lines[2] == "# @Author  : 示例作者"
        assert before <= datetime.strptime(lines[1], "# @Time    : %Y-%m-%d %H:%M:%S") <= after
        assert lines[3] == f"# @File    : {source.name}"
        check_python_layout(source)
    entry, extra = target / "app/main.py", target / "keep.txt"
    entry.write_text("用户改动")
    extra.write_text("额外文件")
    subprocess.run(args, cwd=tmp_path, check=True)
    assert entry.read_text() == "用户改动"
    subprocess.run([*args, "--force", "--dry-run"], cwd=tmp_path, check=True)
    assert entry.read_text() == "用户改动"
    subprocess.run([*args, "--force"], cwd=tmp_path, check=True)
    assert "def create_app(" in entry.read_text() and extra.read_text() == "额外文件"


def check_python_layout(path):
    """核对函数说明、字典布局和换行调用中同层参数的位置。"""
    source = path.read_text()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(node) or ""
            assert re.search(r"[\u4e00-\u9fff]", doc), (path, node.lineno)
        if isinstance(node, ast.Dict) and node.keys:
            items = [key or value for key, value in zip(node.keys, node.values)]
        elif isinstance(node, ast.Call) and node.args + node.keywords:
            items = sorted([*node.args, *node.keywords], key=lambda arg: (arg.lineno, arg.col_offset))
            if node.func.end_lineno == node.end_lineno:
                continue
        else:
            continue
        start = node.func.end_lineno if isinstance(node, ast.Call) else node.lineno
        assert start < items[0].lineno and items[-1].end_lineno < node.end_lineno, (path, start)
        assert all(left.end_lineno < right.lineno for left, right in zip(items, items[1:])), (path, start)

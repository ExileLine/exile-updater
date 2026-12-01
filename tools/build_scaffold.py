# -*- coding: utf-8 -*-
# @Time    : 2026-12-01 22:50:00
# @Author  : yangyuexiong
# @File    : build_scaffold.py

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates/fastapi"
TOKENS = re.compile(r"@@(AUTHOR|CURRENT_TIME|PROJECT_NAME|PROJECT_IDENTIFIER|TABLE_PREFIX)@@")
DEFAULTS = {
    "PROJECT_NAME": "exile_updater",
    "PROJECT_IDENTIFIER": "exile_updater",
    "AUTHOR": "yangyuexiong",
    "TABLE_PREFIX": "",
}


def build(check: bool) -> int:
    """生成独立脚本和仓库样例；检查模式仅报告内容差异。"""
    templates = sorted(TEMPLATES.rglob("*.tmpl"))
    paths = [path.relative_to(TEMPLATES).with_suffix("") for path in templates]
    commands = ['run_mkdir "$TARGET_DIR"', 'APP_DIR="$TARGET_DIR/app"']
    commands.extend(f'run_mkdir "$TARGET_DIR/{path}"' for path in sorted({path.parent for path in paths if path.parent != Path(".")}))
    outputs = {}
    for template, path in zip(templates, paths):
        source = template.read_text()
        if source and not source.endswith("\n"):
            raise ValueError(f"模板末尾缺少换行: {path}")
        if "SCAFFOLD_EOF" in source.splitlines():
            raise ValueError(f"模板含有保留的终止行: {path}")
        commands.append(f"""write_file "$TARGET_DIR/{path}" <<'SCAFFOLD_EOF'\n{source}SCAFFOLD_EOF""")
        if path == Path("scripts/dev.sh"):
            commands.append('if [[ "$DRY_RUN" -eq 0 && "$FILE_WRITTEN" -eq 1 ]]; then chmod +x "$TARGET_DIR/scripts/dev.sh"; fi')
        if path.name in {"README.md", ".gitignore"}:
            continue
        target = ROOT / path
        previous = target.read_text() if target.exists() else ""
        stamp = re.search(r"(?m)^# @Time    : (\d{4}-\d{2}-\d{2} \d\d:\d\d:\d\d)$", previous)
        values = DEFAULTS | {
            "CURRENT_TIME": stamp[1] if stamp else datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        outputs[target] = TOKENS.sub(lambda match: values[match[1]], source)
    script = (ROOT / "tools/initializer.sh.in").read_text()
    outputs[ROOT / "init_fastapi_project.sh"] = script.replace("# @GENERATE_FILES@", "\n\n".join(commands))
    stale = []
    for target, expected in outputs.items():
        if target.exists() and target.read_text() == expected:
            continue
        stale.append(target.relative_to(ROOT))
        if not check:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(expected)
    if check and stale:
        print("需要重新构建", *stale, sep="\n", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="从模板生成单文件 CLI 和仓库样例")
    parser.add_argument("--check", action="store_true", help="检查生成内容是否与模板一致")
    sys.exit(build(parser.parse_args().check))

"""Validate the skill package without running a renderer or a model."""

import ast
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml


ROOT = Path(__file__).resolve().parents[1]
NAME = "visual-realism"


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def validate_metadata():
    skill = read("SKILL.md")
    header = re.match(r"\A---\n(.*?)\n---\n", skill, re.DOTALL)
    check(header, "SKILL.md needs a YAML header")
    meta = yaml.safe_load(header[1])
    check(isinstance(meta, dict) and meta.get("name") == NAME, "Incorrect skill name")
    description = meta.get("description")
    check(isinstance(description, str) and 0 < len(description.strip()) <= 1024,
          "Missing or invalid skill description")
    for section in ("modeling", "surfaces", "lighting", "motion", "tools", "integration", "contact"):
        check(f"](references/{section}.md)" in skill, f"Missing reference: {section}")
    check("MIT License" in read("LICENSE"), "MIT license missing")
    ui = yaml.safe_load(read("agents/openai.yaml"))["interface"]
    for field in ("display_name", "short_description", "default_prompt"):
        check(isinstance(ui.get(field), str) and ui[field].strip(), f"Invalid {field}")
    check(25 <= len(ui["short_description"]) <= 64, "界面简介长度应在 25 到 64 字之间")
    check(f"${NAME}" in ui["default_prompt"], "Prompt should invoke the skill by name")
    check(f"${NAME}" in read("README.md"), "README should include a usage example")


def validate_links():
    docs = [ROOT / path for path in ("README.md", "SKILL.md", "CONTRIBUTING.md")]
    for folder in ("examples", "references"):
        docs.extend((ROOT / folder).rglob("*.md"))
    for doc in docs:
        body = doc.read_text(encoding="utf-8")
        for url in re.findall(r"\]\(([^)\s]+)\)", body):
            parts = urlsplit(url)
            if parts.scheme or parts.netloc or not parts.path:
                continue
            target = (doc.parent / unquote(parts.path)).resolve()
            check(target.is_relative_to(ROOT) and target.is_file(),
                  f"{doc.relative_to(ROOT)} has a broken local link: {url}")


def validate_helpers():
    tools = read("references/tools.md")
    scripts = sorted((ROOT / "scripts").glob("*.py"))
    for path in ("examples/studio_examples.py", "examples/side_table.py", "tests/contact_probe_blender.py"):
        compile(read(path), path, "exec")
    expected = {"studio.py", "forms.py", "inspect_model.py", "light_probe.py", "contact_probe.py"}
    check({p.name for p in scripts} >= expected, "Missing modeling or inspection helper")
    for script in scripts:
        source = script.read_text(encoding="utf-8")
        compile(source, str(script), "exec")
        check(f"](../scripts/{script.name})" in tools, f"Undocumented helper: {script.name}")
        check(not re.search(r"(?i)[a-z]:[\\/](?:users|program files|application)[\\/]", source),
              f"Local machine path in {script.name}")
    for snippet in re.findall(r"```python\n(.*?)\n```", tools, re.DOTALL):
        ast.parse(snippet)


if __name__ == "__main__":
    validate_metadata()
    validate_links()
    validate_helpers()
    print("技能元数据、脚本语法、参考资料、本地链接和许可证检查通过。")

"""Validate the skill package without running a renderer or a model."""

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
    check("](references/surfaces.md)" in skill, "Missing surface reference")
    check("MIT License" in read("LICENSE"), "MIT license missing")
    ui = yaml.safe_load(read("agents/openai.yaml"))["interface"]
    for field in ("display_name", "short_description", "default_prompt"):
        check(isinstance(ui.get(field), str) and ui[field].strip(), f"Invalid {field}")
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


if __name__ == "__main__":
    validate_metadata()
    validate_links()
    print("Skill metadata, references, local links and license passed.")

#!/usr/bin/env python3
"""Build a private local Skill Atlas copy without modifying the public repo."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Iterable


MAX_SKILL_BYTES = 512 * 1024
TITLE_LIMIT = 120
DESCRIPTION_LIMIT = 240
PUBLIC_MARKER = "const items=[], snapshot='隐私安全空白模板';"

SECRET_PATTERNS = (
    (re.compile(r"-----BEGIN [^-]+-----.*?-----END [^-]+-----", re.S), "[redacted]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{10,}\b"), "[redacted]"),
    (
        re.compile(
            r"(?i)\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret)\s*[:=]\s*[^\s,;]+"
        ),
        "[redacted]",
    ),
    (re.compile(r"(?i)\bBearer\s+[^\s,;]+"), "Bearer [redacted]"),
    (re.compile(r"/Users/[^\s\"'<>]+"), "[local path removed]"),
    (re.compile(r"/Volumes/[^\s\"'<>]+"), "[local path removed]"),
)


def redact(value: str, limit: int) -> str:
    value = " ".join(value.replace("\r", " ").replace("\n", " ").split())
    for pattern, replacement in SECRET_PATTERNS:
        value = pattern.sub(replacement, value)
    return value[:limit].strip()


def scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1]
    return value.strip()


def frontmatter_value(text: str, keys: tuple[str, ...]) -> str:
    if not text.startswith("---"):
        return ""
    end = text.find("\n---", 3)
    if end < 0:
        return ""
    frontmatter = text[3:end]
    key_pattern = "|".join(re.escape(key) for key in keys)
    match = re.search(rf"(?im)^\s*(?:{key_pattern})\s*:\s*(.+?)\s*$", frontmatter)
    return scalar(match.group(1)) if match else ""


def first_heading(text: str) -> str:
    match = re.search(r"(?m)^\s*#\s+(.+?)\s*$", text)
    return scalar(match.group(1)) if match else ""


def iter_skill_files(root: Path) -> Iterable[Path]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Skill root must be a real directory: {root}")
    for directory, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        directory_path = Path(directory)
        dirnames[:] = sorted(
            name
            for name in dirnames
            if not (directory_path / name).is_symlink()
        )
        for filename in sorted(filenames):
            path = directory_path / filename
            if filename == "SKILL.md" and not path.is_symlink() and path.is_file():
                yield path


def read_metadata(path: Path) -> tuple[str, str]:
    if path.stat().st_size > MAX_SKILL_BYTES:
        return path.parent.name, ""
    text = path.read_text(encoding="utf-8", errors="replace")
    title = frontmatter_value(text, ("name", "title")) or first_heading(text) or path.parent.name
    description = frontmatter_value(text, ("description", "summary"))
    return redact(title, TITLE_LIMIT) or "本地技能", redact(description, DESCRIPTION_LIMIT)


def unique_id(title: str, used: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "local-skill"
    candidate = base
    number = 2
    while candidate in used:
        candidate = f"{base}-{number}"
        number += 1
    used.add(candidate)
    return candidate


def collect(roots: list[Path]) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    used: set[str] = set()
    seen: set[Path] = set()
    for root in roots:
        for skill_file in iter_skill_files(root):
            real_path = skill_file.resolve()
            if real_path in seen:
                continue
            seen.add(real_path)
            title, description = read_metadata(skill_file)
            items.append(
                {
                    "id": unique_id(title, used),
                    "cat": "本地技能",
                    "title": title,
                    "desc": description,
                    "cmd": title,
                    "loc": [{"source": "本机私有", "plugin": "", "version": ""}],
                }
            )
    items.sort(key=lambda item: (str(item["title"]).lower(), str(item["id"])))
    return items


def ensure_private_directory(path: Path) -> None:
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path, 0o700)


def is_inside(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def build_index(template: Path, output: Path, items: list[dict[str, object]]) -> None:
    text = template.read_text(encoding="utf-8")
    if PUBLIC_MARKER not in text:
        raise ValueError("The public dashboard template changed and cannot be safely patched")

    data = json.dumps(items, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    text = text.replace(
        PUBLIC_MARKER,
        f"const items={data}, snapshot='本机私有';",
        1,
    )
    text = text.replace(
        "const categories={全部:['grid']}",
        "const categories={全部:['grid'],'本地技能':['layers','#3c614e','#ebf8f0']}",
        1,
    )
    text = text.replace(
        "const sources=['全部来源']",
        "const sources=['全部来源','本机私有']",
        1,
    )
    text = text.replace(
        "公开版本不包含任何个人技能名称、描述、调用名称、安装来源或本机路径。当前目录为空，方便你在本地私下接入自己的数据。",
        "这是本机私有副本，数据由指定的本地目录生成，不会写入公开仓库。",
        1,
    )
    text = text.replace(
        "这是公开的空白看板模板，没有载入任何私人 Skill 数据。",
        "这是本机私有看板，数据来自指定的本地目录。",
        1,
    )
    output.write_text(text, encoding="utf-8")
    os.chmod(output, 0o600)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a local-only Skill Atlas copy")
    parser.add_argument("--template", type=Path, required=True, help="Path to the public index.html")
    parser.add_argument("--root", type=Path, action="append", required=True, help="Allowlisted Skill root, repeatable")
    parser.add_argument("--output-dir", type=Path, required=True, help="Private output directory outside the public repo")
    parser.add_argument("--dry-run", action="store_true", help="Scan and report a count without writing files")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    template = args.template.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    public_repo = template.parent

    if not template.is_file():
        raise ValueError(f"Template does not exist: {template}")
    if is_inside(output_dir, public_repo):
        raise ValueError("Output must stay outside the public repository")

    roots: list[Path] = []
    for raw_root in args.root:
        expanded_root = raw_root.expanduser()
        if expanded_root.is_symlink():
            raise ValueError(f"Skill root must not be a symlink: {expanded_root}")
        roots.append(expanded_root.resolve())
    items = collect(roots)
    if args.dry_run:
        print(f"local_skill_count={len(items)}")
        return 0

    ensure_private_directory(output_dir)
    site_dir = output_dir / "site"
    ensure_private_directory(site_dir)
    catalog_path = site_dir / "catalog.private.json"
    catalog_path.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(catalog_path, 0o600)
    build_index(template, site_dir / "index.html", items)
    print(f"local_skill_count={len(items)}")
    print(f"private_site={site_dir}")
    print("network_access=none")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(2)

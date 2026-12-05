"""Kiểm tra __manifest__.py của các module trong custom_addons/:

- đọc được bằng ast.literal_eval (đúng cú pháp dict thuần),
- có name, version dạng 18.0.x.y.z, license,
- mọi file khai báo trong data/demo đều tồn tại.

Chạy trong CI, hoặc tay: python3 scripts/ci/check_manifests.py
"""

import ast
import re
import sys
from pathlib import Path

ADDONS = Path(__file__).resolve().parents[2] / "custom_addons"
VERSION = re.compile(r"^18\.0\.\d+\.\d+\.\d+$")


def check(manifest):
    module = manifest.parent
    try:
        data = ast.literal_eval(manifest.read_text(encoding="utf-8"))
    except (SyntaxError, ValueError) as exc:
        return [f"cannot parse manifest: {exc}"]
    if not isinstance(data, dict):
        return ["manifest is not a dict"]

    errors = []
    for key in ("name", "version", "license"):
        if not data.get(key):
            errors.append(f"missing '{key}'")
    version = data.get("version", "")
    if version and not VERSION.match(version):
        errors.append(f"version '{version}' should look like 18.0.1.0.0")
    for key in ("data", "demo"):
        for rel in data.get(key, []):
            if not (module / rel).is_file():
                errors.append(f"{key} file not found: {rel}")
    return errors


def main():
    manifests = sorted(ADDONS.glob("*/__manifest__.py"))
    if not manifests:
        print("No modules found in custom_addons/", file=sys.stderr)
        return 1
    failed = False
    for manifest in manifests:
        errors = check(manifest)
        name = manifest.parent.name
        if errors:
            failed = True
            for err in errors:
                print(f"::error file={manifest.relative_to(ADDONS.parent)}::{name}: {err}")
        else:
            print(f"ok  {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

"""In danh sách module nhóm cài được, cách nhau bằng dấu phẩy, để truyền cho odoo -i/-u.

Dùng trong CI (.github/workflows/ci.yml) và scripts/deploy.sh:

    python3 scripts/ci/list_modules.py
"""

import ast
from pathlib import Path

ADDONS = Path(__file__).resolve().parents[2] / "custom_addons"


def installable_modules():
    names = []
    for manifest in sorted(ADDONS.glob("*/__manifest__.py")):
        data = ast.literal_eval(manifest.read_text(encoding="utf-8"))
        if data.get("installable", True):
            names.append(manifest.parent.name)
    return names


if __name__ == "__main__":
    print(",".join(installable_modules()))

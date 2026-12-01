"""Compose preview pages: python compose.py <template> <helpers> <out_dir> [variant ...]
With --apply <variant>, rewrite the template itself with that variant."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from variants import VARIANTS  # noqa: E402


def swap(text: str, css: str, js: str) -> str:
    text, n1 = re.subn(r"/\* bg:start \*/.*?/\* bg:end \*/", lambda m: css, text, flags=re.S)
    text, n2 = re.subn(r"  /\* bg-draw:start \*/.*?/\* bg-draw:end \*/", lambda m: js, text, flags=re.S)
    assert n1 == 1 and n2 == 1, (n1, n2)
    return text


args = sys.argv[1:]
if args[0] == "--apply":
    name, template = args[1], Path(args[2])
    template.write_text(swap(template.read_text(encoding="utf-8"), *VARIANTS[name]), encoding="utf-8")
    print("applied", name)
else:
    template, helpers, out = Path(args[0]), Path(args[1]).read_text(encoding="utf-8"), Path(args[2])
    out.mkdir(parents=True, exist_ok=True)
    base = template.read_text(encoding="utf-8")
    for name in args[3:] or VARIANTS:
        html = swap(base, *VARIANTS[name]).replace("__HELPERS__", helpers)
        (out / f"{name}.html").write_text(html, encoding="utf-8")
        print("wrote", name)

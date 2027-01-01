"""Generate discovery files from reviewed public Markdown without importing the SDK."""
import json
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
VERSION = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text("utf8"), re.M)[1]
REPO = "https://github.com/Romero-Softwares/pymtiger/blob/"
PUBLIC = "https://merotec.online/pymtiger/"
GUIDES = {"motor-overload": "en", "inspecao-sinais": "pt-BR", "tasks": "pt-BR"}


def catalog():
    source = (DOCS / "api.md").read_text("utf8")
    if not source.startswith("# API " + VERSION + "\n"):
        raise ValueError("Update docs/api.md for " + VERSION)
    items = []
    module = None
    for line in source.splitlines():
        if line.startswith("## "):
            module = line[3:] if line.startswith("## pymtiger") else None
        # The ui chapter also demonstrates two root-level imports.
        if module == "pymtiger.ui" and line.startswith(("- `PropertyEditor(", "- `PropertySpec(")):
            continue
        if not module or not line.startswith("- `"):
            continue
        signature, _, doc = line[3:].partition("`")
        name = signature.partition("(")[0]
        if not name.isidentifier():
            continue
        platforms = ["Python"]
        if module == "pymtiger.remote":
            platforms = ["Windows", "Linux", "synthetic"]
        elif module == "pymtiger.business":
            platforms = ["Python", "SQLite"]
        elif module == "pymtiger.ui":
            platforms = ["Windows", "Linux", "web"]
        elif module.endswith(".hardware"):
            platforms = ["Android"]
        elif name == "DesktopScope":
            platforms = ["Windows", "Linux"]
        elif name in ("SerialPort", "USBDevice", "serial_ports"):
            platforms = ["Windows", "Linux"]
        elif name == "scope_html":
            platforms = ["Python", "web"]
        items.append(dict(module=module, name=name, signature=signature,
                          description=doc.lstrip(" —") or f"Public API of {module}",
                          platforms=platforms, version=VERSION,
                          url=REPO + "v" + VERSION + "/docs/api.md#" + module.replace(".", "")))
    return json.dumps(items, ensure_ascii=False, indent=2) + "\n"


def render(slug, lang):
    text = (DOCS / (slug + ".md")).read_text("utf8")
    if slug == "inspecao-sinais":
        text = text.split("## Página HTML")[0]
    title = escape(text.splitlines()[0][2:])
    parts = [f'<!doctype html><html lang="{lang}"><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             f'<title>{title} | PyMTiger {VERSION}</title>',
             f'<link rel="canonical" href="{PUBLIC}{slug}.html">',
             '<style>body{max-width:48rem;margin:4vh auto;padding:1rem;font:18px/1.55 system-ui;color:#162942}'
             'pre{background:#102638;color:white;padding:1rem;overflow:auto}a{color:#006c70}</style>',
             f'<nav><a href="./">PyMTiger {VERSION}</a></nav>']

    if slug in ("motor-overload", "inspecao-sinais"):
        for other in ("motor-overload", "inspecao-sinais"):
            parts.insert(4, f'<link rel="alternate" hreflang="{GUIDES[other]}" href="{PUBLIC}{other}.html">')

    def link(match):
        label, url = match.groups()
        if url.endswith(".md") and url[:-3] in GUIDES:
            url = url[:-3] + ".html"
        elif not url.startswith("https://"):
            path = (DOCS / url).resolve().relative_to(ROOT)
            if not (ROOT / path).is_file():
                raise ValueError(url)
            url = REPO + "v" + VERSION + "/" + path.as_posix()
        return f'<a href="{url}">{label}</a>'

    for i, chunk in enumerate(re.split(r'^```\w*$', text, flags=re.M)):
        if i % 2:
            parts.append("<pre><code>" + escape(chunk.strip()) + "</code></pre>")
            continue
        for block in chunk.strip().split("\n\n"):
            tag = "h1" if block.startswith("# ") else "h2" if block.startswith("## ") else "p"
            html = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', link, escape(block.lstrip("# ")))
            html = re.sub(r'`([^`]+)`', r'<code>\1</code>', html)
            html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
            if html:
                parts.append(f"<{tag}>{html}</{tag}>")
    return "\n".join(parts) + "\n</html>\n"


def publish_static(folder):
    folder.mkdir(parents=True, exist_ok=True)
    pages = {slug + ".html": render(slug, lang) for slug, lang in GUIDES.items()}
    urls = "".join(f"<url><loc>{PUBLIC}{name}</loc></url>" for name in ["", *pages])
    pages["sitemap.xml"] = f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    pages["api.json"] = catalog()
    pages["llms.txt"] = (ROOT / "llms.txt").read_text("utf8")
    pages["llms-full.txt"] = f"# PyMTiger {VERSION}\n" + "".join(
        f"\nSource: {REPO}main/docs/{slug}.md\n\n" + (DOCS / (slug + ".md")).read_text("utf8")
        for slug in GUIDES)
    for name, body in pages.items():
        (folder / name).write_text(body, encoding="utf8", newline="\n")


if __name__ == "__main__":
    (ROOT / "api.json").write_text(catalog(), encoding="utf8", newline="\n")
    publish_static(ROOT / "dist/portal/server/pymtiger_docs")

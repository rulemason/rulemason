"""检查静态双语页面的可达内容、命令边界和仓库内链接。"""
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "website"
COMMANDS = [
    "uv tool install rulemason",
    "rulemason init --plan",
    "rulemason init",
    "/rulemason",
    "rulemason check",
    "rulemason check --json",
    "rulemason update --dry-run",
    "/rulemason cleanup",
    "/rulemason cleanup src",
]


class Page(HTMLParser):
    def __init__(self, filename):
        super().__init__()
        self.ids = set()
        self.attrs = []
        self.in_header = False
        self.languages = set()
        self.commands = {}
        self.current_command = None
        self.text = (SITE / filename).read_text(encoding="utf-8")
        self.feed(self.text)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            assert values["id"] not in self.ids
            self.ids.add(values["id"])
        self.attrs.append(values)
        if tag == "header":
            self.in_header = True
        if self.in_header and tag == "a" and "hreflang" in values and "hidden" not in values:
            self.languages.add(values["href"])
        if tag == "code" and "id" in values:
            self.current_command = values["id"]
            self.commands[self.current_command] = ""

    def handle_data(self, data):
        if self.current_command is not None:
            self.commands[self.current_command] += data

    def handle_endtag(self, tag):
        if tag == "header":
            self.in_header = False
        if tag == "code":
            self.current_command = None


@pytest.mark.parametrize(("page", "readme", "other"), [
    ("index.html", "README.md", "/en/"),
    ("en/index.html", "README.en.md", "/"),
])
def test_entry_points(page, readme, other):
    doc = (ROOT / readme).read_text(encoding="utf-8")
    site = Page(page)
    assert "v0.8.54" not in site.text
    for cmd in ("uv tool install rulemason", "rulemason init --plan", "rulemason check", "/rulemason cleanup"):
        assert cmd in doc[:3000]
        assert cmd in site.text
    for label in ("productionUsable", "--verify-ruff", "with-tests"):
        assert label in site.text and label in doc
    assert other in site.languages
    assert [site.commands[a["data-for"]] for a in site.attrs if "data-for" in a] == COMMANDS
    homepage = "https://rulemason.com/en/" if readme == "README.en.md" else "https://rulemason.com/"
    banner = re.fullmatch(r"\[!\[[^]]+\]\([^)]+\)\]\(([^)]+)\)", doc.splitlines()[0])
    assert banner and banner.group(1) == homepage
    links = re.findall(r"\[(?:官网|Website)\]\(([^)]+)\)", doc[:1500])
    assert homepage in links
    assert {"steps", "read", "keep", "check", "flow", "case", "tools", "faq", "safety",
            "pain", "compare", "cleanup"} <= site.ids


@pytest.mark.parametrize("page", ["index.html", "en/index.html"])
def test_local_destinations(page):
    site = Page(page)
    for values in site.attrs:
        for key in ("href", "src", "poster", "data-src"):
            value = values.get(key, "")
            if value.startswith("#"):
                assert value[1:] in site.ids
            if value.startswith("/"):
                assert (SITE / value.split("?")[0][1:]).exists(), value
        for key in ("aria-controls", "aria-labelledby", "data-for", "data-panel"):
            for target in values.get(key, "").split():
                assert target in site.ids


def test_language_parity():
    zh = Page("index.html")
    en = Page("en/index.html")
    assert zh.ids == en.ids
    for key in ("data-for", "data-panel"):
        left = [row[key] for row in zh.attrs if key in row]
        assert len(left) >= 3 and left == [row[key] for row in en.attrs if key in row]
    for page in (zh, en):
        assert not any(row.get("src", "").endswith(".gif") for row in page.attrs)

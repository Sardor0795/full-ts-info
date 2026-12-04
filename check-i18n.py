"""Check that the Uzbek translations in index.html still line up with the page.

The UZ/EN switch is positional: the Nth entry of each `uz` array replaces the Nth
matching element on the page. Adding or removing one element without the matching
translation shifts every later one. Run after editing content:

    python3 check-i18n.py
"""
import json, re, subprocess, sys
from html.parser import HTMLParser

VOID = {"br", "img", "input", "meta", "link", "hr", "source", "wbr"}
html = open("index.html", encoding="utf-8").read()
body = html[: html.index("<script>", html.index("<body"))]
KINDS = {"phaseTitles": "phaseTitles", "phaseTags": "phaseTags", "topicNames": "topicNames",
         "topicDescs": "topicDescs", "h3s": "h3s", "keyLis": "keyPoints",
         "versionNotes": "versionNotes", "paragraphs": "paragraphs", "comments": "comments"}


class Collect(HTMLParser):
    """Collects inner HTML of the elements switchLang() translates, in page order."""
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.stack, self.open, self.found = [], [], {k: [] for k in KINDS}

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            for r in self.open: r[1].append(self.get_starttag_text())
            return
        cls = set((dict(attrs).get("class") or "").split())
        anc = [c for _, c, _ in self.stack]
        in_tc = any("topic-content" in c for c in anc)
        kind = ("phaseTitles" if "phase-title" in cls else "phaseTags" if "phase-tag" in cls
                else "topicNames" if "topic-name" in cls else "topicDescs" if "topic-desc" in cls
                else "versionNotes" if "version-note" in cls
                else "h3s" if tag == "h3" and in_tc
                else "keyLis" if tag == "li" and any("key-points" in c for c in anc)
                else "paragraphs" if tag == "p" and anc and "topic-content" in anc[-1]
                else "comments" if "cm" in cls and in_tc else None)
        rec = [kind, []] if kind else None
        for r in self.open: r[1].append(self.get_starttag_text())
        if rec: self.open.append(rec)
        self.stack.append((tag, cls, rec))

    def handle_endtag(self, tag):
        if tag in VOID: return
        while self.stack:
            t, _, rec = self.stack.pop()
            if rec:
                self.open.remove(rec)
                self.found[rec[0]].append("".join(rec[1]))
            for r in self.open: r[1].append(f"</{t}>")
            if t == tag: break

    def handle_data(self, d):
        for r in self.open: r[1].append(d)
    def handle_entityref(self, n): self.handle_data(f"&{n};")
    def handle_charref(self, n): self.handle_data(f"&#{n};")


page = Collect()
page.feed(body)
src = re.search(r"var uz = (\{[\s\S]*?\n        \});", html).group(1)
uz = json.loads(subprocess.run(["node", "-e", f"process.stdout.write(JSON.stringify({src}))"],
                               capture_output=True, text=True, check=True).stdout)

ncode = lambda s: s.count("<code>")  # translations keep <code> snippets, so counts should match
text = lambda s: re.sub(r"<[^>]+>|\s+", " ", s).strip()[:110]
failed = False
for kind, uz_key in KINDS.items():
    en, tr = page.found[kind], uz.get(uz_key, [])
    bad = next((i for i, (a, b) in enumerate(zip(en, tr)) if ncode(a) != ncode(b)), None)
    ok = len(en) == len(tr) and bad is None
    failed |= not ok
    print(f"{'ok ' if ok else 'BAD'} {uz_key:12} page={len(en):4} uz={len(tr):4}")
    if bad is not None:
        print(f"    first suspect #{bad}\n    EN: {text(en[bad])}\n    UZ: {text(tr[bad])}")
names = [text(n) for n in page.found["topicNames"]]
dupes = {n for n in names if names.count(n) > 1}
if dupes:  # progress ticks are keyed by topic name
    failed = True
    print("BAD duplicate topic names:", dupes)
sys.exit(1 if failed else 0)

#!/usr/bin/env python3
"""Unit tests for doc_lint.py: heading to anchor, and link checking end to end.

Run from the repo root: python3 -m unittest discover -s devaing/scripts/gate -p "test_*.py"
Stdlib only. The link tests build a throwaway tree and change into it, because doc_lint
resolves links against the working directory.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import doc_lint  # noqa: E402

SLUGS = [
    # emphasis
    ("An _emph_ word", "an-emph-word"),
    ("An *emph* word", "an-emph-word"),
    ("snake_case_name", "snake_case_name"),
    # links
    ("See [docs](x.md) now", "see-docs-now"),
    ("See [docs][d] now", "see-docs-now"),
    # entities
    ("A &amp; B", "a--b"),
    ("Lt &lt;tag&gt; text", "lt-tag-text"),
    # tags
    ("Bold <b>word</b> here", "bold-word-here"),
    ("Press <kbd>Ctrl</kbd> now", "press-ctrl-now"),
    ('<a title="a>b">attr</a> t', "attr-t"),
    # autolinks
    ("Auto <https://x.com/a> link", "auto-httpsxcoma-link"),
    ("Mail <me@host.io> now", "mail-mehostio-now"),
    # comparison and generics
    ("x < y and y > z", "x--y-and-y--z"),
    ("a <3 and 4> b", "a-3-and-4-b"),
    ("C<T> and `D<T>`", "c-and-dt"),
    # code spans keep their literal text
    ("`List<T>`", "listt"),
    ("The `<div>` element", "the-div-element"),
    ("`snake_case` x", "snake_case-x"),
    ("Plain Heading `code`", "plain-heading-code"),
    ("Spaced ` code ` span", "spaced-code-span"),
    ("A ~~strike~~ word", "a-strike-word"),
    ("Añadir ñandú", "añadir-ñandú"),
]

TARGET = """\
Setext Title
============

Sub Setext
----------

## Same Name

## Same Name

<a id="explicit-id"></a>
<a name="named-anchor"></a>

## Añadir ñandú

~~~
## Fenced Fake Heading
~~~

```
## Backtick Fake Heading
```
"""
FRONTMATTER = "---\ntype: spec\n# c\ntags:\n  - a\n---\n\n# Real\n"
THEMATIC = "---\n\n## Hidden Real Heading\n\nsome prose\n\n---\n\nend\n"


class SlugTests(unittest.TestCase):
    def test_slugs(self):
        for heading, want in SLUGS:
            with self.subTest(heading=heading):
                self.assertEqual(doc_lint.github_slug(heading), want)


class AnchorTests(unittest.TestCase):
    def test_setext_repeat_ids_fences_frontmatter(self):
        a = doc_lint.heading_anchors(TARGET)
        for ok in ("setext-title", "sub-setext", "same-name", "same-name-1",
                   "explicit-id", "named-anchor"):
            self.assertIn(ok, a)
        for bad in ("fenced-fake-heading", "backtick-fake-heading"):
            self.assertNotIn(bad, a)
        self.assertIn("real", doc_lint.heading_anchors(FRONTMATTER))
        plain = "---\ntitle: Foo\n---\n# Real\n"
        self.assertNotIn("title-foo", doc_lint.heading_anchors(plain))
        self.assertIn("real", doc_lint.heading_anchors(plain))
        self.assertNotIn("type-spec", doc_lint.heading_anchors(FRONTMATTER))
        self.assertIn("hidden-real-heading", doc_lint.heading_anchors(THEMATIC))


class LinkTests(unittest.TestCase):
    def setUp(self):
        self.old = os.getcwd()
        self.tmp = tempfile.mkdtemp()
        os.chdir(self.tmp)
        for name, body in (("target.md", TARGET), ("fm.md", FRONTMATTER), ("hr.md", THEMATIC),
                           ("code.py", "x = 1\n")):
            with open(name, "w", encoding="utf-8") as fh:
                fh.write(body)

    def tearDown(self):
        os.chdir(self.old)

    def errors(self, src):
        with open("src.md", "w", encoding="utf-8") as fh:
            fh.write(src + "\n")
        files = ["fm.md", "hr.md", "src.md", "target.md"]
        texts = {f: open(f, encoding="utf-8").read() for f in files}
        return doc_lint.check_broken_links(files, texts)[0]

    def test_valid(self):
        for src in ("[a](target.md#setext-title)", "[a](target.md#sub-setext)",
                    "[a](target.md#same-name-1)", "[a](target.md#explicit-id)",
                    "[a](target.md#named-anchor)", "[a](target.md#a%C3%B1adir-%C3%B1andú)",
                    "[a](fm.md#real)", "[a](hr.md#hidden-real-heading)",
                    "[r]: target.md#sub-setext", "[^1]: just a note",
                    '<a href="target.md#sub-setext">x</a>',
                    "[a](code.py#L10)", "## Mine\n\n[a](#mine)"):
            with self.subTest(src=src):
                self.assertEqual(self.errors(src), [])

    def test_broken(self):
        for src, kind in (("[a](target.md#nope)", "BROKEN ANCHOR"),
                          ("[a](target.md#setext-nope)", "BROKEN ANCHOR"),
                          ("[a](target.md#a%C3%B1adir-nope)", "BROKEN ANCHOR"),
                          ("[a](target.md#fenced-fake-heading)", "BROKEN ANCHOR"),
                          ("[a](target.md#backtick-fake-heading)", "BROKEN ANCHOR"),
                          ("[a](fm.md#type-spec)", "BROKEN ANCHOR"),
                          ("[r]: target.md#nope", "BROKEN ANCHOR"),
                          ("[r]: missing.md", "BROKEN LINK"),
                          ('<a href="target.md#nope">x</a>', "BROKEN ANCHOR"),
                          ("[a](#not-here)", "BROKEN ANCHOR")):
            with self.subTest(src=src):
                errs = self.errors(src)
                self.assertEqual(len(errs), 1, errs)
                self.assertTrue(errs[0].startswith(kind), errs)


if __name__ == "__main__":
    unittest.main()

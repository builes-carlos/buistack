#!/usr/bin/env python3
"""Unit tests for doc_lint.py: heading to anchor, and link checking end to end.

Run from the repo root: python3 -m unittest discover -s devaing/scripts/gate -p "test_*.py"
Stdlib only. The link tests build a throwaway tree and change into it, because doc_lint
resolves links against the working directory.
"""
import contextlib
import io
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
        texts = {}
        for f in files:
            with open(f, encoding="utf-8") as fh:
                texts[f] = fh.read()
        return doc_lint.check_broken_links(files, texts)[0]

    def test_a_folder_installed_elsewhere_reads_its_links_as_installed(self):
        os.makedirs("mod/vault")
        os.makedirs("mod/docs")
        with open("map.py", "w", encoding="utf-8") as fh:
            fh.write("def installed_path(s):\n    if s == 'AGENTS.md':\n        return s\n"
                     "    return s[6:] if s.startswith('vault/') else '.framework/' + s\n")
        for name, body in (("mod/vault/map.md", "x\n"), ("mod/docs/a.md", "x\n"),
                           ("mod/AGENTS.md", "[ok](.framework/docs/a.md) [notes](map.md) "
                                             "[d](.framework/docs/) [bad](docs/a.md)\n")):
            with open(name, "w", encoding="utf-8") as fh:
                fh.write(body)
        maps = doc_lint.load_installed_maps([{"root": "mod", "map": "map.py"}])
        with open("mod/AGENTS.md", encoding="utf-8") as fh:
            texts = {"mod/AGENTS.md": fh.read()}
        found = doc_lint.check_broken_links(["mod/AGENTS.md"], texts, maps)[0]
        self.assertEqual(found, ["BROKEN LINK   mod/AGENTS.md -> docs/a.md"])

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


class SectionCitationTests(unittest.TestCase):
    README = "# Title\n\n## Keeping brainia Updated\n\n## 10. Linear Sync Report\n\n## Front Packs\n"

    def errors(self, src, extra=None):
        files = {"README.md": self.README, "src.md": src + "\n", "other.md": "## Only Here\n"}
        files.update(extra or {})
        return doc_lint.check_section_citations(sorted(files), files)

    def test_original_error_fails(self):
        # configuration.md citing the README section by its old title (bare document name)
        errs = self.errors('See the README section "Keeping COG Updated" for details.')
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("Keeping COG Updated", errs[0])
        errs = self.errors('The "Keeping COG Updated" section of `README.md` says so.')
        self.assertEqual(len(errs), 1, errs)

    def test_valid_forms(self):
        for src in ('The "Keeping brainia Updated" section of README.md covers it.',
                    'See section "Keeping brainia Updated" in README.',
                    "La sección \u201cKeeping brainia Updated\u201d de README lo explica.",
                    "Mira el apartado \u00abFront Packs\u00bb de README.md.",
                    "The `Front Packs` section of README.md.",
                    'Under a "Linear Sync Report" section of README.md.',
                    "See the \"Only Here\" section of `other.md`.",
                    'Quoted without the word is not a citation in README.md: "Nonexistent".',
                    'The "## Not A Real Heading" section of README.md describes a template.',
                    '- item one\n- The "Nope" section of README.md <!-- doc-lint: ignore-section -->'):
            with self.subTest(src=src):
                self.assertEqual(self.errors(src), [])

    def test_broken_forms(self):
        for src in ('The "Nope" section of README.md.',
                    'See section "Nope" in README.',
                    "La secci\u00f3n \u201cNope\u201d de README.md.",
                    "El apartado \u00abNope\u00bb de SETUP.",
                    "The `Nope` section of README.md.",
                    'See the "Only Here" section of `README.md`.',   # exists, but not in the named file
                    '- a\n- The "Nope" section of README.md\n- <!-- doc-lint: ignore-section -->'):
            with self.subTest(src=src):
                self.assertEqual(len(self.errors(src, {"SETUP.md": "## Setup\n"})), 1)

    def test_no_document_named_means_nothing_is_checked(self):
        for src in ('The "Nope" section.', 'See section "Nope".', 'The `Nope` section.',
                    'The "Only Here" section.', 'See the "Only Here" section of FOO.'):
            with self.subTest(src=src):
                self.assertEqual(self.errors(src), [])

    def test_fence_and_marker(self):
        self.assertEqual(self.errors('```\nThe "Nope" section of README.md.\n```'), [])
        self.assertEqual(self.errors('The "Nope" section of README.md <!-- doc-lint: ignore-section -->.'), [])
        # the marker covers its own sentence only
        self.assertEqual(len(self.errors('Ok <!-- doc-lint: ignore-section -->. The "Nope" section of README.md.')), 1)


class SectionPhrasingTests(unittest.TestCase):
    """Every phrasing must flag an unknown X and accept a real heading."""
    README = "# Title\n\n## Front Packs\n\n## Keeping brainia Updated\n"
    PHRASES = [
        '"{x}" section', '"{x}" sections', '"{x}" **section**', '**"{x}"** section',
        'section "{x}"', 'section 3 "{x}"', 'sección de "{x}"', 'la secci\u00f3n "{x}"',
        'el apartado "{x}"', '"{x}" heading', 'the section called "{x}"',
        'la secci\u00f3n llamada "{x}"', 'el apartado llamado "{x}"', "'{x}' section",
        "\u2018{x}\u2019 section", "\u201c{x}\u201d section", "\u00ab{x}\u00bb secci\u00f3n",
        "`{x}` section", '"Front Packs" and "{x}" sections', '"{x}", "Front Packs" and "Keeping brainia Updated" sections',
    ]

    def errors(self, src):
        files = {"README.md": self.README, "src.md": src + "\n"}
        return doc_lint.check_section_citations(sorted(files), files)

    def test_unknown_is_flagged(self):
        for ph in self.PHRASES:
            with self.subTest(phrase=ph):
                self.assertEqual(len(self.errors("See the " + ph.format(x="Nope") + " of README.md.")), 1)

    def test_real_heading_is_accepted(self):
        for ph in self.PHRASES:
            with self.subTest(phrase=ph):
                self.assertEqual(self.errors("See the " + ph.format(x="Front Packs") + " of README.md."), [])

    def test_document_not_bound_to_the_citation_is_not_checked(self):
        # the document is named for another reason: nothing here is a citation of it
        for src in ('Open README.md and click the "Settings" section in the app.',
                    'The "Inbox" section is private; see README.md for why.',
                    'In CHANGELOG.md each release has a "Fixed" section.',
                    'Copy README.md; in this section "we" explain.',
                    'Ver README.md: la sección "Ajustes" de la app aparece al abrir.',
                    'Compare README.md with the "Settings" section of the UI.'):
            files = {"README.md": self.README, "CHANGELOG.md": "# C\n", "src.md": src + "\n"}
            with self.subTest(src=src):
                self.assertEqual(doc_lint.check_section_citations(sorted(files), files), [])

    def test_each_bound_shape_is_checked(self):
        shapes = ['README.md section "{x}"', "README.md's \"{x}\" section", 'README section "{x}"',
                  'the "{x}" section of README.md', 'the "{x}" section in README',
                  'section "{x}" of README.md', 'section "{x}" in README',
                  'la secci\u00f3n "{x}" de README.md', 'el apartado "{x}" del README',
                  'la secci\u00f3n "{x}" en README.md']
        for sh in shapes:
            with self.subTest(shape=sh):
                self.assertEqual(len(self.errors("See " + sh.format(x="Nope") + ".")), 1)
                self.assertEqual(self.errors("See " + sh.format(x="Front Packs") + "."), [])

    def test_the_document_is_printed_once(self):
        errs = self.errors('See the "Nope" section of README.md and README, and `README.md`.')
        self.assertEqual(len(errs), 1, errs)
        self.assertEqual(errs[0].count("README.md"), 1, errs)

    def test_bare_name_must_be_all_caps_and_three_characters(self):
        files = {"readme.md": "## Front Packs\n", "UI.md": "## Front Packs\n",
                 "src.md": ""}
        for doc in ("readme", "UI"):
            files["src.md"] = f'See the "Nope" section of {doc}.\n'
            with self.subTest(doc=doc):
                self.assertEqual(doc_lint.check_section_citations(sorted(files), files), [])
        files["src.md"] = 'See the "Nope" section of USE.\n'
        files["USE.md"] = "## Front Packs\n"
        self.assertEqual(len(doc_lint.check_section_citations(sorted(files), files)), 1)

    def test_bare_name_used_as_a_word_is_not_a_document(self):
        files = {"README.md": self.README, "SETUP.md": "# S\n", "CLAUDE.md": "# C\n",
                 "SOURCES.md": "# S\n", "src.md": ""}
        for src in ('Open the "Settings" section of the SETUP wizard.',
                    'Read the "Run" section of the CLAUDE file for hints.',
                    'The "Nope" section in the SOURCES list is long.',
                    'In the "Run" section of the CLI, README.md is read.',
                    'La sección "Ajustes" del README.md-like panel.',
                    'The "Nope" section of README.md-like panels.'):
            files["src.md"] = src + "\n"
            with self.subTest(src=src):
                self.assertEqual(doc_lint.check_section_citations(sorted(files), files), [])

    def test_bare_name_ending_the_noun_phrase_is_a_document(self):
        files = {"README.md": self.README, "SETUP.md": "# S\n", "src.md": ""}
        for src in ('See the "Nope" section of SETUP.', 'See the "Nope" section of SETUP, then stop.',
                    '(See the "Nope" section of SETUP)', 'See SETUP section "Nope" now.',
                    'See the "Nope" section of README and SETUP.md.'):
            files["src.md"] = src + "\n"
            with self.subTest(src=src):
                self.assertEqual(len(doc_lint.check_section_citations(sorted(files), files)), 1)

    def test_path_with_a_further_extension_is_not_a_document(self):
        files = {"README.md": self.README, "src.md": ""}
        for src in ('The "Run" section of docs/x.md.bak.', 'In "Run" section of a.md.bak.',
                    'The "Run" section of ./notes.md.old.'):
            files["src.md"] = src + "\n"
            with self.subTest(src=src):
                self.assertEqual(doc_lint.check_section_citations(sorted(files), files), [])
        files["src.md"] = 'The "Run" section of README.md.\n'   # sentence-final period: a document
        self.assertEqual(len(doc_lint.check_section_citations(sorted(files), files)), 1)

    def test_bare_name_at_the_very_end_of_the_text(self):
        files = {"README.md": self.README, "src.md": 'See the "Nope" section of README'}
        self.assertEqual(len(doc_lint.check_section_citations(sorted(files), files)), 1)
        files["src.md"] = 'The "Settings" section of the README.\n'  # flagged by design
        self.assertEqual(len(doc_lint.check_section_citations(sorted(files), files)), 1)


        files = {"README.md": self.README, "src.md": 'In the "Nope" section of the CLI, README.md is read.\n'}
        self.assertEqual(doc_lint.check_section_citations(sorted(files), files), [])

    def test_quoted_urls_and_file_names_are_not_section_names(self):
        for src in ('See section "www.example.com/x" of README.md.',      # NOT_A_SECTION_RE
                    'See section "config.json" of README.md.',            # FILENAME_RE
                    'See section "https://x.io/a" of README.md.'):
            with self.subTest(src=src):
                self.assertEqual(self.errors(src), [])
        # text quoted inside a URL is not a cited name (URL_RE)
        self.assertEqual(self.errors('Visit https://e.com/?q="Nope" section of README.md.'), [])
        # a URL ending in .md is not a named document (URL_RE)
        self.assertEqual(self.errors('The "Nope" section of https://example.com/guide/nowhere.md.'), [])

    def test_duplicates_are_reported_once(self):
        errs = self.errors('See section "Nope" of README.md, i.e. the "Nope" section of README.md.')
        self.assertEqual(len(errs), 1, errs)
        errs = self.errors('The "Aa" section of nowhere.md, and the "Bb" section of nowhere.md.')
        self.assertEqual(len(errs), 1, errs)

    def test_possessive_article_and_case(self):
        for sh in ('README.md\'s "{x}" section', 'README\u2019s "{x}" section',
                   "README's section \"{x}\"", 'section "{x}" of the README.md',
                   'SECTION "{x}" OF README.md', 'LA SECCI\u00d3N "{x}" DE README.md',
                   'el apartado "{x}" en el README'):
            with self.subTest(shape=sh):
                self.assertEqual(len(self.errors("See " + sh.format(x="Nope") + ".")), 1)
                self.assertEqual(self.errors("See " + sh.format(x="Front Packs") + "."), [])

    def test_ordinary_prose_without_a_document(self):
        # no markdown document named: nothing is checked, whatever the quoted word is
        for src in ('In this section "we" show it.', 'Opens the "Settings" section in the app.',
                    'En la sección "Ajustes" de la app.', 'Each section "title" is a link.',
                    'The user\'s "Inbox" section is private.', 'see the "Q&A" section',
                    'La sección «Cómo retomar» está en el doc.', 'The "Nope" section.'):
            files = {"README.md": self.README, "src.md": src + "\n"}
            with self.subTest(src=src):
                self.assertEqual(doc_lint.check_section_citations(sorted(files), files), [])

    def test_ordinary_prose_is_not_a_citation(self):
        for src in ('It is part of "the whole" now.', 'In the heading "level" of the doc.',
                    'The part "of" it.', 'Ver "https://x.io/a" section.',
                    'See "www.example.com/x" section.', 'The `part` "of" the heading "level".',
                    'A heading "H" and a part "P" are words.', 'The "whole" part of it.'):
            with self.subTest(src=src):
                self.assertEqual(self.errors(src), [])

    def test_apostrophes_are_not_quotes(self):
        self.assertEqual(self.errors("The user's section and the host's part are fine."), [])
        # the lookbehind: `dogs' tails and the cats' section` is not a quoted name
        self.assertEqual(self.errors("the dogs' tails and the cats' section."), [])
        self.assertEqual(self.errors("It isn't the 'Front Packs' section, don't worry."), [])


class SectionFileTests(unittest.TestCase):
    def setUp(self):
        self.old = os.getcwd()
        self.tmp = tempfile.mkdtemp()
        os.chdir(self.tmp)
        os.makedirs("docs")
        os.makedirs("hidden")
        with open("hidden/outside.md", "w", encoding="utf-8") as fh:
            fh.write("# Out\n\n## Outside Heading\n")
        with open("docs/a.md", "w", encoding="utf-8") as fh:
            fh.write("# A\n")

    def tearDown(self):
        os.chdir(self.old)

    def errors(self, src):
        files = {"docs/a.md": "# A\n", "src.md": src + "\n"}
        return doc_lint.check_section_citations(sorted(files), files)

    def test_named_file_outside_the_scan_is_read(self):
        self.assertEqual(self.errors('The "Outside Heading" section of `hidden/outside.md`.'), [])
        errs = self.errors('The "Nope" section of `hidden/outside.md`.')
        self.assertEqual(len(errs), 1, errs)

    def test_named_file_relative_to_the_citing_file(self):
        with open("docs/b.md", "w", encoding="utf-8") as fh:
            fh.write("## Local Heading\n")
        files = {"docs/a.md": 'The "Local Heading" section of `b.md`.\n', "docs/b.md": "## Local Heading\n"}
        self.assertEqual(doc_lint.check_section_citations(sorted(files), files), [])

    def test_missing_named_file_is_reported(self):
        errs = self.errors('The "Anything" section of `nowhere.md`.')
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("does not exist", errs[0])

    def test_non_markdown_file_means_config_section(self):
        for name in ("settings.json", "pyproject.toml", "ci.yml", "ci.yaml", "setup.ini", "x.cfg"):
            with self.subTest(name=name):
                self.assertEqual(self.errors(f'The "tool" section of `{name}`.'), [])
        self.assertEqual(len(self.errors('The "Nope" section of `docs/a.md`.')), 1)


class SectionMutantTests(unittest.TestCase):
    """Cases that pin behaviour a mutation of doc_lint.py would otherwise leave green."""

    def check(self, files):
        return doc_lint.check_section_citations(sorted(files), files)

    def test_url_naming_a_file_does_not_count_as_a_named_file(self):
        errs = self.check({"README.md": "## Front Packs\n",
                           "src.md": 'The "Front Packs" section, as at https://example.com/guide/nowhere.md.\n'})
        self.assertEqual(errs, [])

    def test_named_file_found_by_basename_when_the_path_differs(self):
        files = {"docs/b.md": "## Deep Heading\n",
                 "src.md": 'The "Deep Heading" section of `elsewhere/b.md`.\n'}
        self.assertEqual(self.check(files), [])

    def test_any_one_of_several_named_files_is_enough(self):
        for first, second in (("a.md", "b.md"), ("b.md", "a.md")):
            with self.subTest(order=(first, second)):
                files = {"a.md": "## In A\n", "b.md": "## In B\n",
                         "src.md": f'The "In A" section of `{first}` and `{second}`.\n'}
                self.assertEqual(self.check(files), [])
                files["src.md"] = f'The "In B" section of `{first}` and `{second}`.\n'
                self.assertEqual(self.check(files), [])
                files["src.md"] = f'The "In C" section of `{first}` and `{second}`.\n'
                self.assertEqual(len(self.check(files)), 1)


class EntryPointTests(unittest.TestCase):
    """The gate runs main(), so the check must be wired into it."""

    def run_main(self, src):
        old = os.getcwd()
        tmp = tempfile.mkdtemp()
        os.chdir(tmp)
        try:
            with open("README.md", "w", encoding="utf-8") as fh:
                fh.write("# T\n\n## Real Section\n\n" + src + "\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = doc_lint.main()
            return rc, out.getvalue()
        finally:
            os.chdir(old)

    def test_broken_citation_fails_the_linter(self):
        rc, out = self.run_main('See the "Missing Heading" section of README.md.')
        self.assertEqual(rc, 1, out)
        self.assertIn("BROKEN SECTION", out)

    def test_clean_tree_passes(self):
        rc, out = self.run_main('See the "Real Section" section of README.md.')
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()

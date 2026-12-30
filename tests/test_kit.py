"""End-to-end tests on a throwaway copy of the kit:  python tests/test_kit.py"""
import json, os, re, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = {k: v for k, v in os.environ.items() if k not in ("KIT_CROPS", "CLAUDE_CODE_REMOTE")}
ENV.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")


class Kit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.k = os.path.join(self.tmp, "my family kit")          # a space, as on many real computers
        shutil.copytree(HERE, self.k, ignore=shutil.ignore_patterns(".git", ".work", "__pycache__"))
        for d in ("people", "research", "readings", "evidence", "log", "intake"):
            shutil.rmtree(os.path.join(self.k, d), ignore_errors=True)
            os.makedirs(os.path.join(self.k, d))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, rel, text):
        p = os.path.join(self.k, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def run_script(self, name, *a):
        return subprocess.run([sys.executable, os.path.join(self.k, "scripts", name + ".py"), *map(str, a)],
                              cwd=self.k, env=ENV, capture_output=True, text=True, encoding="utf-8")

    def hook(self, name, **event):
        """Run a hook exactly as .claude/settings.json does."""
        with open(os.path.join(self.k, ".claude", "settings.json"), encoding="utf-8") as f:
            settings = json.load(f)
        cmds = {h["command"] for g in settings["hooks"].values() for x in g for h in x["hooks"]}
        cmd = next(c for c in cmds if c.endswith(" " + name))
        event.setdefault("cwd", self.k)
        return subprocess.run(["sh", "-c", cmd], input=json.dumps(event), cwd=self.k, capture_output=True, text=True,
                              encoding="utf-8", env={**ENV, "CLAUDE_PROJECT_DIR": self.k})

    def write(self, rel, text, tool="Write"):
        ti = {"file_path": os.path.join(self.k, rel)}
        ti.update({"content": text} if tool == "Write" else {"old_string": text[0], "new_string": text[1]})
        return self.hook("before_write", tool_name=tool, tool_input=ti)

    def shell(self, cmd):
        return self.hook("before_write", tool_name="Bash", tool_input={"command": cmd})

    def person(self, i, **fm):
        fm = {"type": "person", "name": i, **fm}
        body = fm.pop("body", "\n## Narrative\n\n## Research\n\n## Evidence\n\n## Open questions\n")
        return self.put("people/%s.md" % i, "---\n" + "".join("%s: %s\n" % x for x in fm.items()) + "---\n" + body)

    # ---- the failure this kit exists to avoid
    def test_missing_script_or_python_never_blocks(self):
        os.remove(os.path.join(self.k, "scripts", "hooks", "on_prompt.py"))
        r = self.hook("on_prompt", prompt="census")
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        sh = shutil.which("sh")
        d = os.path.join(self.tmp, "bin"); os.makedirs(d)
        os.symlink(shutil.which("dirname"), os.path.join(d, "dirname"))
        r = subprocess.run([sh, os.path.join(self.k, "scripts/hooks/run.sh"), "session_start"], input="{}", env={"PATH": d},
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("Python 3.9", r.stdout)

    def test_no_absolute_paths(self):
        for dp, dn, fn in os.walk(self.k):
            for f in fn:
                if f.endswith((".py", ".json", ".sh", ".md")) and f != "test_kit.py":
                    with open(os.path.join(dp, f), encoding="utf-8") as fh:
                        t = fh.read()
                    self.assertIsNone(re.search(r"\b[A-Z]:\\+\w|/home/\w|/Users/\w", t), f)

    def test_bad_config_and_bad_event_do_not_block(self):
        self.put("kit.config.json", "{ not json")
        self.assertEqual(self.hook("on_prompt", prompt="hello").returncode, 0)
        cmd = 'sh "$CLAUDE_PROJECT_DIR/scripts/hooks/run.sh" before_write'
        r = subprocess.run(["sh", "-c", cmd], input="nonsense", capture_output=True, text=True, env={**ENV, "CLAUDE_PROJECT_DIR": self.k})
        self.assertEqual(r.returncode, 0)

    # ---- hooks
    def test_checklist(self):
        self.assertEqual(self.hook("on_prompt", prompt="fix the css", session_id="a").stdout, "")
        self.assertIn("1. Read the whole record", self.hook("on_prompt", prompt="Here is a census scan", session_id="a").stdout)
        self.assertNotIn("1. Read", self.hook("on_prompt", prompt="another census", session_id="a").stdout)
        self.put("kit.config.json", json.dumps({"keywords": ["Zzyzx"]}))
        self.assertIn("1. Read", self.hook("on_prompt", prompt="anything on zzyzx?", session_id="b").stdout)
        self.put("kit.config.json", json.dumps({"hooks": {"intake_checklist": False}}))
        self.assertEqual(self.hook("on_prompt", prompt="census", session_id="c").stdout, "")

    def test_unread_scan_is_blocked(self):
        note = "text [scan REEL-1/2](https://example.org)"
        r = self.write("research/2026/01/02/note.md", note)
        self.assertEqual(r.returncode, 2)
        self.assertIn("REEL-1/2 - never read", r.stderr)
        self.assertEqual(self.write("research/2026/01/02/note.md", note.replace("[scan", "[unread")).returncode, 0)
        self.assertEqual(self.write("research/2026/01/02/_working/REEL-1.md", note).returncode, 0)
        self.assertEqual(self.write("README2.md", note).returncode, 0)
        self.person("a")
        self.assertEqual(self.write("people/a.md", ["x", note], "Edit").returncode, 2)
        self.assertEqual(self.shell("echo '%s' >> people/a.md" % note).returncode, 2)
        self.assertEqual(self.shell("cat >> people/a.md <<'EOF'\n%s\nEOF" % note).returncode, 2)
        self.assertEqual(self.shell("grep -c '%s' people/a.md" % "[scan REEL-1/2]").returncode, 0)

    def test_notes_are_not_overwritten(self):
        self.put("log/2026/01/2026-01-02.md", "- a: one\n")
        self.person("a")
        self.assertEqual(self.write("people/a.md", "new").returncode, 2)
        for cmd in ("echo x > people/a.md", 'echo x > "people/a.md"', "cd people && echo x > a.md", "echo x | tee people/a.md",
                    "Set-Content -Path people/a.md x", "echo x >log/2026/01/2026-01-02.md"):
            self.assertEqual(self.shell(cmd).returncode, 2, cmd)
        for cmd in ("echo x >> log/2026/01/2026-01-02.md", "cat people/a.md 2>/dev/null", "cat people/a.md > .work/x.txt",
                    "echo x | tee -a log/2026/01/2026-01-02.md", "python scripts/profile_lint.py 2>&1 | head"):
            self.assertEqual(self.shell(cmd).returncode, 0, cmd)
        self.assertEqual(self.write("log/2026/01/2026-01-02.md", ["- a: one", "- b: two"], "Edit").returncode, 2)
        self.assertEqual(self.write("log/2026/01/2026-01-02.md", ["- a: one", "- a: one\n- b: two"], "Edit").returncode, 0)

    def test_new_person_asks(self):
        r = self.write("people/new-1850.md", "---\ntype: person\n---\n")
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertEqual(self.shell("echo x > people/new-1850.md").returncode, 2)

    def test_after_write(self):
        self.person("mum", born="1850", died="1860")
        self.person("kid", born="1870", mother="mum")
        r = self.hook("after_write", tool_name="Write", tool_input={"file_path": os.path.join(self.k, "people/kid.md")})
        self.assertIn("P-5", r.stdout)
        self.put("people/odd.md", "no frontmatter")
        r = self.hook("after_write", tool_name="Write", tool_input={"file_path": os.path.join(self.k, "people/odd.md")})
        self.assertIn("type: person", r.stdout)

    def test_after_shell(self):
        self.assertIn("5k", self.hook("after_shell", tool_input={"command": "x"}, tool_response={"stdout": "a" * 5000}).stdout)
        self.assertEqual(self.hook("after_shell", tool_input={"command": "x"}, tool_response={"stdout": "a"}).stdout, "")

    def test_stop(self):
        ask = "Found two records.\n\nShall I continue with the next register?"
        self.assertEqual(json.loads(self.hook("on_stop", last_assistant_message=ask).stdout)["decision"], "block")
        self.assertEqual(self.hook("on_stop", last_assistant_message=ask, stop_hook_active=True).stdout, "")
        for ok in ("All done.", "Shall I create a profile for Karl?", "Please sign in to the site. Shall I continue after that?"):
            self.assertEqual(self.hook("on_stop", last_assistant_message=ok).stdout, "", ok)
        self.put("log/queues/q.md", "---\ntype: queue\nclosed: 2026-01-02\n---\n")
        self.put("log/queues/open.md", "---\ntype: queue\nclosed:\n---\n")
        self.hook("on_stop")
        self.assertEqual(sorted(os.listdir(os.path.join(self.k, "log/queues"))), ["done", "open.md"])

    def test_compaction(self):
        self.put("research/2026/01/02/_working/U.md", "x\nNext: frame 9\n")
        self.assertIn("Next: frame 9", self.hook("session_start", source="compact").stdout)
        self.assertNotIn("compacted", self.hook("session_start", source="startup").stdout)

    # ---- checkers
    def test_example_is_clean(self):
        shutil.copy(os.path.join(self.k, "templates/example-person.md"), os.path.join(self.k, "people/anna-example-1850.md"))
        self.person("josef-example-1821"); self.person("maria-sample-1825")
        m = "![m](../evidence/1874-marriage-muster-example.jpg)\n*1874 (offline)*\n"
        self.person("karl-muster-1848", spouses="[anna-example-1850]", body="\n## Narrative\n\n## Research\n\n## Evidence\n\n%s\n## Open questions\n" % m)
        for f in ("1850-birth-anna-example.jpg", "1874-marriage-muster-example.jpg"):
            self.put("evidence/" + f, "x")
        r = self.run_script("profile_lint")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_lint_finds_breaches(self):
        self.person("b", spouses="[c]", father="ghost", born="soon", body="""
## Narrative

In 1890 he was listed as a tailor, reportedly.[^a] He signed the act.

In 1870 he moved.[^gone] See [index](https://x.org).

[^a]: one
[^b]: two

## Research

- OCR text

## Evidence

![m](../evidence/1874-marriage.jpg)

## Open questions
""")
        self.person("c")
        out = self.run_script("profile_lint", "b").stdout
        for rule in "P-2 P-3 N-1 N-2 N-3 N-4 N-5 N-6 N-8 E-1 E-4".split():
            self.assertIn("[%s]" % rule, out)
        self.assertIn("one-sided", out)
        self.assertIn("never cited", out)

    def test_graph_and_dates(self):
        self.person("g", born="1800"); self.person("p", born="1830", father="g")
        self.person("s", born="1835", father="g"); self.person("k", born="1860-02-03", father="p")
        r = self.run_script("people_graph", "p")
        self.assertRegex(r.stdout, r"Father +g[\s\S]*Sibling +s[\s\S]*Child +k")
        self.assertIn("0 conflicts", self.run_script("vital_conflicts").stdout)
        self.person("bad", born="1810", father="g", died="1790")
        r = self.run_script("vital_conflicts", "--queue")
        self.assertIn("appended", r.stdout, r.stderr)
        self.assertIn("0 not yet queued", self.run_script("vital_conflicts").stdout)
        r = self.run_script("weak_links", "--home", "k")
        self.assertRegex(r.stdout, r"\d relatives rest on +k -> p", r.stderr)

    def test_search_log_and_sequence(self):
        a = ["add", "--subject", "x", "--sought", "birth", "--source", "s", "--collection", "c", "--query", "Kowalski", "--coverage", "complete"]
        self.assertNotEqual(self.run_script("search_log", *a, "--read", "3/9", "--verdict", "absent").returncode, 0)
        self.assertEqual(self.run_script("search_log", *a, "--read", "9/9", "--verdict", "absent").returncode, 0)
        self.assertIn("Kowalski", self.run_script("search_log", "find", "Kowalsky").stdout)
        self.assertEqual(self.run_script("sequence_check", "17=1820-02-20", "18=1820-02-22").returncode, 0)
        self.assertEqual(self.run_script("sequence_check", "17=1820-02-20", "18=1820-10-22", "19=1820-02-23").returncode, 1)

    # ---- the whole reading path, on a drawn page
    def test_reading_a_scan(self):
        from PIL import Image, ImageDraw, ImageFont
        im = Image.new("RGB", (1400, 700), "white"); d = ImageDraw.Draw(im)
        try:
            font = ImageFont.load_default(size=30)
        except TypeError:
            self.skipTest("this Pillow is too old to draw the test page")
        lines = ["Act 12. Sampletown, 4 March 1850.", "Appeared Josef Example, weaver, aged 29,", "and declared a daughter named Anna."]
        for n, t in enumerate(lines):
            d.text((100, 120 + 60 * n), t, fill="black", font=font)
        im.save(os.path.join(self.k, "intake", "page.jpg"), quality=95)
        U = ["--unit", "SA-35.1850", "--frame", "7"]
        self.assertIn("--box", self.run_script("probe", "page.jpg").stdout)
        r = self.run_script("sweep", *U, "--act", "12", "--src", "page.jpg", "--box", 80, 110, 800, 290, "--out", "o",
                            "--mode", "particulars", "--lines-per-image", 1, "--allow-gaps")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("3 images", r.stdout)
        self.assertTrue(os.path.exists(os.path.join(self.k, ".work/crops/o_L01.jpg")))
        note = "[scan SA-35.1850/7](https://example.org)"
        self.assertIn("3 line(s) unread", self.write("research/n.md", note).stderr)
        tsv = self.put(".work/r.tsv", "o_L01\tact\tAct 12 Sampletown 4 March 1850\no_L02\tfather\tJosef Example weaver 29\no_L03\tchild\tdaughter Anna\n")
        r = self.run_script("zoom_crop", "readmany", *U, "--file", tsv)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("still need >=8x", self.write("research/n.md", note).stderr)
        rows = []
        for n, (cls, toks) in enumerate((("place", "Act;12;Sampletown;4;March;1850"), ("name", "Josef;Example;weaver;29"), ("name", "daughter;Anna"))):
            y = 118 + 60 * n
            r = self.run_script("zoom_crop", "span", *U, "--src", "page.jpg", "--box", 95, y, 700, y + 40, "--out", "z%d" % n)
            self.assertEqual(r.returncode, 0, r.stderr)
            rows.append("z%d\t%s\t%s\tclear roman letters" % (n, cls, toks))
        r = self.run_script("zoom_crop", "read5many", *U, "--file", self.put(".work/z.tsv", "\n".join(rows)))
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_script("coverage", *U)
        self.assertIn("COMPLETE", r.stdout); self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.write("research/n.md", note).returncode, 0)
        # a figure is a value: it must be read again on the next frame, a name need not be
        self.person("p1", body="\n## Narrative\n\nText.[^a]\n\n[^a]: %s\n\n## Research\n\n## Evidence\n\n## Open questions\n" % note)
        self.assertIn("none of its", self.run_script("fold_check").stdout)
        self.assertIn("SA-35.1850/7", self.hook("on_stop", last_assistant_message="Done.").stdout)
        self.person("p1", body="\n## Narrative\n\nBorn at Sampletown.[^a]\n\n[^a]: %s\n" % note)
        self.assertIn("0 scan(s)", self.run_script("fold_check").stdout)
        r = self.run_script("zoom_crop", "supersede", *U, "--crop", "o_L03", "--reason", "the child's name was misread on the first pass here")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.run_script("coverage", *U).returncode, 1)
        # reading the line again puts it right, however soon after
        tsv = self.put(".work/r2.tsv", "o_L03\tchild\tdaughter Anna\n")
        self.assertEqual(self.run_script("zoom_crop", "readmany", *U, "--file", tsv).returncode, 0)
        self.assertEqual(self.run_script("coverage", *U).returncode, 0)
        # the other tools at least run
        self.assertEqual(self.run_script("recrop", *U, "--only", "o_L01").returncode, 0)
        self.assertEqual(self.run_script("gridsweep", "--unit", "T-1", "--frame", "1", "--act", "page", "--src", "page.jpg", "--x", 80, 500,
                                         "--y0", 115, "--pitch", 60, "--n", 3, "--out", "g").returncode, 0)
        self.assertEqual(self.run_script("spanline", *U, "--src", "page.jpg", "--out", "s", "--line", "L1", "--band", 118, 158, "--x", 95, 700).returncode, 0)
        self.assertEqual(self.run_script("zoom_multi", *U, "--src", "page.jpg", "--out", "m", "--box", 95, 118, 250, 158).returncode, 0)
        self.assertEqual(self.run_script("gloss_seed", "--unit", "SA-35.1850", "--list").returncode, 0)
        self.assertEqual(self.run_script("scan_view", "page", "intake/page.jpg").returncode, 0)
        self.assertEqual(self.run_script("contact_sheet", "--dir", "intake").returncode, 0)
        self.assertNotEqual(self.run_script("sweep", "--unit", "../x", "--frame", "1", "--act", "1", "--src", "page.jpg", "--box", 80, 110, 800, 290, "--out", "q").returncode, 0)


if __name__ == "__main__":
    unittest.main()

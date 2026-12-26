import unittest

from check import boundary, check_ci, digest, doc_errors, runtime_errors, source_errors


class PolicyTests(unittest.TestCase):
    def test_comments_are_syntax(self):
        for lang, sample in [
            ("javascript", "const s = 'https://a'; // text"),
            ("tsx", "const a = <div>{/* text */}</div>"),
            ("html", "<script>/* text */</script><style>body{}</style>"),
            ("html", "<style>/* text */</style>"),
            ("python", 'def f():\n    "text"\n    return 1'),
            ("bash", "echo '# inside' # outside"),
            ("yaml", "key: value # text"),
        ]:
            with self.subTest(lang=lang):
                self.assertEqual(len(list(source_errors(sample.encode(), lang, []))), 1)
        for lang, sample in [
            ("javascript", b"const u = 'https://x/#z'; const r = /[/][/]/"),
            ("bash", b"#!/bin/sh\necho '# value'"),
            ("css", b"body { color: #fff; }"),
        ]:
            self.assertEqual(list(source_errors(sample, lang, [])), [])

    def test_directives_are_not_a_blanket_exception(self):
        line = b"// biome-ignore lint/a/b: example"
        allowed = [digest(line)]
        self.assertFalse(list(source_errors(line, "javascript", allowed)))
        for changed in (b"", line + b"x", line + b"\n" + line):
            self.assertTrue(list(source_errors(changed, "javascript", allowed)))

    def test_documentation_does_not_copy_configuration(self):
        self.assertFalse(list(doc_errors("Keep user data recoverable.")))
        for line in ("npm run build", "127.0.0.1", "PORT=123", "~~~sh", "2,000 prompts"):
            self.assertTrue(list(doc_errors(line)))

    def test_boundaries_reject_hidden_adapters(self):
        self.assertEqual(boundary(b"import type { X } from './d'", "typescript", r"\./d"), ["./d"])
        for data in (b"require('http')", b"export * from 'ui'", b"import(p)", b"fetch(url)", b"window.fetch(url)"):
            with self.assertRaises(ValueError):
                boundary(data, "javascript", r"\./d")
        with self.assertRaises(ValueError):
            boundary(b"import os, requests", "python", "os")

    def test_development_tools_do_not_authorise_runtime_packages(self):
        package = {"devDependencies": {"testing": "1"}}
        self.assertFalse(list(runtime_errors(package, [])))
        for group in ("dependencies", "peerDependencies", "optionalDependencies"):
            self.assertTrue(list(runtime_errors({**package, group: {"testing": "1"}}, [])))
            self.assertFalse(list(runtime_errors({group: {"reviewed": "1"}}, ["reviewed"])))

    def test_markup_and_embedded_styles(self):
        for text in (b"<svg><!-- example --></svg>", b"<style>/* test */</style>"):
            self.assertTrue(list(source_errors(text, "html", [])))

    def test_workflow_cannot_silently_skip_maintenance(self):
        events = {"push": None, "pull_request": None, "workflow_dispatch": None,
                  "schedule": [{"cron": "0 1 1 * *"}]}
        step = {"run": "python -B maintenance/check.py"}
        job = {"steps": [step]}
        workflow = {"on": events, "jobs": {"verify": job}}
        self.assertFalse(list(check_ci(workflow)))
        for item, field, value in [
            (events, "push", {"paths-ignore": ["*.md"]}),
            (step, "continue-on-error", True),
            (step, "run", "echo skipped"),
            (job, "if", "false"),
        ]:
            saved = item.copy()
            item[field] = value
            self.assertTrue(list(check_ci(workflow)))
            item.clear()
            item.update(saved)

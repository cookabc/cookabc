import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

from syntax import comments, language, parser, walk

ROOT = Path(__file__).resolve().parents[1]
DOC_FACTS = re.compile(
    r"^\s*(?:\x60{3}|~~~|---\s*$)|\x60[^\x60]+\x60|(?:\d{1,3}\.){3}\d{1,3}"
    r"|\b(?:npm|pnpm|yarn|pip|npx|uv) (?:run|ci|install|test|exec|add|build|start)\b"
    r"|\b[A-Z][A-Z0-9_]+=\S|(?:^|\s)/(?:api|opt|etc|var|Users|home)/"
    r"|\b(?:src|lib|tools|scripts|ops)/[\w./-]+\.(?:js|ts|py|sh|tsx|mjs)\b"
    r"|\b\d+(?:,\d+)*\s*(?:prompts|confusion pairs|course entries|道题|组易混词对)"
)


def git(*args):
    return subprocess.check_output(["git", *args]).decode().rstrip("\0").split("\0")


def sources(base):
    new = git("ls-files", "--others", "--exclude-standard", "-z")
    if base:
        tracked = git("diff", "--no-renames", "--name-only", "--diff-filter=ACMT", "-z", base, "--")
    else:
        tracked = git("ls-files", "-z")
    return sorted(p for p in set(new + tracked) if p and Path(p).is_file())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def doc_errors(source):
    for i, line in enumerate(source.splitlines(), 1):
        prose = re.sub(r"\]\([^)]+\)", "]", line)
        if DOC_FACTS.search(prose):
            yield f"{i}: move implementation facts into executable sources"
        for dest in re.findall(r"\]\(([^ )#]+)", line):
            if "://" not in dest and not dest.startswith(("mailto:", "tel:")):
                yield i, dest


def source_errors(data, lang, exemptions):
    remaining = list(exemptions)
    for start, end in comments(data, lang):
        key = digest(data[start:end])
        if key in remaining:
            remaining.remove(key)
        else:
            yield f"{data.count(bytes([10]), 0, start) + 1}: unexpected comment or directive"
    if remaining:
        yield "retire obsolete directive exceptions"


def dependencies(data, lang):
    if lang == "python":
        for node in ast.walk(ast.parse(data)):
            if isinstance(node, ast.Import):
                yield from (alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                yield "." * node.level + (node.module or "")
        return
    tree = parser(lang).parse(data)
    if tree.root_node.has_error:
        raise ValueError("cannot parse protected source")
    for node in walk(tree.root_node):
        value = None
        if node.type in ("import_statement", "export_statement"):
            value = node.child_by_field_name("source")
        elif node.type == "call_expression":
            fn = node.child_by_field_name("function")
            if fn.text in (b"require", b"import"):
                value = node.child_by_field_name("arguments").named_child(0)
                if not value or value.type != "string":
                    raise ValueError("nonliteral dependency")
        if value:
            yield value.text[1:-1].decode()


def boundary(data, lang, allowed):
    edges = sorted(set(dependencies(data, lang)))
    for edge in edges:
        if not re.fullmatch(allowed, edge):
            raise ValueError(f"dependency outside boundary: {edge}")
    if lang != "python":
        for node in walk(parser(lang).parse(data).root_node):
            if node.type in ("identifier", "property_identifier") and node.text in (
                b"document", b"fetch", b"XMLHttpRequest", b"localStorage", b"sessionStorage", b"WebSocket"
            ):
                raise ValueError(f"side effect in core: {node.text.decode()}")
    return edges


def check_ci(workflow):
    events = workflow.get("on", workflow.get(True))
    if not {"pull_request", "push", "schedule", "workflow_dispatch"} <= events.keys():
        yield "missing continuous or scheduled validation"
    if not events.get("schedule") or not events["schedule"][0].get("cron"):
        yield "missing scheduled rebuild"
    for event in ("pull_request", "push"):
        trigger = events.get(event) or {}
        if "paths" in trigger or "paths-ignore" in trigger:
            yield "maintenance must cover documentation changes"
    for job in workflow["jobs"].values():
        for step in job.get("steps", []):
            if step.get("run") == "python -B maintenance/check.py":
                if job.get("if", "always()") != "always()" or "if" in step or any(
                    "continue-on-error" in item for item in (step, job)
                ):
                    yield "maintenance gate may be skipped"
                return
    yield "no maintenance gate"


def runtime_errors(package, approved):
    for group in ("dependencies", "optionalDependencies", "peerDependencies"):
        for dep in set(package.get(group, {})) - set(approved):
            yield f"{dep}: unreviewed runtime dependency"


def audit(policy):
    errors = []
    package = json.loads(Path("package.json").read_text())
    graph = {}
    files = sources(policy.get("upstream"))
    if not policy["core"]:
        errors.append("no protected core")
    for entry in ("maintain", "architecture"):
        if "maintenance/check.py" not in package["scripts"].get(entry, ""):
            errors.append(f"{entry}: missing local validation entry")
    for name in ["AGENTS.md", "maintenance/test_policy.py", "maintenance/requirements.txt",
                 *policy["required"], *policy["entrypoints"], *policy["core"], *policy["directives"], *policy["vendor"]]:
        if name not in files:
            errors.append(f"{name}: missing or outside audit scope")
    for problem in runtime_errors(package, policy["runtime"]):
        errors.append(problem)
    for name in files:
        path = Path(name)
        if path.is_symlink():
            errors.append(f"{name}: symbolic link requires explicit review")
            continue
        if name in policy["vendor"]:
            if digest(path.read_bytes()) != policy["vendor"][name]:
                errors.append(f"{name}: vendor provenance changed")
            continue
        if path.suffix.lower() in (".md", ".mdx") and name not in policy["published"]:
            for item in doc_errors(path.read_text()):
                if isinstance(item, tuple):
                    line, target = item
                    if not (path.parent / target).exists():
                        errors.append(f"{name}:{line}: broken link to {target}")
                else:
                    errors.append(f"{name}:{item}")
        if path.suffix.lower() == ".json":
            try:
                json.loads(path.read_text())
            except json.JSONDecodeError as exc:
                errors.append(f"{name}:{exc.lineno}: invalid JSON")
        lang = language(name)
        if not lang or name == "pnpm-lock.yaml":
            continue
        data = path.read_bytes()
        for message in source_errors(data, lang, policy["directives"].get(name, [])):
            errors.append(f"{name}:{message}")
        if name in policy["entrypoints"]:
            try:
                graph[name] = sorted(set(dependencies(data, lang)))
            except (SyntaxError, ValueError) as exc:
                errors.append(f"{name}: {exc}")
        if name in policy["core"]:
            try:
                graph[name] = boundary(data, lang, policy["core"][name])
            except (SyntaxError, ValueError) as exc:
                errors.append(f"{name}: {exc}")
    errors.extend(check_ci(yaml.safe_load(Path(policy["workflow"]).read_text())))
    return errors, graph, len(files)


def main():
    os.chdir(ROOT)
    policy = json.loads(Path("maintenance/contract.json").read_text())
    if sys.argv[1:] != ["--graph"]:
        tests = unittest.defaultTestLoader.discover("maintenance", "test_*.py")
        if not tests.countTestCases() or not unittest.TextTestRunner().run(tests).wasSuccessful():
            return 1
    errors, graph, count = audit(policy)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    if sys.argv[1:] == ["--graph"]:
        print(json.dumps(graph, indent=2, sort_keys=True))
    else:
        print(f"Verified {count} files and {len(graph)} modules")
    return 0


if __name__ == "__main__":
    sys.exit(main())

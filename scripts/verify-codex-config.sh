#!/usr/bin/env bash
set -euo pipefail

cd "$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"
source_rel=home/dot_codex/modify_private_config.toml
target=$(chezmoi target-path "$source_rel")

python3 - "$source_rel" "$target" <<'PY'
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit("FAIL: Python 3.11+ is required for tomllib")
import tomllib

source, target = map(Path, sys.argv[1:])
browser = "NODE_REPL_TRUSTED_BROWSER_CLIENT_SHA256S"
flag = "screen_reader_detection_done"
tables = ("mcp_servers.node_repl", "projects", "marketplaces.openai-bundled",
          "marketplaces.openai-primary-runtime", "plugins", "desktop")
optional = ("hooks.state", "shell_environment_policy.set." + browser)


def check(ok, message):
    if not ok:
        sys.exit("FAIL: " + message)


def get(data, path):
    for key in path.split("."):
        if key not in data:
            return None
        data = data[key]
    return data


def parse(raw, label):
    try:
        return tomllib.loads(raw.decode())
    except (ValueError, UnicodeError):
        sys.exit("FAIL: invalid TOML in " + label)


def render(raw, label):
    # Diagnostics from the renderer can include input data.
    result = subprocess.run(["chezmoi", "execute-template", "--with-stdin", "-f", template.name],
                            input=raw, capture_output=True)
    check(result.returncode == 0, label + " rendering")
    data = parse(result.stdout, label)
    check(not re.search(rb"(?m)^  |\n[ \t]*\n[ \t]*\n", result.stdout), label + " whitespace")
    check(b"# Shell Environment Policy for spawned processes (table)" in result.stdout.splitlines(),
          label + " shell environment heading")
    check("shell_environment_policy" in data, label + " shell_environment_policy")
    return data


def verify(raw, label):
    before = parse(raw, label + " input")
    after = render(raw, label)
    for path in tables:
        expected = get(before, path) or get(defaults, path)
        check(get(after, path) == expected, label + " " + path)
    for path in optional:
        check(get(after, path) == (get(before, path) or None), label + " " + path)
    check(after["tui"][flag] is before.get("tui", {}).get(flag, defaults["tui"][flag]),
          label + " TUI detection state")
    print("PASS:", label)


text = source.read_text()
check(not re.search(r"op://.*" + browser, text), "browser SHA must not use 1Password")
text = re.sub(r'"{{\s*onepasswordRead\s+"[^"]+"\s*}}"', '"REDACTED"', text)
check("onepassword" not in text.lower(), "unsupported 1Password expression")

with tempfile.NamedTemporaryFile(mode="w") as template:
    template.write(text)
    template.flush()
    defaults = render(b"", "empty")
    for path in tables:
        check(get(defaults, path), "missing default for " + path)
    for path in optional:
        check(get(defaults, path) is None, "unexpected default for " + path)
    check(isinstance(get(defaults, "tui." + flag), bool), "missing TUI default")
    print("PASS: empty input and defaults")
    verify(b"""
[tui]
screen_reader_detection_done = false
[shell_environment_policy.set]
NODE_REPL_TRUSTED_BROWSER_CLIENT_SHA256S = "fixture"
[mcp_servers.node_repl.env]
FUTURE_FIELD = "fixture"
[projects."example.test"]
trust_level = "untrusted"
[marketplaces.openai-bundled]
source = "fixture"
[marketplaces.openai-primary-runtime]
source = "fixture"
[plugins."example@test"]
enabled = false
[desktop]
migratedFollowUpQueueToSteer = false
[desktop.open-in-target-preferences]
global = "fixture"
[hooks.state.example]
enabled = true
""", "preserved state")
    verify(b"""
[shell_environment_policy.set]
NODE_REPL_TRUSTED_BROWSER_CLIENT_SHA256S = ""
[mcp_servers.node_repl]
[projects]
[marketplaces.openai-bundled]
[marketplaces.openai-primary-runtime]
[plugins]
[desktop]
[hooks.state]
""", "empty tables and browser SHA")
    if target.exists():
        verify(target.read_bytes(), "current target")
    else:
        print("SKIP: current target does not exist")
PY

git diff --check -- "$source_rel"
git diff --cached --check -- "$source_rel"
echo "PASS: Git whitespace checks"

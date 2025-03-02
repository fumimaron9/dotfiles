#!/usr/bin/env python3
"""Check setup scripts and mise configuration without applying dotfiles."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "home"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-powershell", action="store_true",
                        help="Skip PowerShell parsing on hosts without pwsh")
    args = parser.parse_args()
    tools = ["chezmoi", "sh", "shellcheck"]
    if not args.skip_powershell:
        tools.append("pwsh")
    for tool in tools:
        if not shutil.which(tool):
            parser.error(f"required tool is missing: {tool}")

    scripts = SOURCE / ".chezmoiscripts"
    templates = sorted(scripts.glob("*.sh.tmpl")) + sorted(scripts.glob("*.ps1.tmpl"))
    templates.append(SOURCE / "dot_config/mise/config.toml.tmpl")
    checked = 0
    with tempfile.TemporaryDirectory(prefix="dotfiles-check-") as directory:
        temp = Path(directory)
        config = temp / "chezmoi.toml"
        config.write_text("", encoding="utf-8")
        platforms = [("darwin", "ci"), ("linux", "ci"),
                     ("linux", "microsoft-standard-WSL2"), ("windows", "ci")]
        for platform, release in platforms:
            label = "wsl" if "microsoft" in release else platform
            data = {"chezmoi": {"os": platform, "kernel": {"osrelease": release}}}
            for template in templates:
                print(f"Checking {label}: {template.relative_to(SOURCE)}", flush=True)
                content = subprocess.run([
                    "chezmoi", "--source", str(SOURCE), "--config", str(config),
                    "--destination", str(temp / "destination"), "--no-tty",
                    "--override-data", json.dumps(data),
                    "execute-template", "--file", str(template),
                ], check=True, stdout=subprocess.PIPE, text=True).stdout
                if not content.strip("\ufeff \t\r\n"):
                    continue
                rendered = temp / template.stem
                rendered.write_text(content, encoding="utf-8")
                if rendered.suffix == ".toml":
                    tomllib.loads(content)
                elif rendered.suffix == ".sh":
                    subprocess.run(["sh", "-n", str(rendered)], check=True)
                    subprocess.run(["shellcheck", str(rendered)], check=True)
                elif not args.skip_powershell:
                    subprocess.run([
                        "pwsh", "-NoProfile", "-NonInteractive", "-File",
                        str(ROOT / "tests/check_powershell.ps1"), str(rendered),
                    ], check=True)
                else:
                    continue
                checked += 1
    if args.skip_powershell:
        print("SKIP: PowerShell syntax checks (--skip-powershell)")
    print(f"PASS: {checked} setup script/mise checks; no setup scripts executed")


if __name__ == "__main__":
    main()

# Repository instructions

## Codex config.toml

- `home/dot_codex/modify_private_config.toml` is a chezmoi modify template. Preserve Codex app-owned state from `.chezmoi.stdin`; do not replace it with fixed values.
- After changing the template, run `scripts/verify-codex-config.sh` (Bash, Git, chezmoi, Python 3.11+). Update its fixtures and checks when ownership or defaults change.
- Do not print the target config, rendered config, or secret values while inspecting or testing the template.
- Do not run `chezmoi apply` unless the user explicitly requests it.

"""Refresh the checked-in OrcaRouter catalog without contacting a model."""

import json
import re
import subprocess
import tempfile
import tomllib
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "home/dot_codex"
QWEN = "orca/orcacyber-qwen4-35b-a3b"
ERGO = "orca/orcacyber-ergo-1.0"
BASE_MODEL = "gpt-5.5"
AUTO_REVIEW_MODEL = "deepseek/deepseek-v4.1-flash-1214"


def catalog(*args):
    return json.loads(subprocess.check_output(
        ["codex", "debug", "models", *args], timeout=30
    ))["models"]


def build_model(slug, effort, card, base):
    window = card["context_window"]
    if card["model_name"] != slug or type(window) is not int or window <= 0:
        raise ValueError("Unexpected model ID or context window")
    required = {"tools"} if effort is None else {"tools", "reasoning_effort"}
    if not required.issubset(card["supported_parameters"]):
        raise ValueError("Model card lacks tool or reasoning effort support")
    inputs = card["modalities_in"]
    if not isinstance(inputs, list) or "text" not in inputs:
        raise ValueError("Expected text input support")
    levels = [level for level in base["supported_reasoning_levels"]
              if level["effort"] == effort]
    if effort is not None and not levels:
        raise ValueError("Configured reasoning effort missing from Codex catalog")

    # Keep the local prompt: bundled instructions describe a different model.
    return {
        "slug": slug,
        "auto_review_model_override": AUTO_REVIEW_MODEL,
        "display_name": card["display_name"],
        "description": "OrcaRouter",
        "default_reasoning_level": effort,
        "supported_reasoning_levels": levels,
        "shell_type": base["shell_type"],
        "visibility": "list",
        "supported_in_api": True,
        "priority": 1,
        "base_instructions": "You are Codex, a coding assistant working with the user in a shared workspace.",
        "support_verbosity": False,
        "truncation_policy": base["truncation_policy"],
        "context_window": window,
        "experimental_supported_tools": [],
        "input_modalities": [kind for kind in ("text", "image") if kind in inputs],
    }


def fetch_card(slug):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", slug) or ".." in slug:
        raise ValueError("Expected a provider/model ID")
    url = f"https://www.orcarouter.ai/api/public/models/{slug}"
    response = json.loads(subprocess.check_output(
        ["curl", "-q", "-fsS", "--max-time", "20", url], timeout=25
    ))
    if response.get("success") is not True:
        raise ValueError("OrcaRouter model lookup failed")
    return response["data"]


def main():
    with (SOURCE / "private_orcarouter.config.toml").open("rb") as file:
        profile = tomllib.load(file)
    slug = profile["model"]
    base = next((m for m in catalog("--bundled") if m["slug"] == BASE_MODEL), None)
    if base is None:
        raise ValueError(f"Codex no longer bundles {BASE_MODEL}; review the template")
    efforts = {QWEN: "high", ERGO: None}
    if slug != ERGO:
        efforts[slug] = profile["model_reasoning_effort"]
    models = [build_model(name, effort, fetch_card(name), base)
              for name, effort in efforts.items()]
    target = SOURCE / "orcarouter-models.json"
    with tempfile.TemporaryDirectory(dir=SOURCE) as directory:
        candidate = Path(directory) / target.name
        candidate.write_text(json.dumps({"models": models}, indent=2, ensure_ascii=False)
                             + "\n", encoding="utf-8", newline="\n")
        path = json.dumps(candidate.as_posix(), ensure_ascii=False)
        loaded = catalog("-c", f"model_catalog_json={path}")
        for model in models:
            if not any(all(m.get(key) == model[key] for key in (
                "slug", "auto_review_model_override", "context_window",
                "default_reasoning_level", "supported_reasoning_levels",
            )) for m in loaded):
                raise ValueError(f"Codex did not load {model['slug']} as expected")
        candidate.replace(target)


if __name__ == "__main__":
    main()

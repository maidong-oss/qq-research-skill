"""Generate a checked one-way Skill patch without modifying the MCP checkout."""

import argparse
import difflib
import json
import subprocess
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = "skills/qq-research/SKILL.md"
METADATA = "skills/qq-research/agents/openai.yaml"
TARGETS = {
    "plugins/qq-knowledge/skills/qq-research/SKILL.md": SKILL,
    "plugins/qq-knowledge/qq_knowledge/assets/qq-research/SKILL.md": SKILL,
    "plugins/qq-knowledge/skills/qq-research/agents/openai.yaml": METADATA,
}


def git(target: Path, *args: str, data: bytes | None = None) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(target), *args], input=data, capture_output=True, check=False
    )
    if result.returncode:
        raise ValueError(
            f"Git {args[0]} failed: {result.stderr.decode(errors='replace').strip()}"
        )
    return result.stdout


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def read_text_file(root: Path, relative: str) -> bytes:
    path = root / relative
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"Expected a regular file inside the checkout: {relative}")
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if b"\r" in data or not data.endswith(b"\n"):
        raise ValueError(f"Expected UTF-8 text with LF endings: {relative}")
    data.decode("utf-8")
    return data


def prepare_patch(target: Path, output: Path) -> tuple[str, int]:
    manifest = json.loads((ROOT / "release-manifest.json").read_text(encoding="utf-8"))
    if set(manifest["files"]) != {SKILL, METADATA} or set(
        manifest["mcp_prior_sha256"]
    ) != set(TARGETS):
        raise ValueError("Release manifest must cover exactly the reviewed Skill files")
    if target == ROOT or target == output or output.is_relative_to(target):
        raise ValueError("Place the output outside the MCP checkout")
    if (
        Path(git(target, "rev-parse", "--show-toplevel").decode().strip()).resolve()
        != target
    ):
        raise ValueError("Target must be the root of the MCP checkout")
    if git(target, "status", "--porcelain", "--", *TARGETS):
        raise ValueError("MCP Skill files have uncommitted changes")

    patches = []
    for relative, source in TARGETS.items():
        before = read_text_file(target, relative)
        if before != git(target, "show", f"HEAD:{relative}"):
            raise ValueError(f"MCP file differs from its committed bytes: {relative}")
        if digest(before) != manifest["mcp_prior_sha256"][relative]:
            raise ValueError(f"MCP prior hash mismatch: {relative}")
        after = read_text_file(ROOT, source)
        if digest(after) != manifest["files"][source]:
            raise ValueError(f"Standalone release hash mismatch: {source}")
        if before == after:
            continue
        diff = difflib.unified_diff(
            before.decode().splitlines(keepends=True),
            after.decode().splitlines(keepends=True),
            fromfile=f"a/{relative}",
            tofile=f"b/{relative}",
        )
        patches.append(f"diff --git a/{relative} b/{relative}\n" + "".join(diff))

    if not patches:
        raise ValueError("The checked version has no updates to apply")
    patch = "".join(patches).encode("utf-8")
    git(target, "apply", "--check", "--index", "-", data=patch)
    with output.open("xb") as destination:
        destination.write(patch)
    return manifest["version"], len(patches)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target", type=Path, required=True, help="Root of a clean MCP checkout"
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="New patch path outside the checkout"
    )
    opts = parser.parse_args()
    try:
        if opts.output.exists() or opts.output.is_symlink():
            raise ValueError("Output already exists")
        version, paths = prepare_patch(
            opts.target.resolve(strict=True), opts.output.resolve()
        )
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"Sync patch refused: {exc}\n")
    print(f"Checked Skill {version}: {paths} MCP files in the patch.")


if __name__ == "__main__":
    main()

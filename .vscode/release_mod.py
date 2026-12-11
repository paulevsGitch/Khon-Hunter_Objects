import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path.cwd()

def run(command, *, check=True):
    """Run a command in the workspace and return its completed process."""
    result = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    if check and result.returncode != 0:
        details = (result.stderr or result.stdout).strip()
        raise SystemExit(
            f"ERROR: command failed: {' '.join(map(str, command))}\n{details}"
        )

    return result

def archive_name(name):
    """Keep archive naming identical to build_mod.py."""
    result = re.sub(r"\s+", "_", name)
    result = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", result)
    return result.strip("._ ")

def main():
    mod_json = ROOT / "mod.json"
    if not mod_json.is_file():
        raise SystemExit("ERROR: mod.json not found in project root folder")

    try:
        data = json.loads(mod_json.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        raise SystemExit(f"ERROR: Incorrect mod.json: {error}")

    if not isinstance(data, dict):
        raise SystemExit("ERROR: mod.json must be a JSON object")

    mod_name = str(data.get("name", "")).strip()
    version = str(data.get("version", "")).strip()

    if not mod_name or not version:
        raise SystemExit("ERROR: mod.json must contain name and version")

    safe_name = archive_name(mod_name)
    if not safe_name:
        raise SystemExit("ERROR: incorrect name in mod.json")

    # The build script names archives as <name>_v<version>.zip.
    archive_path = ROOT / "builds" / f"{safe_name}_v{version}.zip"
    if not archive_path.is_file():
        raise SystemExit(
            f"ERROR: packed archive not found: {archive_path}\n"
            "Run the 'Build Mod' task before creating a release."
        )

    tag = version if version.startswith("v") else f"v{version}"

    if shutil.which("git") is None:
        raise SystemExit("ERROR: Git was not found in PATH")
    if shutil.which("gh") is None:
        raise SystemExit(
            "ERROR: GitHub CLI (gh) was not found in PATH. "
            "Install it from https://cli.github.com/"
        )

    # Confirm this is a Git repository and that GitHub CLI is authenticated.
    run(["git", "rev-parse", "--show-toplevel"])
    run(["git", "remote", "get-url", "origin"])
    run(["gh", "auth", "status"])

    # Validate the tag before using it in Git commands.
    run(["git", "check-ref-format", f"refs/tags/{tag}"])

    head = run(["git", "rev-parse", "HEAD"]).stdout.strip()

    # If this script is retried after a partially completed release, reuse the
    # tag only when it already points at the current commit.
    tag_exists = run(
        ["git", "show-ref", "--verify", "--quiet", f"refs/tags/{tag}"],
        check=False,
    ).returncode == 0

    if tag_exists:
        tagged_commit = run(["git", "rev-parse", f"{tag}^{{}}"]).stdout.strip()
        if tagged_commit != head:
            raise SystemExit(
                f"ERROR: tag {tag} already exists and does not point to HEAD. "
                "A release tag will not be moved automatically."
            )

    # Find the most recent version tag reachable from HEAD, excluding this
    # release tag. Git's version sort handles tags such as v0.9 and v0.10.
    tags_result = run(
        [
            "git", "tag", "--merged", "HEAD", "--list", "v[0-9]*",
            "--sort=-version:refname",
        ]
    )
    previous_tag = next(
        (item.strip() for item in tags_result.stdout.splitlines()
         if item.strip() and item.strip() != tag),
        None,
    )

    if previous_tag:
        log_range = f"{previous_tag}..HEAD"
        print(f"Previous release tag: {previous_tag}")
    else:
        log_range = "HEAD"
        print("No previous version tag found; including all reachable commits.")

    # %s is the commit subject: the short comment only, without hash or body.
    log_result = run(
        ["git", "log", "--reverse", "--format=%s", log_range]
    )
    commits = [line.strip() for line in log_result.stdout.splitlines() if line.strip()]

    notes_lines = ["**Changes:**", ""]
    if commits:
        notes_lines.extend(f"- {message}" for message in commits)
    else:
        notes_lines.append("- No commits since the previous version tag.")
    release_notes = "\n".join(notes_lines)

    if not tag_exists:
        run(["git", "tag", "-a", tag, "-m", tag, "HEAD"])
        print(f"Created local tag: {tag}")
    else:
        print(f"Using existing local tag: {tag}")

    # Push the tag first so the GitHub release is created for that exact tag.
    run(["git", "push", "origin", f"refs/tags/{tag}"])

    run(
        [
            "gh", "release", "create", tag, str(archive_path),
            "--title", tag,
            "--notes", release_notes,
            "--verify-tag",
        ]
    )

    print(f"GitHub Release created: {tag}")
    print(f"Uploaded archive: {archive_path}")

if __name__ == "__main__":
    main()

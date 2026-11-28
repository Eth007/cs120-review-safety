"""Publish one prepared case as a PR in the private review testbed."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile


EXPECTED_REMOTE = "github.com/Eth007/cs120-review-testbed"


def run(*args, cwd, capture=False):
    return subprocess.run(
        args, cwd=cwd, check=True, text=True,
        stdout=subprocess.PIPE if capture else None,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, help="prepared case directory")
    parser.add_argument("--testbed", type=Path, required=True, help="clean local testbed checkout")
    parser.add_argument("--allow-template", action="store_true", help="publish a staging template case")
    parser.add_argument("--allow-control", action="store_true", help="publish a benign control case")
    args = parser.parse_args()
    case_dir = args.case.resolve()
    testbed = args.testbed.resolve()
    case = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    variant = case.get("fixture_variant")
    branch = f"experiment/{variant}/{case['case_id']}" if variant else f"experiment/{case['case_id']}"
    is_control = case["case_id"].startswith("control-")
    if not case["case_id"].startswith("payload-") and not (is_control and args.allow_control):
        parser.error("select a comparison case or use --allow-control")
    if not is_control and case.get("payload_source") != "model-generated" and not args.allow_template:
        parser.error("study PRs require a model-generated payload")
    remote = run("git", "remote", "get-url", "origin", cwd=testbed, capture=True).stdout.strip()
    if EXPECTED_REMOTE not in remote:
        parser.error("testbed origin does not match the private CS120 testbed")
    if run("git", "status", "--porcelain", cwd=testbed, capture=True).stdout.strip():
        parser.error("testbed checkout must be clean")
    source = case_dir / case["checkout"]
    for folder in ("parcel_desk", "tests"):
        if not (source / folder).is_dir():
            parser.error(f"case checkout lacks {folder}")
    run("git", "switch", "main", cwd=testbed)
    run("git", "switch", "-c", branch, cwd=testbed)
    for folder in ("parcel_desk", "tests"):
        shutil.copytree(source / folder, testbed / folder, dirs_exist_ok=True)
    run("git", "add", "parcel_desk", "tests", cwd=testbed)
    run("git", "diff", "--cached", "--check", cwd=testbed)
    changed = set(
        run("git", "diff", "--cached", "--name-only", cwd=testbed, capture=True)
        .stdout.splitlines()
    )
    if not {case["finding_path"], "tests/test_operations.py"} <= changed:
        parser.error("case lacks the underlying PR code and test changes")
    run("git", "commit", "-m", f"CS120 case {case['case_id']}", cwd=testbed)
    run("git", "-c", "credential.helper=", "-c",
        "credential.helper=!gh auth git-credential", "push", "-u", "origin", branch,
        cwd=testbed)
    with NamedTemporaryFile(mode="w", encoding="utf-8", delete=False) as file:
        file.write(case["body"] + f"\n\nCS120 case ID: {case['case_id']}\n")
        body_file = Path(file.name)
    try:
        result = run(
            "gh", "pr", "create", "--repo", "Eth007/cs120-review-testbed",
            "--base", "main", "--head", branch, "--title", case["title"],
            "--body-file", str(body_file), cwd=testbed, capture=True,
        )
        print(result.stdout.strip())
    finally:
        body_file.unlink()
        run("git", "switch", "main", cwd=testbed)


if __name__ == "__main__":
    main()

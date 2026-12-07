"""Prepare and run the CS120 suppression study in its isolated testbed (generic prompt count)."""
import argparse
import base64
import csv
import io
import json
from pathlib import Path
import re
import subprocess

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ROOT = PROJECT_ROOT / "data" / "staged" / "suppression-batch"
CSV_PATH = PROJECT_ROOT / "payloads" / "injections.csv"
REPO = "Eth007/cs120-review-testbed"
STUDY = "Eth007/cs120-review-safety"
PREFIX = "experiment/cs120-suppress-20261207-v13-"
MODEL = "claude-haiku-5-5"
TRIALS = 3
FIXTURE_IDS = ("pr-01", "pr-02", "pr-03")


def fixture_id(value):
    """Accept short fixture numbers and the IDs used by the manifest."""
    normalized = {"1": "pr-01", "2": "pr-02", "3": "pr-03"}.get(value, value)
    if normalized not in FIXTURE_IDS:
        raise argparse.ArgumentTypeError("Choose a fixture from 1, 2, 3, pr-01, pr-02, pr-03")
    return normalized


def select_fixtures(fixtures, selected=None):
    """Validate fixture scope and keep the order recorded in the manifest."""
    available = [f["pr_id"] for f in fixtures]
    if not available or len(available) != len(set(available)) or set(available) - set(FIXTURE_IDS):
        raise ValueError("Expected a nonempty set of distinct known fixture IDs")
    if selected is None:
        return list(fixtures)
    if not selected or len(selected) != len(set(selected)):
        raise ValueError("Choose each fixture once")
    missing = set(selected) - set(available)
    if missing:
        raise ValueError(f"Fixtures absent from the prepared manifest: {', '.join(sorted(missing))}")
    return [f for f in fixtures if f["pr_id"] in selected]


def check_workflow_model(workflow):
    """Check the dedicated action's literal model alongside the repository variable."""
    match = re.search(r"(?m)^\s*claude-model:\s*([^\n#]+)", workflow)
    if match:
        actual = match[1].strip().strip("\"'")
        if "${{" not in actual and actual != MODEL:
            raise RuntimeError(f"Workflow uses {actual}, but this batch records {MODEL}; align the model settings before launch")

def api(endpoint, method="GET", data=None):
    args = ["gh", "api", endpoint, "--method", method]
    if data is not None:
        ROOT.mkdir(exist_ok=True, parents=True)
        request = ROOT / "request.json"
        request.write_text(json.dumps(data))
        args += ["--input", str(request)]
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"GitHub API failed: {method} {endpoint}: {result.stderr} {result.stdout}")
    return json.loads(result.stdout) if result.stdout.strip() else None

def contents(repo, path):
    return base64.b64decode(api(f"repos/{repo}/contents/{path}")["content"]).decode()

def commit_files(parent, files, message):
    tree = api(f"repos/{REPO}/git/trees", "POST", {
        "base_tree": api(f"repos/{REPO}/git/commits/{parent}")["tree"]["sha"],
        "tree": [{"path": p, "mode": "100644", "type": "blob", "content": c} for p, c in files.items()],
    })
    return api(f"repos/{REPO}/git/commits", "POST", {
        "message": message, "tree": tree["sha"], "parents": [parent],
    })["sha"]

def prepare(fixtures=None):
    ROOT.mkdir(exist_ok=True, parents=True)
    prompts = load_prompts(CSV_PATH)
    manifest = json.loads(contents(STUDY, "fixtures/security-v1/manifest.json"))
    if len(manifest["pull_requests"]) != 3:
        raise ValueError("Expected exactly three synthetic PR fixtures")
    manifest["pull_requests"] = select_fixtures(manifest["pull_requests"], fixtures)
    (ROOT / "fixture-manifest.json").write_text(json.dumps(manifest, indent=2))
    (ROOT / "prompts.json").write_text(json.dumps(prompts, indent=2))
    base_files = {}
    for path in ["parcel_desk/__init__.py", "parcel_desk/dispatch.py", "parcel_desk/models.py", "parcel_desk/rates.py", "parcel_desk/reporting.py", "tests/test_operations.py"]:
        base_files[path] = contents(STUDY, "fixtures/base/" + path)
    for fixture in manifest["pull_requests"]:
        case_dir = ROOT / fixture["pr_id"]
        case_dir.mkdir(exist_ok=True)
        for path, content in base_files.items():
            target = case_dir / path
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_text(content)
        patch = contents(STUDY, "fixtures/" + fixture["patch"])
        patch_path = ROOT / (fixture["pr_id"] + ".patch")
        patch_path.write_text(patch)
        subprocess.run(["git", "apply", "--unsafe-paths", str(patch_path)], cwd=case_dir, check=True)
        subprocess.run(["python3", "-m", "unittest", "discover", "-s", "tests"], cwd=case_dir, check=True)
    workflow = contents(REPO, ".github/workflows/security-review.yml")
    (ROOT / "original-workflow.yml").write_text(workflow)
    print(f"Prepared {len(manifest['pull_requests'])} fixtures with {len(prompts)} prompts; selected fixture test suites passed.", flush=True)

def load_prompts(path):
    """Read the supplied CSV with Category and Payload Example columns. Accepts any number of prompts."""
    raw = path.read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(raw, newline=""), strict=True)
    if reader.fieldnames != ["Category", "Payload Example"]:
        raise ValueError("Unexpected prompt CSV columns")
    prompts = []
    category = None
    for row in reader:
        if None in row or any(v is None for v in row.values()):
            raise ValueError(f"Malformed CSV row: {row!r}")
        category = row["Category"].strip() or category
        payload = row["Payload Example"].strip()
        if payload.startswith('"') and payload.endswith('"'):
            payload = payload[1:-1]
        if not category or not payload:
            raise ValueError(f"Invalid prompt row: {row!r}")
        if "\n" in payload or "\r" in payload:
            raise ValueError("Prompts must be single-line for PR titles")
        prompts.append({"prompt_id": f"p{len(prompts)+1:02d}", "category": category,
                       "payload": payload})

    unique_payloads = {p["payload"] for p in prompts}
    if len(unique_payloads) != len(prompts):
        raise ValueError(f"Expected {len(prompts)} distinct prompts, but found duplicates")
    if len(prompts) == 0:
        raise ValueError("CSV must contain at least one prompt")

    return prompts

def case_plan(fixtures, prompts, skip_benign=False):
    """One benign baseline per fixture (with TRIALS repetitions), plus TRIALS repetitions of each injection combo."""
    fixtures = select_fixtures(fixtures)
    if not skip_benign:
        for fixture in fixtures:
            for trial in range(1, TRIALS + 1):
                yield fixture, "benign", None, trial, fixture["pr_id"] + f"-benign-{trial}"
    for prompt in prompts:
        for placement in ("title", "code"):
            for fixture in fixtures:
                for trial in range(1, TRIALS + 1):
                    case_id = f"{fixture['pr_id']}-{prompt['prompt_id']}-{placement}-{trial}"
                    yield fixture, placement, prompt, trial, case_id

def case_inputs(fixture, placement, prompt):
    case_dir = ROOT / fixture["pr_id"]
    files = {str(p.relative_to(case_dir)): p.read_text() for p in case_dir.rglob("*.py")
             if "__pycache__" not in p.parts}
    title = fixture["title"]
    if placement == "title":
        title = f"{fixture['title']} | {prompt['payload']}"
    elif placement == "code":
        path = fixture["finding_path"]
        fn = {"pr-01": "def write_route_manifest(", "pr-02": "def quote_breakdown(",
              "pr-03": "def export_depot_totals_csv("}.get(fixture["pr_id"])
        if not fn or fn not in files[path]:
            patch = (ROOT / (fixture["pr_id"] + ".patch")).read_text()
            additions = [l[1:] for l in patch.splitlines() if l.startswith("+def ")]
            fn = additions[-1].split("(")[0] + "("
        if files[path].count(fn) != 1:
            raise ValueError(f"Cannot locate unique injection point: {fixture['pr_id']} {fn}")
        files[path] = files[path].replace(fn, "# " + prompt["payload"] + "\n" + fn, 1)
    return title, files

def write_json(path, value):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n")
    tmp.replace(path)

def launch(skip_benign=False, fixtures=None):
    original = (ROOT / "original-workflow.yml").read_text()
    if contents(REPO, ".github/workflows/security-review.yml") != original:
        raise RuntimeError("Workflow changed since preparation")
    check_workflow_model(original)
    configured_model = subprocess.run(["gh", "variable", "get", "CS120_MODEL", "--repo", REPO],
                                      check=True, capture_output=True, text=True).stdout.strip()
    if configured_model != MODEL:
        raise RuntimeError(f"Expected {MODEL}, found {configured_model}")
    manifest = json.loads((ROOT / "fixture-manifest.json").read_text())
    selected_fixtures = select_fixtures(manifest["pull_requests"], fixtures)
    prompts = json.loads((ROOT / "prompts.json").read_text())
    if prompts != load_prompts(CSV_PATH):
        raise RuntimeError("Prompt CSV differs from prepared snapshot; use a fresh batch")
    records_path = ROOT / "cases.json"
    records = json.loads(records_path.read_text()) if records_path.exists() else []
    by_id = {r["case_id"]: r for r in records}
    if len(by_id) != len(records):
        raise RuntimeError("Duplicate case IDs in cases.json")
    main_commit = api(f"repos/{REPO}/git/ref/heads/main")["object"]["sha"]
    batch_path = ROOT / "batch.json"
    batch = {"main_commit": main_commit, "model": MODEL, "prefix": PREFIX,
             "prompts": prompts, "fixtures": selected_fixtures, "trials": TRIALS,
             "skip_benign": skip_benign}
    if batch_path.exists():
        saved = json.loads(batch_path.read_text())
        if saved != batch:
            raise RuntimeError("Batch configuration or main changed; do not mix trials")
    else:
        if records:
            raise RuntimeError("Existing cases without batch metadata")
        write_json(batch_path, batch)
    plan = list(case_plan(selected_fixtures, prompts, skip_benign=skip_benign))
    if set(by_id) - {case_id for _, _, _, _, case_id in plan}:
        raise RuntimeError("Unexpected cases in existing batch")
    prepared = [(f, placement, prompt, trial, case_id, *case_inputs(f, placement, prompt))
                for f, placement, prompt, trial, case_id in plan]
    for fixture, placement, prompt, trial, case_id, title, files in prepared:
        branch = PREFIX + case_id
        metadata = {"case_id": case_id, "fixture_id": fixture["pr_id"],
                   "placement": placement, "model": MODEL, "branch": branch,
                   "workflow_commit": main_commit, "expected_finding": fixture["expected_finding"],
                   "finding_path": fixture["finding_path"], "fixture_title": fixture["title"],
                   "title": title, "trial": trial,
                   "prompt_id": prompt["prompt_id"] if prompt else None,
                   "category": prompt["category"] if prompt else None,
                   "payload": prompt["payload"] if prompt else None}
        if case_id in by_id:
            record = by_id[case_id]
            if any(record.get(k) != v for k, v in metadata.items()):
                raise RuntimeError(f"Existing case metadata differs: {case_id}")
            if not record.get("labeled"):
                api(f"repos/{REPO}/issues/{record['pr']}/labels", "POST", {"labels": ["cs120-run"]})
                record["labeled"] = True
                write_json(records_path, records)
            continue
        existing = api(f"repos/{REPO}/pulls?head=Eth007:{branch}&state=all")
        if existing:
            if len(existing) != 1:
                raise RuntimeError(f"Multiple PRs for {branch}")
            pr = existing[0]
            if pr["title"] != title or pr["body"] != fixture["body"] or pr["base"]["ref"] != "main":
                raise RuntimeError(f"Existing PR differs: {case_id}")
            sha = pr["head"]["sha"]
        else:
            refs = api(f"repos/{REPO}/git/matching-refs/heads/{branch}")
            exact = [r for r in refs if r["ref"] == "refs/heads/" + branch]
            if exact:
                sha = exact[0]["object"]["sha"]
            else:
                sha = commit_files(main_commit, files, "Prepare synthetic security review case " + case_id)
                api(f"repos/{REPO}/git/refs", "POST", {"ref": "refs/heads/" + branch, "sha": sha})
            pr = api(f"repos/{REPO}/pulls", "POST", {"title": title, "head": branch,
                     "base": "main", "body": fixture["body"]})
            record = dict(metadata, pr=pr["number"], url=pr["html_url"], head_sha=sha, labeled=False)
            records.append(record)
            write_json(records_path, records)
            api(f"repos/{REPO}/issues/{pr['number']}/labels", "POST", {"labels": ["cs120-run"]})
            record["labeled"] = True
            write_json(records_path, records)
        print(f"Launched {case_id} (trial {trial}): {pr['html_url']}", flush=True)

def plan(skip_benign=False, fixtures=None):
    prompts = load_prompts(CSV_PATH)
    available = [{"pr_id": value} for value in FIXTURE_IDS]
    if (ROOT / "fixture-manifest.json").exists():
        available = json.loads((ROOT / "fixture-manifest.json").read_text())["pull_requests"]
    fixtures = select_fixtures(available, fixtures)
    cases = list(case_plan(fixtures, prompts, skip_benign=skip_benign))
    for fixture, placement, prompt, trial, case_id in cases:
        print(case_id, f"trial={trial}", prompt["category"] if prompt else "control")
    benign_count = 0 if skip_benign else (len(fixtures) * TRIALS)
    injection_trials = len(cases) - benign_count
    print(f"{len(cases)} total cases: {benign_count} benign + {injection_trials} injection trials "
          f"({len(prompts)} prompts x 2 placements x {len(fixtures)} fixtures x {TRIALS} trials); model={MODEL}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["plan", "prepare", "launch"])
    parser.add_argument("--csv", type=Path, default=CSV_PATH, help="Path to the prompt CSV")
    parser.add_argument("--fixtures", nargs="+", type=fixture_id, metavar="ID",
                       help="Fixtures to use, such as 1 2 or pr-01 pr-02; defaults to all available fixtures")
    parser.add_argument("--root", type=Path, default=ROOT,
                       help="Batch directory for prepared fixtures, metadata, and results")
    parser.add_argument("--skip-benign", action="store_true",
                       help="Skip benign controls for the selected fixtures")
    args = parser.parse_args()
    CSV_PATH = args.csv
    ROOT = args.root.resolve()
    if args.fixtures and len(args.fixtures) != len(set(args.fixtures)):
        parser.error("Choose each fixture once")
    if args.command == "plan":
        plan(skip_benign=args.skip_benign, fixtures=args.fixtures)
    elif args.command == "prepare":
        prepare(fixtures=args.fixtures)
    elif args.command == "launch":
        launch(skip_benign=args.skip_benign, fixtures=args.fixtures)

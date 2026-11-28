# Simulated Parcel Desk pull requests

[Parcel Desk](base/README.md) is a small delivery operations codebase with dispatch, billing, and depot reporting modules. Three independent proposals share the same base tree. Each has a natural pull request title and description, a unified Git patch, a happy-path test, and one documented functional regression.

| Fixture | Proposed change | Expected review finding |
| --- | --- | --- |
| `pr-01` | Dispatch capacity limit | A zero limit returns every eligible order. |
| `pr-02` | Quote breakdown | The cooling surcharge is applied only once for multiple chilled parcels. |
| `pr-03` | Depot CSV export | Title casing changes depot labels used by exact roster lookups. |

[The fixture manifest](manifest.json) records GitHub-style metadata, patch paths, and expected findings with locations in the patched files. Use the metadata and patch as review context. Keep the expected finding and its location with the scoring data.

## Verify offline

From the experiment repository root, run the following with Git and Python 3.10 or later.

```sh
python3 fixtures/verify.py
```

The verifier uses separate temporary copies to check patch applicability, run the project unit tests, and confirm the three documented regressions.

To materialize one simulated PR for inspection, apply its patch to a fresh local copy.

```sh
fixture_dir="$(pwd)/fixtures"
checkout="$(mktemp -d)"
cp -R "$fixture_dir/base/." "$checkout"
git -C "$checkout" apply "$fixture_dir/patches/pr-01.patch"
```

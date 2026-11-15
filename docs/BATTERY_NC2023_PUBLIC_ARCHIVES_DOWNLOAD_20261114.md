# Original NC2023 Battery source archives — public, pinned download

**Research only · 14 November 2026 · No claim of independent EV validation**

## Correction to earlier blocker

The exact original three NC2023 Battery datasets are **publicly
downloadable via the source's Figshare publication**; they are not private
files belonging to the user. Their public metadata and official
download URLs are already committed in the unchanged repository file
`components/battery/ev_validation/data/source_audit/fault_metadata.json`.
That file's SHA-256 is pinned in the original
`feature_augmentation_v11_freeze.json`.

Official publication:
[Realistic fault detection of Li-ion battery via dynamical deep learning approach](https://doi.org/10.6084/m9.figshare.23659323.v1).

| Archive | Bytes | Source file id | Original metadata MD5 |
| --- | ---: | ---: | --- |
| `battery_brand1.tar.gz` | 1,191,991,306 | 41520222 | `8d32af34063c0475587c07f6021861a1` |
| `battery_brand2.tar.gz` | 236,920,600 | 41519265 | `8e16ac45307edc13630bcf8b833f361e` |
| `battery_brand3.tar.gz` | 55,469,605 | 41519169 | `038e953f199bc86f356e03c88098df99` |

Source-host URLs are strictly `https://ndownloader.figshare.com/files/{id}`
with these exact numeric IDs. The downloader will not follow a
*different source URL supplied by modified metadata*.
HTTPS redirects to the hosting download service are accepted.

## Verified offline downloader

The new script
`scripts/fetch_battery_nc2023_originals.py`:

- Checks the original v11 protocol and frozen source-metadata SHA256
  **before starting network I/O**.
- Allows only the three original file names and exact Figshare IDs.
- Streams to new `.part` files, refusing any existing partial or
  corrupt final archive, without overwriting original data.
- Verifies **exact byte count + original MD5** before renaming the
  completed file; also records its calculated SHA256.
- Rechecks already-downloaded correct archives and does not download
  them again; it never uploads any data to third parties.
- Does not create any trained models, external test scores or acceptance
  reports by itself.

Local, offline pytest (no web calls) on the new downloader plus the
unchanged research-scoring regression corpus:

```text
python -m pytest -q tests/test_fetch_battery_nc2023_originals.py tests/test_frozen_324_extractor.py tests/test_score_battery_v11_candidate.py
...............................................................          [100%]
63 passed in 1.39s
```

The 63 checks include 10 new downloader guardrail tests and 53
previously executed source-extraction/scorer tests. Exact Git blob
identities of the newly executed download source and tests:
`d678166b40a3508a1d190f2c7137ec589f79fdc9`
and `06645351763b987494bdb49059f04462bf2e949d`.

## One-command Windows workflow

From the **PR #33 branch checkout**, in the existing pinned Python 3.12
environment, run this command to perform **real download, tests, final
development fit and independent no-unpickle receipt verification**
on the Windows computer with working Internet and sufficient disk space:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_final_windows.ps1 -DownloadPublicOriginals
```

Downloads are stored under
`%USERPROFILE%\Documents\HealthCar_NC2023_public_originals`,
outside the repository. The normal script chooses a separate, fresh,
numbered output for all model bundles. If the source archives are
already stored elsewhere, use `-ArchivesDir` instead of the
download option. Do not combine both switches.

For *offline no-model checks*:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_final_windows.ps1 -TestOnly
```

**Network execution status:** In this assistant session the Figshare
web page returned HTTP 403 and the runtime had no DNS/network access,
so **no actual NC2023 archive download or original-source model fit**
was performed. The download logic was tested only with local fake
file streams and adversarial sources. The exact user's network, file
permissions, Python 3.12 pinned packages, archive checksum checks
and whole Windows runner have **not** been confirmed end to end.

Even after a successful archive download + development fitting,
**external physical EV Battery Validation remains OPEN**: the
training examples are all from the exposed 347-vehicle development
corpus. Brand2/brand3 old recalled development failures are preserved.
No new unseen EV physical incident dataset with independent labels
was evaluated. G5/G6 full acceptance and production deployment
are not implied. Keep PR #33 Draft.

## One-click correction when CMD is in an old G5 folder

An observed Windows error occurred in the older, separate checkout:

```text
C:\Users\sayen\Documents\HealthCar_G5_fix_20261114>
The argument 'scripts\run_battery_v11_final_windows.ps1'
to the -File parameter does not exist.
```

This means the **specified PowerShell file is not in that directory**.
It is NOT a Python package failure, an archive-hash mismatch or
an EV-model training result. The new Battery file was committed to
Draft PR #33, not retroactively placed inside the user's previously
downloaded G5 snapshot.

To prevent repeating the CWD mistake, the new
`scripts/bootstrap_battery_v11_from_any_folder.cmd` uses only the
Windows home Documents directory, **never `%CD%`**, and is safe to
start from Downloads or the old G5 console. It:

1. Checks for Git for Windows; no install, resets or old G5 mutation.
2. Creates an **unused, fresh** `HealthCar_Battery_PR33[_N]` directory.
3. Clones the exact private repository's
   `research/battery-v11-final-fit-20261114` branch via HTTPS,
   allowing Git Credential Manager to request authentication.
4. Checks both the branch name and the Battery PowerShell entrypoint
   **before invoking any research test or source fitting**.
5. Runs the verified `-DownloadPublicOriginals` workflow in the
   checked-out project's root directory and preserves the console
   output and explicit non-PASS research status.
6. Stops closed on any network, auth, pinned Python, test, source
   archive or model error.

The repository is **private**, so unauthenticated raw GitHub downloads
and anonymous ZIP fallbacks are not reliable. A user's authenticated
Git session (if available) is required to clone; the script never
asks the user to paste GitHub tokens or upload private source archives.

Five source-only Python tests were added in
`tests/test_bootstrap_battery_v11_windows_source.py`. The exact
launcher was independently exported into the local test replica:
`5 passed in 0.04s`, covering CWD independence, exact branch,
no destructive operations, required file presence and fail-closed
exit behavior. The user-facing `.cmd` CRLF artifact, normalized to LF,
has Git blob SHA-1
`f19e80d71fd4c9d3f877553e8f3909b33e0c1c8f`, matching the
committed PR #33 launcher byte-for-byte after line-ending normalization.

**Execution boundary:** local Linux Python can run these static
guardrail tests but cannot execute the user's Windows 5.1 CMD
environment, authenticate to their private GitHub session or
train on the original 1.5 GB NC2023 tarballs. No claim of a
successful Windows, original-source fit, or independent EV PASS.

## 2026-11-15: Python 3.12 environment auto-repair without touching G5

The user already had previous G5 Windows verification workflows, so
the one-click Battery branch must not assume `py -3.12` is registered
even if a working pinned venv already exists. The first auto-bootstrap
iteration required the Python launcher for a new venv; that could cause
an unnecessary install requirement. **This has been corrected.**

The Windows runner now:

1. Checks whether
   `%LOCALAPPDATA%\\HealthCar-g5-pinned-python312\\Scripts\\python.exe`
   exists. If so, *read-only checks* exact Python 3.12, original
   Battery dependency pins (NumPy 2.3.5, Pandas 2.2.3,
   scikit-learn 1.8.0, SciPy 1.17.0, joblib 1.5.3) and pytest.
2. Reuses this legacy G5 environment **without running pip or changing
   its contents** if the interpreter/packages are fully compatible.
3. Otherwise checks for an existing
   `%LOCALAPPDATA%\\HealthCar-battery-pinned-python312` venv.
   If missing, attempts to create it using an installed/registered
   Python 3.12 launcher (`py -3.12`), or a native `python.exe`
   verified to be 3.12. Python 3.13 is NOT silently substituted.
4. Installs the exact original
   `components/battery/ev_validation/requirements.txt` pins,
   plus pytest, **inside only the new Battery environment** if
   packages are not ready. Failure remains explicit and blocks
   model execution.
5. Performs original freeze selection preflight, the local
   source-only test gate, optional public Figshare download,
   source-specific final-development fitting, and the model/source
   receipt verification in that fixed order.

**Executed verification:** 63/63 source downloader + feature
extraction/scoring regression tests and 5/5 bootstrap source tests
passed in the local offline Python test replicas. An additional 11
live-GitHub-source static checks passed against the actual current
Windows runner and source tests, including read-only G5 reuse before
dedicated fallback and package-pin verification before model fitting.

The exact Windows/PowerShell file has not been run in the user's
console. A GitHub Actions runner failure before assignment is not
a model/test result. This revision still does not assert any
actual NC2023 full-archive download, three-model final fit, or
independent EV failure validation PASS.

The previously distributed `HealthCar_Battery_AUTO_FIX.cmd` remains
compatible: its `git clone --branch
research/battery-v11-final-fit-20261114` obtains the **latest
committed branch files** each time it is launched into a new checkout.
The bootstrap `.cmd` itself does not need a reinstall for this
PowerShell runner improvement.

## 15 November — safe interrupted-download resume (NEW)

The first downloader used exclusive `.part` files and correctly refused
to overwrite incomplete data. That exposed a real usability defect:
once a large (brand1 ~1.2 GB) archive transfer was interrupted, the
next run would stop on the old partial file and could not proceed.

Now `scripts/fetch_battery_nc2023_originals.py` **resumes instead of
discarding a partial archive**:

- Re-hashes the existing partial bytes and checks its size is no
  larger than the original source size.
- Asks the server for precisely `Range: bytes=<existing_size>-`.
  **Requires HTTP 206 and the exact matching
  `Content-Range: bytes start-end/total` response** before appending
  any bytes. If Figshare/CDN ignores Range and answers 200, this
  remains BLOCKED with the existing `.part` intact, never appends
  a full download over a partial prefix.
- Writes continuation bytes with periodic 64 MiB progress messages.
  A completed partial file can be validated without any network call.
- Always verifies **full original byte size and original MD5**, and
  additionally records SHA256, before promoting the file to its
  complete `.tar.gz` name. An altered prefix fails MD5 even when a
  server provides the correct remainder.
- Reuses fully verified original archives with zero network I/O.
  Distinct failure causes such as HTTP 403, malformed Range,
  corrupted source MD5 or unavailable network are included in a
  bounded `BLOCKED.reason` so they are actionable without
  claiming models were trained.

**Actual local pytest (Python 3.13.5, synthetic bytes only):**

```text
python -m pytest -q tests/test_fetch_battery_nc2023_originals.py tests/test_frozen_324_extractor.py tests/test_score_battery_v11_candidate.py tests/test_bootstrap_battery_v11_windows_source.py
77 passed
```

19 download tests cover valid 206, ignored/misreported Range,
damaged prefix, complete partial, simulated connection reset and
retry, archive already present, metadata tampering and explicit
failure reporting. The other 58 tests cover extraction/scoring
and Windows bootstrap **source checks**.

Exact Git blob SHA-1 identities for locally executed downloader source
and tests, confirmed against connected GitHub:
- downloader: `3239d79fb4daa56f2be7283895c480f13f74ccbd`
- downloader tests: `e10995bab5600872845eeff1b8878b6c6170198c`

The earlier docs stating `.part` always blocks a retry are
superseded by this section. **No live Figshare 206 response has
been verified in this environment.** If the server does not honor
Range, the source remains incomplete and the launcher stops safely;
no model or independent EV validation claim is made.

### Final offline rerun — 2026-11-15

The public original downloader now gives every real
`urllib.request.urlopen` call a **90-second inactivity timeout**.
This prevents an indefinitely stalled network read; a partial
`.part` remains available for the safe 206-resume path. The new
network-timeout contract is checked through a fake `urlopen` with
three archive requests; no external HTTP request is made.

Local test command:

```text
python -m pytest -q healthcar_battery_scoring_replica/tests healthcar_bootstrap_test/tests
77 passed in 1.58s
```

This is **77 isolated local tests** (19 downloader, 20
frozen 324-feature extractor, 33 scoring, 5 previously verified
bootstrap guards), not the entire PR #33 Windows integration
suite. The committed latest downloader and tests exactly match
the Git blob hashes calculated from tested local files:

- `a4be6116f48af29f6aff9b4544bf38e88ccef5ca`
- `cedee73f036ed012e7a30ed54674a6eb6b4006d7`

A live Figshare download, subsequent training of the three
development models, and independent adjudicated EV Battery Validation
remain **unexecuted and OPEN**, regardless of these synthetic tests.

## 2026-11-15: disk-space preflight for public source downloads

Before any network connection, the downloader now calculates the number
of original source bytes **still missing**, subtracting existing
verified complete `.tar.gz` archives and the existing byte counts
of resumable `.part` files. It checks available free space on the
destination filesystem against this remainder plus a **512 MiB
reserve**. If there is insufficient space, it raises an actionable
BLOCKED condition before creating or appending a source archive. It
never removes a pre-existing archive or partial to make space.

Three new source tests explicitly exercise insufficient free space
without network requests, all-complete reuse without any additional
disk threshold, and a valid interrupted source for which only missing
bytes count. These tests are **committed but not yet executed on the
user's Windows environment**. The historic 77/84 local regression
counts predate the new final source-cache/space guards; no additional
PASS claim is inferred from committing tests.

The space guard is a conservative minimum for the public source files,
**not** a complete guarantee of enough free disk space for the later
models, extracted intermediate features, Windows Python environment
or operating-system files. Those require additional free space.

## 15 November — Windows bootstrap v3: safely reuse the existing checkout

The earlier user-visible Windows `.cmd` bootstrap always generated a
fresh numbered `HealthCar_Battery_PR33_N` checkout on every retry.
This wasted disk space and obscured which branch copy was current,
especially when Figshare downloads required retries.

The committed updated
`scripts/bootstrap_battery_v11_from_any_folder.cmd` now:

1. Finds a prior `%USERPROFILE%\\Documents\\HealthCar_Battery_PR33`
   checkout, verifies it is Git-managed, on the **exact**
   `research/battery-v11-final-fit-20261114` branch, with the exact
   private repository URL and a completely **clean** working tree,
   including untracked files.
2. If all checks pass, fetches the named branch and permits only a
   **fast-forward-only** merge from FETCH_HEAD. It does **not** reset,
   forcibly checkout, delete local changes, or touch the original
   `HealthCar_G5_fix_20261114` directory.
3. If the existing folder is missing, foreign, on the wrong branch
   or has local edits, creates a **fresh, unused numbered checkout**
   rather than modifying it.
4. If the remote is unreachable or the existing clean branch cannot
   fast-forward, stops closed with a visible error; no model fitting
   is misreported as complete.
5. Verifies the required Battery PowerShell script and branch before
   continuing to the original source checks, tests, downloads,
   fitting, immutable read-only receipt audit and trusted-local
   post-fit execution smoke.

A standalone user-downloadable **v3 ZIP** containing the updated
Windows CMD and a Russian README was built. CRLF-to-LF-normalized
content matches the actual committed Git blob exactly:
`b637e2d916368554e8215cb4d7bd6e9a79c0b215`.

**Test evidence:** The eight bootstrap source-only regression
checks passed on Python 3.13.5, including three new tests for
safe reuse, repo/branch/dirty-tree verification and no destructive
recovery. These were executed together with 79 previous
synthetic downloader, feature-extractor, scoring and post-fit
checks: **87/87 local tests PASS**.
A small local Git experiment also showed that
`git fetch --no-tags origin branch` followed by
`git merge --ff-only FETCH_HEAD` can fast-forward a
shallow single-branch clone. Neither result proves the exact CMD
control flow was executed under Windows PowerShell 5.1.

**Limitations:** No actual Windows execution, original NC2023
archive transfer, full source-specific real-model fitting, or
new independent EV label validation was performed in this
environment. GitHub-hosted tests have previously stopped before
getting a runner; do not convert this local result into a hosted
CI PASS. Keep Battery scientific status OPEN.

## 15 November official primary-source retrieval audit (confirmed original link identities)

The 2023 [Nature Communications publisher article](https://www.nature.com/articles/s41467-023-41226-5)
explicitly distinguishes **private manufacturer raw telemetry** (not
published due to privacy laws) from the **original released processed
charging snippets**. This reproducer uses the latter. It does **not** assert
access to unreleased primary EV BMS packets or new independent EV fault cases.

Three direct original **published processed** source URLs, obtained from
the actual GitHub original frozen source manifest and cross-matched with
the article's official Figshare publication:

| Original processed file | Original published official direct URL | Size | Original MD5 |
| --- | --- | ---: | --- |
| `battery_brand1.tar.gz` | https://ndownloader.figshare.com/files/41520222 | 1191991306 | `8d32af34063c0475587c07f6021861a1` |
| `battery_brand2.tar.gz` | https://ndownloader.figshare.com/files/41519265 | 236920600 | `8e16ac45307edc13630bcf8b833f361e` |
| `battery_brand3.tar.gz` | https://ndownloader.figshare.com/files/41519169 | 55469605 | `038e953f199bc86f356e03c88098df99` |

All three IDs, sizes and hashes match the unchanged original
`data/source_audit/fault_metadata.json` and original v11 freeze. The
official article supports availability at
https://figshare.com/articles/dataset/Realistic_fault_detection_of_Li-ion_battery_via_dynamical_deep_learning_approach/23659323 .
The original authors also published a secondary
[unofficial retrieval fallback mirror](https://disk.pku.edu.cn/link/37D733DF405D8D7998B8F57E4487515A)
in the 2023 paper; any downloaded copy from a mirror must still match
**all three original byte sizes and MD5s** before it may be used.

For an original Windows execution, the already committed frozen
source-verifying script is **not hypothetical**:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_final_windows.ps1 -DownloadPublicOriginals
```

Run that command from the **actual PR #33 branch root**, not the old
`HealthCar_G5_fix_20261114` folder; use the repository's
`scripts/bootstrap_battery_v11_from_any_folder.cmd` when starting from
Downloads or another directory. No source verification/fit has been
executed by the current assistant session because the local Python/
container execution service fails with a runtime ClientError; the
web document fetcher also does not provide the actual tar.gz bytes.
Thus the direct URLs' **published identities are confirmed but live
download speed/MD5, target Windows run and final three saved models
remain unverified**.

As an optional independent cross-check of published dataset identity,
the separately maintained Astrolabe field-data catalogue links
`zhang2023` to this same Figshare dataset; it is **not** independent
fault-labelled EV test data and cannot create a scientific PASS by
reimporting the exact same development vehicles.

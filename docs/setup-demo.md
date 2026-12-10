# Local synthetic demo and reproducibility

RecallTrace is a **localhost-only synthetic demonstration**. Do not put real
customer data in this unauthenticated API. No model weights are committed.

## One-machine setup (Windows PowerShell)

Prerequisites: Python 3.11+, Node 22.12+, npm, Git. Ollama and its model are
optional for the review UI; they are required for live agent inference. Laya is
optional and its priority remains advisory. Check free disk space before
downloading either model. A CPU-only machine may be slow.

From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools
python -m pip install -e ".[dev]"
npm ci --prefix frontend
python -m pytest -q
npm run build --prefix frontend
```

Choose a **new** demo database filename. The command refuses to overwrite an
existing file; use a different name for a new run rather than deleting data.

```powershell
python -m scripts.run_local_demo --database data/demo-local-01.db --serve
```

In a second terminal from the repository root:

```powershell
npm run dev --prefix frontend
```

Open `http://127.0.0.1:5173`. The API is bound to `127.0.0.1:8000`; the UI
proxies `/api` to it. The synthetic seed creates three pending proposals for
clean, harmful, and unknown cases. The seed uses a fake rule provider, **not**
live model output. Approval and rollback work only through the normal human
review gate. `Ctrl+C` stops each process. Do not expose these ports publicly.

To test the real local agent, start Ollama separately, download the chosen
model using its official distribution, and select the same model in the UI.
`granite4.2:8b` is the current default. A first cold inference can exceed the
30-second per-call timeout; a warm call may succeed. A successful smoke check
is not evidence of reliable behavior across tasks.

## Evaluation and optional Laya

The following checks do **not** write the project's normal database:

```powershell
python -m scripts.evaluate_lifecycle
python -m scripts.benchmark_retrieval
python -m scripts.evaluate_laya_operations --without-model
```

The lifecycle dataset is development-only and synthetic. Its labels are
independent of the agent's output—they were written before inference,
but there was no separate human adjudicator. Fake mode is a key-aware evidence
availability control, not an answering-quality study. Live mode is optional:

```powershell
python -m scripts.evaluate_lifecycle --live --case-id return-date --case-id software-two-facts
```

To install and use optional Laya, see [local Laya setup](laya-review.md). After
installing a local checkpoint at `local_models/laya-general`, run:

```powershell
python -m scripts.evaluate_laya_operations --model-dir local_models/laya-general
```

Laya receives aggregate flags plus synthetic operation/domain labels, not raw
memory text. Neither a low priority nor a confident answer authorizes a write.
Development settings must be frozen before the untouched Day 48 holdout run.

## Migration, backup, recovery, and reset

The app applies the current SQLite schema revision (3) at startup. Before upgrading an
existing valuable database, make an online backup to a **new** filename:

```powershell
python -m scripts.database_lifecycle backup --database data/recalltrace.db --destination data/pre-upgrade-01.db
python -m scripts.database_lifecycle migrate --database data/recalltrace.db
python -m scripts.database_lifecycle restore --database data/pre-upgrade-01.db --destination data/restored-01.db
```

Stop writers before switching the app to a restored file. There is no search
index to rebuild: retrieval reads current SQLite versions. Backups and version
history retain forgotten content; reversible forgetting is **not erasure**.
To reset the synthetic demo, choose a new `demo-local-02.db` filename. The
setup command never deletes or silently overwrites the old one.

If Python cannot launch from the activated environment, recreate `.venv` using
an installed Python 3.11+; do not assume a copied virtualenv is portable.
If Ollama is unavailable, the UI's live agent path fails but the synthetic
review and weight-free tests still run. If Laya is unavailable, its advice is
reported unavailable and the deterministic gate remains intact.

## License and data inventory (release checkpoint)

| Item | Current status | Distribution decision |
| --- | --- | --- |
| RecallTrace source | MIT (see [`LICENSE`](../LICENSE)) | Reuse and modification are permitted under the MIT terms; retain the copyright and permission notice. |
| Synthetic fixtures and evaluation labels | Authored for this repository | No real customer or third-party dataset included; document attribution in final release. |
| Granite 4.2 8B through local Ollama | Local Ollama model metadata reports Apache-2.0 | Do not bundle weights; point users to the model's distributor and recheck its terms before release. |
| Local Laya checkpoints | Downloaded model cards declare Apache-2.0 | Do not bundle weights; retain model-card attribution and recheck checkpoint-specific terms. |
| Python/npm packages | Resolved from `pyproject.toml` and `frontend/package-lock.json` | Install separately; audit vulnerabilities and licenses before release. |

This is an inventory, not legal advice or a completed third-party license
audit. The Day 49 release review remains a separate requirement. A new
temporary Python 3.11 virtual environment on this machine installed the
project, passed the backend suite, and seeded a synthetic demo database. A
second machine has not been checked. Its initial bundled `pip` and
`setuptools` failed `pip-audit`; upgrading them as shown above made the local
audit pass. The editable `recalltrace` project itself is not on PyPI and is
listed by `pip-audit` as unaudited. Do not interpret this as a security
certification.

The `dev` extras include `pip-audit`, `ruff`, and `mypy`, so the local checks
match CI:

```powershell
python -m pip install -e '.[dev]'
python -m pip check
python -m pip_audit --local
python -m ruff check src tests scripts
python -m mypy src/recalltrace/api/memory.py src/recalltrace/api/regressions.py `
  src/recalltrace/memory/regressions.py src/recalltrace/memory/regression_lifecycle.py `
  src/recalltrace/memory/regression_schemas.py src/recalltrace/ops/config.py
```

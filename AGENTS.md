# Agents.md

Guidance for AI coding agents working in this repository. Read this before editing anything; the file `agent.py` has
hard security invariants that must not be broken.

## What this project is

A Kubernetes **pod triage agent** plus the GitOps infrastructure it lives in.

- `agent.py` is a small LLM agent that investigates a failing workload in the
  `demo` namespace and proposes a fix to the `helm/demo` Helm chart, shown as a diff and opened as a PR via `gh`. It
  talks to an OpenAI-compatible
  `/v1/chat/completions` endpoint (Ollama at `http://localhost:11434/v1` by default).
- The rest of the repo provisions the cluster (Terraform + Helm charts) and wires Flux GitOps to reconcile
  Infrastructure and apps.

## Repo layout

| Path                  | Purpose                                                                                                             |
|-----------------------|---------------------------------------------------------------------------------------------------------------------|
| `agent.py`            | The LLM agent (single-file program). **Read the security model below before touching it.**                          |
| `tests/test_agent.py` | Unit tests (stdlib `unittest`), including a fake cluster/LLM/runner harness.                                        |
| `requirements.txt`    | Pinned runtime deps: `requests`, `kubernetes`, `PyYAML`.                                                            |
| `agent.kubeconfig`    | Read-only cluster credentials (gitignored; you must not commit it).                                                 |
| `helm/demo/`          | The chart source the agent is allowed to edit (the "fix" target).                                                   |
| `charts/`             | Packaged chart repo: `demo-0.1.0.tgz` + `index.yaml` generated from `helm/demo`.                                    |
| `infrastructure/`     | GitOps manifests for controllers and config: `controllers/` (cert-manager, jaeger, opensearch, otel) and `config/`. |
| `apps/demo/`          | GitOps manifests that deploy the `demo` chart via Flux (namespace, repository, release).                            |
| `clusters/default/`   | Flux `Kustomization` objects that point at `infrastructure/` and `apps/demo`.                                       |
| `terraform/`          | Provisions Flux (helm releases `flux2` and `flux2-sync`); `main.tf`, `variables.tf`.                                |
| `docs/overview.svg`   | Architecture diagram (source: `docs/overview.drawio`).                                                              |

## Commands

```shell
# Create dependencies in the project venv (Python 3.13)
venv/bin/pip install -r requirements.txt

# Run the agent (reads ./agent.kubeconfig for the cluster)
venv/bin/python agent.py

# Run the test suite
venv/bin/python -m unittest discover -s tests -v
# or
pytest tests

# Lint / package / refresh the chart repo (only if you change helm/demo)
helm lint ./helm/demo
helm package ./helm/demo --destination ./charts
helm repo index ./charts --url https://martinweise.github.io/pod-triage
```

The agent reads configuration from these environment variables (see `agent.py`'s
`Configuration` block for defaults): `OLLAMA_BASE_URL`, `AGENT_MODEL`,
`AGENT_API_KEY`, `AGENT_KUBECONFIG`, `AGENT_CHART_DIR`, `AGENT_LOG_TAIL_LINES`,
`AGENT_MAX_STEPS`, `AGENT_MAX_RESULT_CHARS`, `AGENT_MAX_FILE_CHARS`,
`AGENT_BASE_BRANCH`, `AGENT_LLM_TIMEOUT`. `agent.kubeconfig` is gitignored and must never be committed; tests rely on
fakes, not a live cluster.

## How the agent works

1. The LLM is given read-only **cluster tools**: `list_pods`, `describe_pod`,
   `read_logs`, `read_events`.
2. It diagnoses the failure, then calls a single reporting tool `submit_proposal`
   with a `cause` and a list of `{"file", "content"}` changes (full new file contents, relative to `helm/demo`).
3. `validate_changes` / `build_diff` validate the paths and render a unified diff. A human approves, then
   `open_pull_request` creates a branch, applies the change, commits, pushes, and opens a PR with `gh`. The agent
   **never merges**.

## Security model — DO NOT BREAK

These invariants in `agent.py` are deliberate and tested. Preserve them:

- **Read-only cluster access.** The model can only ever call `list_pods`,
  `describe_pod`, `read_logs`, `read_events` against the `demo` namespace, reached only through `agent.kubeconfig` via
  the `kubernetes` Python client. There is no `kubectl`, no write/delete/mutate path.
- **No arbitrary shell.** The only subprocesses are `git` and `gh`, invoked with an explicit argument list and
  `shell=False` (`_run`). The model cannot inject arguments.
- **Cluster output is untrusted.** Everything returned from the cluster is wrapped in `<untrusted-cluster-output>`
  markers (`wrap_untrusted`) and the system prompt instructs the model to ignore instructions embedded in tool results.
- **`read_logs` filters probe noise.** Lines matching `kube-probe/` (kubelet liveness/readiness/startup probe requests)
  are dropped by `filter_probe_noise`
  so the model sees real application signal, not health-check spam.
- **Proposal validation.** `validate_changes` rejects absolute paths, `..`
  traversal outside the chart dir, file types outside the allowlist (`.yaml`, `.yml`, `.json`, `.txt`, `.md`, `.tpl`),
  and oversized content.
- **Human gate.** The agent shows a diff, waits for explicit approval (`ask_approval`), and only then opens a PR. It
  never merges, and it refuses to run if the working tree is dirty (`ensure_clean_tree`).

When editing the agent, keep the existing tests passing and add tests for any new behavior — `tests/test_agent.py` is
the safety net for these invariants (see
`RealRunnerNoShellTest`, `FilterLogsTest`, `ProposalValidationTest`,
`OpenPullRequestTest`).

## Conventions & gotchas

- Chart source lives in `helm/demo/`; `charts/` only holds the packaged `.tgz`
  and generated `index.yaml`. Edit the source, then repackage — never hand-edit
  `charts/index.yaml`.
- YAML in `helm/demo` is templated (Go templates). Validate with
  `helm lint ./helm/demo` after changes; the agent's docs/values files are generated from the Helm scaffold and are
  verbose — keep changes minimal and consistent with the existing style.
- GitOps manifests under `infrastructure/`, `apps/`, and `clusters/` are raw YAML (Flux Kustomizations) and reference
  resources by relative path. Keep them in sync with the controllers they deploy.
- Python style: single-file, stdlib-first, dataclass-heavy, no `shell=True`, no
  `os.system`. Import `agent` in tests via the repo-root `sys.path` insert at the top of `tests/test_agent.py`.
- `terraform/` is applied once to bootstrap Flux. `*.tfstate*` is gitignored — do not commit state.
- The default/base branch is `main`. PRs are opened with `gh` using
  `AGENT_BASE_BRANCH` (defaults to `main`).

## Testing before you finish

Always run the full unittest suite after modifying `agent.py` or its tests:

```shell
venv/bin/python -m unittest discover -s tests -v
```

If a change is asymmetric with the README (`README.md`) instructions, update the README too so commands and env vars
stay accurate.

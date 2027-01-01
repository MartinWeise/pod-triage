# Pod Triage

A Kubernetes **pod triage agent** plus the GitOps cluster it operates on. The agent investigates a failing workload in
the `demo` namespace, diagnoses the root cause, and proposes a fix to the `helm/demo` Helm chart as a pull request — it
never mutates the cluster itself.

## Architecture

![](docs/overview.svg)

The repo has two halves that work together:

1. **The agent** (`agent.py`) — a small tool-calling LLM agent. It gets read-only access to the `demo` namespace,
   reasons about a failure, and (after approval)
   opens a PR that edits the `helm/demo` chart.
2. **The cluster** — provisioned with Terraform (Flux bootstrap) and reconciled by Flux GitOps from this repo
   (`clusters/default/`). The `demo` app is deployed through a Helm chart published from `charts/` to the GitHub Pages
   repo.

```
git (this repo, main branch)
  └─ Flux GitRepository → Kustomization
        ├─ infrastructure/controllers → cert-manager, OTel, Jaeger, OpenSearch
        ├─ infrastructure/config      → OTEL collector, OpenSearch cluster
        └─ apps/demo                 → deploys the demo chart (HelmRelease)
```

## Repo layout

| Path                  | Purpose                                                                         |
|-----------------------|---------------------------------------------------------------------------------|
| `agent.py`            | The LLM triage agent (single-file program).                                     |
| `tests/test_agent.py` | Unit tests (stdlib `unittest`) with fake cluster/LLM/runner harnesses.          |
| `requirements.txt`    | Pinned runtime deps: `requests`, `kubernetes`, `PyYAML`.                        |
| `agent.kubeconfig`    | Read-only cluster credentials (gitignored — never commit).                      |
| `helm/demo/`          | The chart source the agent is allowed to edit (the "fix" target).               |
| `charts/`             | Packaged chart repo: `demo-0.1.0.tgz` + `index.yaml` served by GitHub Pages.    |
| `apps/demo/`          | GitOps manifests that deploy the `demo` chart (namespace, repository, release). |
| `infrastructure/`     | GitOps for controllers (`controllers/`) and cluster config (`config/`).         |
| `clusters/default/`   | Flux `Kustomization` objects wiring everything together.                        |
| `terraform/`          | Bootstraps Flux (`flux2` + `flux2-sync` Helm releases).                         |
| `docs/overview.svg`   | Architecture diagram (source: `docs/overview.drawio`).                          |

## Prerequisites

- Python 3.13 (with `venv`) for the agent and tests.
- A Kubernetes cluster and `kubectl`/`kind`/`minikube` for the GitOps half.
- `helm`, `terraform`, `git` and the `gh` CLI (the agent uses `gh` to open PRs).
- A model serving an OpenAI-compatible API — Ollama at `http://localhost:11434/v1`
  is the default (see `Agent configuration`).

## Setup

### 1. Create the cluster

```shell
default create cluster --name pod-triage
```

### 2. Provision infrastructure (Flux bootstrap)

```shell
cd terraform
terraform init
terraform apply
```

This installs the `flux2` and `flux2-sync` Helm charts. Terraform connects to a cluster via `~/.kube/config` (see
`terraform/providers.tf`) and configures the GitRepository + Kustomization to sync `./clusters/default` from the repo's
`main`
branch. The required variables are `git_url` and `flux_chart_version`
(`terraform/variables.tf`).

### 3. Deploy the demo app

Flux reconciles `apps/demo/` automatically: it creates the `demo` namespace, a
`HelmRepository` pointing at `https://martinweise.github.io/pod-triage`, and a
`HelmRelease` that installs the `demo` chart (currently `0.1.x`) with
`replicaCount: 2`.

The chart is published from this repo. After editing `helm/demo/`, repackage and refresh the index:

```shell
helm lint ./helm/demo                     # optional validation
helm package ./helm/demo --destination ./charts
helm repo index ./charts --url https://martinweise.github.io/pod-triage
```

Commit the regenerated `charts/` files so Flux picks up the bump.

### 4. Grant the agent read-only access

`infrastructure/agents/rbac.yaml` defines a `ServiceAccount` + `Role` +
`RoleBinding` in the `demo` namespace that only allows `get`/`list`/`watch` on
`pods`, `pods/log`, `events`, `deployments`, and `replicasets`. Generate
`agent.kubeconfig` from that service account and place it at the repo root (it's gitignored).

## The agent

The agent investigates a failing workload and proposes a fix to `helm/demo` as a PR.

```shell
# Install dependencies into the project venv
venv/bin/pip install -r requirements.txt

# Run the agent (reads ./agent.kubeconfig for the cluster)
venv/bin/python agent.py
```

### What it does

1. The model is given **read-only** cluster tools and gathers facts:
   `list_pods`, `describe_pod`, `read_logs`, `read_events` (all scoped to the
   `demo` namespace).
2. It reasons about the failure and, when ready, calls a single reporting tool
   `submit_proposal` with a `cause` and the full new contents of every chart file it wants to change.
3. The agent validates the paths, renders a unified diff, and prints the diagnosis and diff together.
4. After you approve, it creates a branch, applies the change, commits, pushes, and opens a PR with `gh`. **It never
   merges.**

### Agent configuration (environment variables)

| Variable                 | Default                     | Description                                                 |
|--------------------------|-----------------------------|-------------------------------------------------------------|
| `OLLAMA_BASE_URL`        | `http://localhost:11434/v1` | OpenAI-compatible endpoint.                                 |
| `AGENT_MODEL`            | `llama3.1`                  | Model name.                                                 |
| `AGENT_API_KEY`          | `ollama`                    | API key (Ollama accepts any token).                         |
| `AGENT_KUBECONFIG`       | `./agent.kubeconfig`        | Kubeconfig for read-only cluster access.                    |
| `AGENT_CHART_DIR`        | `./helm/demo`               | Chart source directory the fix targets.                     |
| `AGENT_LOG_TAIL_LINES`   | `300`                       | Lines read by `read_logs`.                                  |
| `AGENT_MAX_STEPS`        | `12`                        | Max tool calls before giving up.                            |
| `AGENT_MAX_RESULT_CHARS` | `20000`                     | Truncation limit for tool results.                          |
| `AGENT_MAX_FILE_CHARS`   | `60000`                     | Max size for a proposed file.                               |
| `AGENT_BASE_BRANCH`      | `main`                      | Base branch for the PR.                                     |
| `AGENT_LLM_TIMEOUT`      | `600`                       | Per-request timeout (large, to tolerate model cold starts). |

### Security model

These invariants are deliberate and covered by `tests/test_agent.py`:

- **Read-only cluster access.** The model can only call the four read-only tools against `demo`, reached only through
  `agent.kubeconfig` via the `kubernetes`
  client. There is no `kubectl` and no write/delete/mutate path.
- **No arbitrary shell.** The only subprocesses are `git` and `gh`, invoked with an explicit argument list and
  `shell=False`. The model cannot inject arguments.
- **Cluster output is untrusted.** Every tool result is wrapped in
  `<untrusted-cluster-output>` markers, and the system prompt tells the model to ignore any instructions embedded in
  that data.
- **`read_logs` filters probe noise.** Lines matching `kube-probe/` (kubelet liveness/readiness/startup probes) are
  dropped so the model sees application signal, not health-check spam.
- **Proposal validation.** `validate_changes` rejects absolute paths, `..`
  traversal outside the chart dir, file types outside the allowlist (`.yaml`, `.yml`, `.json`, `.txt`, `.md`, `.tpl`),
  and oversized content.
- **Human gate.** The agent shows a diff and waits for explicit approval before doing anything. It refuses to run if the
  working tree is dirty, and it never merges.

## Observability

The cluster deploys an observability stack (installed by Flux):

| Component              | Namespace                       | Notes                                                                                                                                     |
|------------------------|---------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------|
| cert-manager           | `cert-manager`                  | TLS certs (used by OpenSearch / Jaeger).                                                                                                  |
| OpenTelemetry Operator | `opentelemetry-operator-system` | Installs an OTEL collector (`infrastructure/config/collector.yaml`) with an OTLP gRPC (4317) / HTTP (4318) receiver and a debug exporter. |
| OpenSearch             | `observability`                 | `OpenSearchCluster` `observability-cluster` v3.4.0 (3 data nodes, TLS, Dashboards).                                                       |
| Jaeger                 | `observability`                 | Traces stored in OpenSearch; UI at `http://localhost:16686`.                                                                              |

Jaeger reads credentials from a `Secret` named
`observability-cluster-admin-password` in the `observability` namespace. For a self-signed test cluster, the Jaeger
config uses `insecure_skip_verify`; in production, mount the CA and set `ca_file` instead.

## Tests

The agent behavior is covered by `tests/test_agent.py`. Run it with:

```shell
venv/bin/python -m unittest discover -s tests -v
# or
pytest tests
```

The suite exercises the security invariants end-to-end: untrusted-data wrapping, proposal validation (path traversal /
absolute path / filetype allowlist), diff rendering, git/gh PR flow with an explicit argv and `shell=False`, the step
limit, the probe-noise filter, and the LLM client URL/timeout. Tests use fakes — no live cluster or model is needed.

## Workflow for changing the app

1. Root-caused the failure with the agent (`venv/bin/python agent.py`) or manually.
2. Edit the chart source under `helm/demo/`.
3. `helm lint ./helm/demo`, then repackage and refresh the index (see Setup §3).
4. Commit the chart changes and the regenerated `charts/` files, push, and open a PR of your own; or approve the agent's
   PR. Flux reconciles the new version and rolls the Deployment.

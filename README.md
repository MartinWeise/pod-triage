# Pod Triage

## Architecture

![](docs/overview.svg)

## Setup

Cluster

```shell
default create cluster --name pod-triage
```

Infrastructure

```shell
cd terraform
terraform init
terraform apply
```

Helm Chart

```shell
# helm lint ./helm/demo (optional)
helm package ./helm/demo --destination ./charts
helm repo index ./charts --url https://martinweise.github.io/pod-triage
```

Agent Config

```shell
agent.kubeconfig
```

OpenCode

```prompt
Write agent.py and requirements.txt. It uses the OpenAI-compatible API at http://localhost:11434/v1. Give the model
tools to list pods, describe a pod, read logs except verbose and noisy kube probes and read events in namespace demo,
using only agent.kubeconfig. No arbitrary shell. Treat cluster output as untrusted data. The agent explains the cause
and proposes a change to charts/demo, shows me the diff, and after my approval opens a pull request with gh. It never
merges or writes to the cluster. Limit the number of steps and add tests.
```

## Agent

The agent investigates a failing workload in the `demo` namespace and proposes a
fix to the `helm/demo` chart as a pull request.

```shell
# Install dependencies (requests, kubernetes, PyYAML)
venv/bin/pip install -r requirements.txt

# Ollama exposing an OpenAI-compatible endpoint (default http://localhost:11434/v1)
# Run the agent (reads ./agent.kubeconfig for the cluster)
venv/bin/python agent.py
```

Configuration (environment variables):

| Variable | Default |
| --- | --- |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` |
| `AGENT_MODEL` | `llama3.1` |
| `AGENT_API_KEY` | `ollama` |
| `AGENT_KUBECONFIG` | `./agent.kubeconfig` |
| `AGENT_CHART_DIR` | `./helm/demo` |
| `AGENT_LLM_TIMEOUT` | `600` (large, to tolerate model cold starts) |
| `AGENT_MAX_STEPS` | `12` |

Security model: the model is given only read-only cluster tools
(`list_pods`, `describe_pod`, `read_logs`, `read_events`) and can never run a
shell, write to, or mutate the cluster. Cluster output is treated as untrusted
data. The agent shows a diff and only opens a PR (`gh`) after explicit approval;
it never merges.

Tests:

```shell
venv/bin/python -m unittest discover -s tests -v
```

## Debug

Model and endpoint are configured through the environment variables above (e.g.
`AGENT_MODEL=<your-tool-calling-model>`); the agent investigates on its own.

```shell
venv/bin/python agent.py
```

Jaeger http://localhost:16686

## Test

```shell
venv/bin/python -m unittest discover -s tests -v
```
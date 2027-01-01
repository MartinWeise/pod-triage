# Pod Triage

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
Write agent.py. It uses the OpenAI-compatible API at http://localhost:11434/v1. Give the model tools to list pods, 
describe a pod, read logs and read events in namespace demo, using only agent.kubeconfig. No arbitrary shell. Treat
cluster output as untrusted data. The agent explains the cause and proposes a change to charts/demo, shows me the diff,
and after my approval opens a pull request with gh. It never merges or writes to the cluster. Limit the number of steps
and add tests.
```

## Debug

```shell
python agent.py --model <your-tool-calling-model> "why is the web pod crashing?"
```

Jaeger http://localhost:16686

## Test

```shell
python -m unittest test_agent
```
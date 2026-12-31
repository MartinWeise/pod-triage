# Pod Triage

## Setup

Cluster

```shell
kind create cluster --name pod-triage
```

Infrastructure

```shell
cd infrastructure
terraform init
terraform apply
```

## Helm

Push

```shell
# helm lint ./helm/demo (optional)
helm package ./helm/demo --destination ./charts
helm push ./charts/demo-0.1.0.tgz oci://ghcr.io/martinweise/pod-triage
helm repo index ./charts --url https://martinweise.github.io/pod-triage
```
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

## Helm

Push

```shell
# helm lint ./helm/demo (optional)
helm package ./helm/demo --destination ./charts
helm repo index ./charts --url https://martinweise.github.io/pod-triage
```
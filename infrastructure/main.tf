resource "helm_release" "flux" {
  name             = "flux2"
  repository       = "https://fluxcd-community.github.io/helm-charts"
  chart            = "flux2"
  version          = var.flux_chart_version
  namespace        = "flux-system"
  create_namespace = true
}

resource "helm_release" "flux_sync" {
  name       = "flux-system"
  repository = "https://fluxcd-community.github.io/helm-charts"
  chart      = "flux2-sync"
  namespace  = helm_release.flux.namespace

  values = [yamlencode({
    gitRepository = {
      spec = {
        url      = var.git_url
        interval = "1m"
        ref      = { branch = "main" }
      }
    }
    kustomization = {
      spec = {
        path     = "./clusters/my-cluster"
        interval = "10m"
        prune    = true
      }
    }
  })]

  depends_on = [helm_release.flux]
}

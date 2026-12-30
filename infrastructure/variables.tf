variable "flux_chart_version" {
  description = "chart version"
  type        = string
  default     = null
}

variable "git_url" {
  description = "Git repo to sync, e.g. https://github.com/org/repo"
  type        = string
  default     = ""
}

variable "region" {
  description = "Région GCP"
  type        = string
  default     = "europe-west1"
}

variable "billing_account" {
  description = "ID du compte de facturation (Billing Account ID)"
  type        = string
}

variable "org_id" {
  description = "ID de l'organisation GCP (optionnel)"
  type        = string
  default     = null
}

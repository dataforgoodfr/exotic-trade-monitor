variable "mb_session_secret" {
  type        = string
  description = "secret de chiffrement des sessions metabase."
  sensitive   = true
}

variable "mb_encryption_secret" {
  type        = string
  description = "secret de chiffrement de la config metabase."
  sensitive   = true
}

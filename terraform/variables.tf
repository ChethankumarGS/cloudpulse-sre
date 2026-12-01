variable "region" {
  description = "AWS region"
  type        = string
  default     = "ap-south-1"
}

variable "name" {
  description = "Name prefix for all resources"
  type        = string
  default     = "cloudpulse"
}

variable "vpc_cidr" {
  description = "CIDR block of the VPC"
  type        = string
  default     = "10.20.0.0/16"
}

variable "azs" {
  description = "Availability zones (two are used)"
  type        = list(string)
  default     = ["ap-south-1a", "ap-south-1b"]
}

variable "db_username" {
  description = "PostgreSQL master username"
  type        = string
  default     = "cloudpulse"
}

variable "db_password" {
  description = "PostgreSQL master password (pass via TF_VAR_db_password, never commit it)"
  type        = string
  sensitive   = true
}

variable "alert_email" {
  description = "Email subscribed to the alert topic"
  type        = string
}

variable "node_instance_types" {
  description = "EKS worker instance types"
  type        = list(string)
  default     = ["t3.medium"]
}

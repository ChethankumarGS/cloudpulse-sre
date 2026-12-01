variable "name" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "private_subnet_ids" {
  type = list(string)
}

variable "allowed_sg_ids" {
  description = "Security groups allowed to reach PostgreSQL on 5432"
  type        = list(string)
}

variable "username" {
  type = string
}

variable "password" {
  type      = string
  sensitive = true
}

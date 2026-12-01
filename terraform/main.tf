provider "aws" {
  region = var.region
}

module "network" {
  source   = "./modules/network"
  name     = var.name
  vpc_cidr = var.vpc_cidr
  azs      = var.azs
}

module "database" {
  source             = "./modules/database"
  name               = var.name
  vpc_id             = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
  allowed_sg_ids     = [module.eks.node_security_group_id]
  username           = var.db_username
  password           = var.db_password
}

module "eks" {
  source              = "./modules/eks"
  name                = var.name
  vpc_id              = module.network.vpc_id
  private_subnet_ids  = module.network.private_subnet_ids
  node_instance_types = var.node_instance_types
}

module "alerting" {
  source         = "./modules/alerting"
  name           = var.name
  alert_email    = var.alert_email
  db_instance_id = module.database.instance_id
  cluster_name   = module.eks.cluster_name
}

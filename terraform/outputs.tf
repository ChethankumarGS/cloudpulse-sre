output "vpc_id" {
  value = module.network.vpc_id
}

output "db_endpoint" {
  value = module.database.endpoint
}

output "cluster_name" {
  value = module.eks.cluster_name
}

output "alert_topic_arn" {
  value = module.alerting.topic_arn
}

output "project_id" {
  value = google_project.project.project_id
}

output "setup_url" {
  description = "URL pour configurer l'écran de consentement OAuth"
  value       = "https://console.cloud.google.com/apis/credentials/consent?project=${google_project.project.project_id}"
}

output "credentials_url" {
  description = "URL pour créer le Client ID OAuth 2.0"
  value       = "https://console.cloud.google.com/apis/credentials?project=${google_project.project.project_id}"
}

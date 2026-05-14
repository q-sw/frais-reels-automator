terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }
}

provider "google" {
  region = var.region
}

resource "random_id" "project_suffix" {
  byte_length = 4
}

# Création du projet GCP
resource "google_project" "project" {
  name            = "Frais Réels Automator"
  project_id      = "frais-reels-automator-${random_id.project_suffix.hex}"
  billing_account = var.billing_account
  org_id          = var.org_id
}

# Activation de l'API Google Calendar
resource "google_project_service" "calendar_api" {
  project = google_project.project.project_id
  service = "calendar.googleapis.com"

  disable_on_destroy = false
}

# Activation de l'API OAuth (nécessaire pour la console)
resource "google_project_service" "oauth_api" {
  project = google_project.project.project_id
  service = "iam.googleapis.com"

  disable_on_destroy = false
}

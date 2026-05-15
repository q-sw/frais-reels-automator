# Frais Réels Automator

Ce projet permet de calculer automatiquement le nombre de jours travaillés (au bureau ou en télétravail), les jours de congés et les frais de transport/télétravail déductibles en croisant vos justificatifs d'achat SNCF (PDF) et votre calendrier Google.

## Pourquoi ce projet ?

En tant qu'**ingénieur SRE / DevOps**, l'automatisation du "toil" (les tâches répétitives sans valeur ajoutée) est au cœur de mes principes. Pourtant, chaque année, la déclaration d'impôts restait une corvée manuelle fastidieuse :
*   Parcourir le calendrier pour compter les jours de congés.
*   Ouvrir chaque PDF de billet de train un par un pour remplir un fichier Excel.
*   Calculer manuellement les frais kilométriques et les frais de télétravail.

Cette année, j'ai décidé d'appliquer mes principes professionnels à ma vie personnelle. Grâce au développement de l'IA, ce projet qui me semblait complexe lors de mes tentatives passées a pu être réalisé de manière robuste et rapide. Ce qui prenait des heures de saisie manuelle est désormais automatisé en quelques secondes, avec une précision financière garantie (via le type `Decimal`).

## Fonctionnement

1.  `sncf_extract.py` : Analyse récursivement vos PDF SNCF pour extraire les dates de voyage et les prix, générant un fichier CSV propre.
2.  `working_day.py` : 
    *   Interroge l'API Google Calendar (Calendrier personnel ou partagé).
    *   Identifie automatiquement les jours fériés français.
    *   Croise les données pour déterminer l'état de chaque jour ouvré (Bureau, Télétravail, Congés ou Férié).
    *   Calcule les frais réels (Train) ou les frais kilométriques selon les barèmes officiels ([Service-Public](https://www.service-public.gouv.fr/particuliers/actualites/A14686) / [Impots.gouv](https://www.impots.gouv.fr/particulier/frais-de-transport)).
    *   Calcule les frais de télétravail selon le forfait fiscal ([Impots.gouv](https://www.impots.gouv.fr/particulier/questions/comment-declarer-mes-frais-engages-au-titre-du-teletravail-domicile-en-2020) / [Service-Public](https://entreprendre.service-public.gouv.fr/actualites/A18043)).
    *   Calcule les frais de repas selon le forfait 2025 ([Impots.gouv](https://www.impots.gouv.fr/particulier/frais-de-repas)).

## Installation

### Pré-requis (NixOS)
Si vous êtes sous NixOS, profitez d'un environnement reproductible :
```bash
nix develop
```

### Pré-requis (Autres OS)
Utilisez un environnement virtuel Python standard :
```bash
python -m venv venv
source venv/bin/activate  # ou venv\Scripts\activate sur Windows
pip install -r requirements.txt
```

## Configuration

### 1. Paramètres locaux (`config.yaml`)
Adaptez le fichier à votre situation :
*   `pdf.directory` : Chemin vers vos justificatifs.
*   `office_presence.method` : `sncf`, `calendar` ou `manual`.
*   `calendar.holiday_keyword` : Le mot-clé pour vos congés (ex: "Congés Quentin").
*   `mileage_expenses` : Paramètres de votre véhicule (puissance fiscale, électrique ou non).
*   `remote_work_expenses` : Paramètres pour le télétravail (forfait journalier et plafond).

### 2. Google Calendar API

#### Option A : Automatisation via Terraform (Recommandé pour SRE)
Si vous avez `terraform` installé, vous pouvez provisionner le projet et activer les APIs automatiquement :
```bash
cd terraform
terraform init
terraform apply -var="billing_account=VOTRE_ID_FACTURATION"
```
En sortie, Terraform vous fournira les URLs directes pour finaliser la configuration OAuth sur la console Google.

#### Option B : Configuration Manuelle
1.  Allez sur la [Google Cloud Console](https://console.cloud.google.com/).
2.  Créez un projet nommé "Frais Réels Automator".
3.  Activez la **Google Calendar API**.
4.  Configurez l'écran de consentement OAuth (ajoutez votre email dans les **Test Users**).
5.  Créez des identifiants **OAuth client ID** (type "Desktop App").
6.  Téléchargez le fichier JSON, renommez-le en `credentials.json` et placez-le à la racine du projet.

## Utilisation

L'analyse complète se lance via :
```bash
python working_day.py
```
*(Si le CSV n'existe pas, le script lancera automatiquement `sncf_extract.py` pour vous).*

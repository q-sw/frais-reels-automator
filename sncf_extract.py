import os
import pdfplumber
import pandas as pd
import re
import logging
import yaml

# Désactiver les avertissements de pdfminer
logging.getLogger("pdfminer").setLevel(logging.ERROR)

def load_config():
    with open("config.yaml", "r") as f:
        return yaml.safe_load(f)

def extract_pdf_data():
    config = load_config()
    dossier_pdf = config['pdf']['directory']
    output_csv = config['pdf']['output_csv']
    
    donnees_extraites = []

    if not os.path.exists(dossier_pdf):
        print(f"Erreur : Le dossier {dossier_pdf} n'existe pas.")
        return

    print(f"Extraction des PDF depuis {dossier_pdf} (incluant les sous-dossiers)...")

    # Parcourir récursivement pour trouver les PDF dans les sous-dossiers (ex: 2025_01, 2025_02, etc.)
    for root, dirs, files in os.walk(dossier_pdf):
        for fichier in files:
            if fichier.endswith(".pdf"):
                chemin_complet = os.path.join(root, fichier)

                try:
                    with pdfplumber.open(chemin_complet) as pdf:
                        page = pdf.pages[0]
                        texte = page.extract_text()

                        # Regex pour le montant
                        match_montant = re.search(r"Montant total \(TTC\) : ([\d,.]+)", texte)
                        
                        # Regex pour la date (on privilégie la date de voyage "Aller DD/MM/YYYY")
                        match_date = re.search(r"Aller (\d{2}/\d{2}/\d{4})", texte)
                        if not match_date:
                            # Fallback sur la première date trouvée si "Aller" n'est pas présent
                            match_date = re.search(r"(\d{2}/\d{2}/\d{4})", texte)

                        if match_date and match_montant:
                            donnees_extraites.append({
                                "Fichier_source": chemin_complet,
                                "date": match_date.group(1),
                                "prix": match_montant.group(1)
                            })
                            # print(f"Trouvé: {match_date.group(1)} - {match_montant.group(1)}€")
                except Exception as e:
                    print(f"Erreur lors de la lecture de {fichier}: {e}")

    if donnees_extraites:
        df = pd.DataFrame(donnees_extraites)
        df.to_csv(output_csv, index=False, encoding="utf-8-sig", sep=";")
        print(f"Extraction terminée ! {len(donnees_extraites)} billets trouvés. Résultats dans {output_csv}")
    else:
        print("Aucune donnée extraite.")

if __name__ == "__main__":
    extract_pdf_data()

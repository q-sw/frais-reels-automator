import datetime
import os.path
import sys
import yaml
import pandas as pd
import holidays
from decimal import Decimal, ROUND_HALF_UP
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Configuration
SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]

def load_config(config_path="config.yaml"):
    """Charge la configuration depuis le fichier YAML spécifié."""
    if not os.path.exists(config_path):
        print(f"Erreur: Le fichier de configuration '{config_path}' est introuvable.")
        sys.exit(1)
    with open(config_path, "r") as f:
        return yaml.safe_load(f)

def get_calendar_service():
    """Authentifie l'utilisateur et retourne le service Google Calendar."""
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists("credentials.json"):
                print("Erreur: Le fichier 'credentials.json' est manquant.")
                return None
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as token:
            token.write(creds.to_json())
    return build("calendar", "v3", credentials=creds)

def get_calendar_id(service, target_name):
    """Retourne l'ID du calendrier correspondant au nom cible."""
    if target_name == "primary":
        return "primary"
    
    try:
        calendar_list = service.calendarList().list().execute()
        for entry in calendar_list.get("items", []):
            if entry.get("summary") == target_name:
                return entry.get("id")
    except HttpError as error:
        print(f"Erreur lors de la récupération des calendriers : {error}")
    
    return "primary"

def fetch_events_as_days(service, calendar_id, start_date, end_date, keyword):
    """Récupère les jours correspondants à un mot-clé dans le calendrier."""
    days = set()
    if not keyword: return days
    
    try:
        events_result = service.events().list(
            calendarId=calendar_id,
            timeMin=start_date.isoformat() + "T00:00:00Z",
            timeMax=end_date.isoformat() + "T23:59:59Z",
            singleEvents=True,
            orderBy="startTime",
            q=keyword,
        ).execute()
        
        for event in events_result.get("items", []):
            is_all_day = "date" in event["start"]
            start_str = event["start"].get("date") or event["start"].get("dateTime")[:10]
            end_str = event["end"].get("date") or event["end"].get("dateTime")[:10]
            start_dt = datetime.datetime.strptime(start_str, "%Y-%m-%d").date()
            end_dt = datetime.datetime.strptime(end_str, "%Y-%m-%d").date()
            
            curr = start_dt
            while curr < end_dt if is_all_day else curr <= end_dt:
                days.add(curr.strftime("%Y-%m-%d"))
                curr += datetime.timedelta(days=1)
    except HttpError as error:
        print(f"Erreur lors de la récupération des événements ({keyword}) : {error}")
        
    return days

def load_office_days(config, service, calendar_id, start_date, end_date):
    """Détermine les jours de bureau selon la méthode choisie dans la config."""
    presence_cfg = config.get('office_presence', {})
    method = presence_cfg.get('method', 'sncf')
    
    if method == "sncf":
        csv_path = config['pdf']['output_csv']
        if not os.path.exists(csv_path):
            print(f"Fichier {csv_path} manquant. Lancement de l'extraction SNCF...")
            try:
                import sncf_extract
                sncf_extract.extract_pdf_data()
            except ImportError:
                print("Erreur : Impossible de trouver sncf_extract.py")
                return set()

        office_days = set()
        if os.path.exists(csv_path):
            df = pd.read_csv(csv_path, sep=";")
            for date_str in df["date"].dropna().unique():
                try:
                    dt = datetime.datetime.strptime(date_str, "%d/%m/%Y")
                    office_days.add(dt.strftime("%Y-%m-%d"))
                except ValueError: continue
        return office_days
    
    elif method == "calendar":
        keyword = presence_cfg.get('calendar_keyword', 'Bureau')
        print(f"Recherche des jours de bureau via le mot-clé : '{keyword}'")
        return fetch_events_as_days(service, calendar_id, start_date, end_date, keyword)
    
    elif method == "manual":
        return set(presence_cfg.get('manual_dates', []))
    
    return set()

def load_train_expenses(csv_path):
    """Calcule le montant total des billets de train depuis le CSV avec précision Decimal."""
    total = Decimal('0.00')
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path, sep=";")
        for prix_str in df["prix"].dropna():
            try:
                # Gestion du format français (16,10 -> 16.10)
                clean_prix = str(prix_str).replace(",", ".").strip()
                total += Decimal(clean_prix)
            except Exception:
                continue
    return total

def calculate_mileage_expenses(distance, horsepower, is_electric):
    """Calcule le montant des frais kilométriques selon le barème fiscal (précision Decimal)."""
    bareme = {
        3: (Decimal('0.529'), Decimal('0.316'), Decimal('1065'), Decimal('0.370')),
        4: (Decimal('0.606'), Decimal('0.340'), Decimal('1330'), Decimal('0.407')),
        5: (Decimal('0.636'), Decimal('0.357'), Decimal('1395'), Decimal('0.427')),
        6: (Decimal('0.665'), Decimal('0.374'), Decimal('1457'), Decimal('0.447')),
        7: (Decimal('0.697'), Decimal('0.394'), Decimal('1515'), Decimal('0.470'))
    }
    hp = min(max(int(horsepower), 3), 7)
    c1, c2, f2, c3 = bareme[hp]
    
    dist_dec = Decimal(str(distance))
    if dist_dec <= 5000:
        amount = dist_dec * c1
    elif dist_dec <= 20000:
        amount = (dist_dec * c2) + f2
    else:
        amount = dist_dec * c3
        
    if is_electric:
        amount *= Decimal('1.20')
        
    return amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

def calculate_remote_work_expenses(remote_days, daily_rate, annual_cap):
    """Calcule le montant forfaitaire des frais de télétravail."""
    rate = Decimal(str(daily_rate))
    cap = Decimal(str(annual_cap))
    amount = Decimal(str(remote_days)) * rate
    return min(amount, cap).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

def calculate_meal_expenses(office_days, employer_contribution):
    """Calcule le montant déductible des frais de repas (forfait 2025)."""
    # Forfait 2025 : 5.45€
    forfait = Decimal('5.45')
    contribution = Decimal(str(employer_contribution))
    daily_deduction = max(Decimal('0.00'), forfait - contribution)
    return (Decimal(str(office_days)) * daily_deduction).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

def process_stats(start_date, end_date, holiday_days, presence_days, method, working_week_indices):
    """Parcourt la période et calcule les statistiques de présence."""
    stats = {"CONGÉS": 0, "BUREAU": 0, "TÉLÉTRAVAIL": 0, "TRAVAILLÉ": 0, "FÉRIÉ": 0}
    fr_holidays = holidays.France()
    current_date = start_date

    while current_date <= end_date:
        date_str = current_date.strftime("%Y-%m-%d")
        if date_str in holiday_days: stats["CONGÉS"] += 1
        elif current_date in fr_holidays: stats["FÉRIÉ"] += 1
        elif current_date.weekday() in working_week_indices:
            stats["TRAVAILLÉ"] += 1
            if method == "calendar":
                # Pour le calendrier, presence_days contient les jours de TÉLÉTRAVAIL
                if date_str in presence_days: stats["TÉLÉTRAVAIL"] += 1
                else: stats["BUREAU"] += 1
            else:
                # Pour SNCF et Manuel, presence_days contient les jours de BUREAU
                if date_str in presence_days: stats["BUREAU"] += 1
                else: stats["TÉLÉTRAVAIL"] += 1
        current_date += datetime.timedelta(days=1)
    return stats

def run_analysis():
    # Récupération du fichier de config via argument CLI ou défaut
    config_file = sys.argv[1] if len(sys.argv) > 1 else "config.yaml"
    print(f"Utilisation du fichier de configuration : {config_file}")
    
    config = load_config(config_file)
    cal_cfg = config['calendar']
    presence_cfg = config.get('office_presence', {})
    method = presence_cfg.get('method', 'sncf')
    
    start_date = datetime.datetime.strptime(cal_cfg['start_date'], "%Y-%m-%d").date()
    end_date = datetime.datetime.strptime(cal_cfg['end_date'], "%Y-%m-%d").date()

    service = get_calendar_service()
    if not service: return

    calendar_id = get_calendar_id(service, cal_cfg['name'])
    holiday_days = fetch_events_as_days(service, calendar_id, start_date, end_date, cal_cfg['holiday_keyword'])
    presence_days = load_office_days(config, service, calendar_id, start_date, end_date)

    days_map = {"lundi":0, "mardi":1, "mercredi":2, "jeudi":3, "vendredi":4, "samedi":5, "dimanche":6}
    working_week_indices = [days_map[d.lower()] for d in cal_cfg.get('working_week_days', [])]

    stats = process_stats(start_date, end_date, holiday_days, presence_days, method, working_week_indices)

    print(f"Analyse du {start_date} au {end_date}...")
    print("-" * 20)
    print(f"Total jours de congés   : {stats['CONGÉS']}")
    print(f"Total jours fériés      : {stats['FÉRIÉ']}")
    print(f"Total jours travaillés : {stats['TRAVAILLÉ']}")
    print(f"  - Dont Bureau        : {stats['BUREAU']}")
    print(f"  - Dont Télétravail   : {stats['TÉLÉTRAVAIL']}")

    train_total = Decimal('0.00')
    mileage_total = Decimal('0.00')
    if method == "sncf":
        train_total = load_train_expenses(config['pdf']['output_csv'])
        print("-" * 20)
        print(f"FRAIS RÉELS (TRAIN)")
        print(f"  Calcul : Somme des billets extraits du dossier PDF")
        print(f"  Montant total déductible : {train_total:.2f} €")
    else:
        mile_cfg = config.get('mileage_expenses', {})
        if mile_cfg.get('enabled'):
            dist_aller = Decimal(str(mile_cfg.get('distance_per_day', 0)))
            # Aller-Retour plafonné à 80km par jour
            dist_journaliere_ar = min(Decimal('80'), dist_aller * 2)
            total_dist = stats['BUREAU'] * dist_journaliere_ar
            
            mileage_total = calculate_mileage_expenses(total_dist, mile_cfg.get('horsepower', 5), mile_cfg.get('electric_vehicle', False))
            print("-" * 20)
            print(f"FRAIS KILOMÉTRIQUES ({mile_cfg.get('horsepower')} CV)")
            print(f"  Formule : {stats['BUREAU']} jours bureau * {dist_journaliere_ar} km (A/R plafonné à 80km) = {total_dist} km")
            print(f"  Barème : Appliqué pour {mile_cfg.get('horsepower')} CV {'(+20% électrique)' if mile_cfg.get('electric_vehicle') else ''}")
            print(f"  Montant déductible : {mileage_total:.2f} €")

    remote_total = Decimal('0.00')
    remote_cfg = config.get('remote_work_expenses', {})
    if remote_cfg.get('enabled'):
        daily_rate = remote_cfg.get('daily_rate', 2.70)
        annual_cap = remote_cfg.get('annual_cap', 626.40)
        remote_total = calculate_remote_work_expenses(
            stats['TÉLÉTRAVAIL'], 
            daily_rate, 
            annual_cap
        )
        print("-" * 20)
        print(f"FRAIS DE TÉLÉTRAVAIL")
        print(f"  Formule : {stats['TÉLÉTRAVAIL']} jours * {daily_rate:.2f} € (Plafond {annual_cap:.2f} €)")
        print(f"  Montant déductible : {remote_total:.2f} €")

    meal_total = Decimal('0.00')
    meal_cfg = config.get('meal_expenses', {})
    if meal_cfg.get('enabled'):
        contribution = meal_cfg.get('employer_contribution', 0.00)
        forfait = Decimal('5.45')
        deduction_jour = max(Decimal('0.00'), forfait - Decimal(str(contribution)))
        meal_total = calculate_meal_expenses(
            stats['BUREAU'],
            contribution
        )
        print("-" * 20)
        print(f"FRAIS DE REPAS")
        print(f"  Formule : {stats['BUREAU']} jours bureau * ({forfait} € - {contribution:.2f} € part patronale) = {stats['BUREAU']} * {deduction_jour:.2f} €")
        print(f"  Montant déductible : {meal_total:.2f} €")
    
    grand_total = train_total + mileage_total + remote_total + meal_total
    print("-" * 20)
    print(f"TOTAL DÉDUCTIBLE GLOBAL : {grand_total:.2f} €")
    print("-" * 20)

if __name__ == "__main__":
    run_analysis()

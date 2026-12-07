import streamlit as st
import requests
import os
import base64
import pandas as pd
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
from garminconnect import Garmin

# --- CONFIGURAZIONE PAGINA ---
st.set_page_config(
    page_title="Garage Bici & Moto Pro",
    page_icon="🏍️",
    layout="wide",
    initial_sidebar_state="expanded"
)

GARMIN_EMAIL = st.secrets["garmin"]["email"]
GARMIN_PASSWORD = st.secrets["garmin"]["password"]
APPS_SCRIPT_URL = st.secrets["connections"]["gsheets"]["spreadsheet"]

MAPPA_SPORT_BICI = {
    'e_bike_mountain': 'CRAVE',
    'mountain_biking': 'CRAVE',
    'road_biking': 'VAN RYSEL',
    'gravel_cycling': 'MERIDA',
    'cycling': 'VAN RYSEL',
    'cyclocross': 'MERIDA'
}

MAPPA_FOTO_FILE = {
    'CRAVE': 'megamo.png',
    'VAN RYSEL': 'van rysel.jpg',
    'MERIDA': 'merida.png',
    'TRACER 900 GT': 'tracer.jpg',
    'TRACER': 'tracer.jpg',
    'MOTO': 'tracer.jpg'
}

SCHEDA_TECNICA_TRACER = """• Modello: Yamaha Tracer 900 GT (Anno 2019)
• Olio motore: Motul 7100 (3 litri con filtro)
• Filtro olio: HIFLO HF204 | Filtro aria: HIFLO HFA4921
• Candele Iridium: NGK CPR9EAIX-9 | Normali: NGK CPR9EA-9
• Pastiglie Ant: Brembo 07077 | Pastiglie Post: Brembo 07HO36SP
• Gioco catena: 35-40 mm | Connettore: MT090-2 Sumitomo PIN contatti
• Pneumatico Ant: 120/70 ZR 17 (58W) | Post: 180/55 ZR 17 (73W)
• Mappatura Valter Palombi: livellato gas, intervento ventola a 100°C (anziché 105°C)"""

# --- STILE CSS UNIFORME ---
st.markdown("""
    <style>
    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 2rem;
    }
    div[data-testid="stHorizontalBlock"] {
        align-items: stretch;
    }
    .vehicle-header-card {
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .bike-photo-box {
        width: 100%;
        height: 190px;
        border-radius: 10px;
        overflow: hidden;
        margin-bottom: 12px;
        background-color: #ffffff;
        display: flex;
        align-items: center;
        justify-content: center;
        border: 1px solid #e6e9ef;
    }
    .bike-photo-box img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        object-position: center;
        display: block;
    }
    .bike-photo-box img.moto-fit {
        object-fit: contain;
        padding: 6px;
    }
    .veh-title-row {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        gap: 8px;
        min-height: 62px;
        margin-bottom: 8px;
    }
    .veh-title-left {
        flex: 1.25;
        min-width: 0;
    }
    .veh-name {
        font-size: 1.22rem;
        font-weight: 700;
        line-height: 1.25;
        margin: 0 0 4px 0;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .veh-sub {
        font-size: 0.82rem;
        color: #6b7280;
        margin: 0;
    }
    .veh-km-right {
        flex: 1;
        text-align: right;
    }
    .veh-km-label {
        font-size: 0.78rem;
        color: #6b7280;
        margin: 0 0 2px 0;
    }
    .veh-km-val {
        font-size: 1.45rem;
        font-weight: 700;
        line-height: 1.2;
        margin: 0;
    }
    .info-pill-uniform {
        background-color: #f0f2f6;
        padding: 8px 11px;
        border-radius: 8px;
        font-size: 0.81rem;
        margin-bottom: 10px;
        color: #1f2937;
        line-height: 1.45;
        height: 56px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        overflow: hidden;
    }
    .info-pill-line {
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .comp-top-row {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        min-height: 46px;
        margin-bottom: 4px;
    }
    .comp-title {
        font-size: 0.94rem;
        font-weight: 700;
        line-height: 1.25;
        margin: 0 0 3px 0;
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
    }
    .comp-sub {
        font-size: 0.80rem;
        color: #6b7280;
        margin: 0;
    }
    .comp-footer {
        font-size: 0.78rem;
        color: #6b7280;
        margin-top: 4px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 10px;
    }
    .stTabs [data-baseweb="tab"] {
        height: 45px;
        border-radius: 8px 8px 0px 0px;
        padding: 10px 20px;
        font-weight: 600;
    }
    </style>
""", unsafe_allow_html=True)

# --- FUNZIONI LETTURA/SCRITTURA GOOGLE APPS SCRIPT ---
def leggi_foglio(nome_foglio, colonne_default):
    try:
        resp = requests.get(APPS_SCRIPT_URL, params={"sheet": nome_foglio}, timeout=20)
        data = resp.json()
        if not data:
            return pd.DataFrame(columns=colonne_default)
        df = pd.DataFrame(data)
        for col in colonne_default:
            if col not in df.columns:
                df[col] = ""
        return df[colonne_default]
    except Exception:
        return pd.DataFrame(columns=colonne_default)

def salva_foglio(nome_foglio, df):
    df_clean = df.fillna("")
    rows = [df_clean.columns.tolist()] + df_clean.values.tolist()
    requests.post(APPS_SCRIPT_URL, json={"sheet": nome_foglio, "rows": rows}, timeout=25)

def pulisci_numero(val):
    if pd.isna(val) or val == "":
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except Exception:
        return 0.0

# --- DEFINIZIONE COLONNE ---
COLS_MEZZI = [
    "id_mezzo", "nome_mezzo", "tipo_mezzo", "targa", "anno", "km_totali",
    "km_acquisto", "data_acquisto", "prezzo_acquisto", "scadenza_bollo",
    "scadenza_revisione", "note_tecniche", "foto_url"
]
COLS_COMP = [
    "id_componente", "id_mezzo", "nome_intervento", "soglia_km",
    "km_accumulati", "data_ultimo_reset"
]
COLS_STORICO = [
    "id_storico", "id_mezzo", "data_intervento", "nome_intervento",
    "km_mezzo", "costo", "note"
]
COLS_ATTIVITA = [
    "garmin_activity_id", "id_mezzo", "tipo_attivita", "data_ora",
    "distanza_km", "dislivello_m"
]

# --- INIZIALIZZAZIONE E MIGRAZIONE COMPONENTI ---
def init_dati():
    df_m = leggi_foglio("Mezzi", COLS_MEZZI)
    if df_m.empty:
        mezzi_init = pd.DataFrame([
            [1, "CRAVE", "Bici", "", 2023, 0.0, 0.0, "", 0.0, "", "", "E-MTB • Sync Garmin", "megamo.png"],
            [2, "VAN RYSEL", "Bici", "", 2023, 0.0, 0.0, "", 0.0, "", "", "Bici da Corsa • Sync Garmin", "van rysel.jpg"],
            [3, "MERIDA", "Bici", "", 2022, 0.0, 0.0, "", 0.0, "", "", "Gravel / CX • Sync Garmin", "merida.png"],
            [4, "TRACER 900 GT", "Moto", "", 2019, 60640.0, 54000.0, "2026-05-01", 7000.0, "2027-06-30", "2027-04-30", SCHEDA_TECNICA_TRACER, "tracer.jpg"]
        ], columns=COLS_MEZZI)
        salva_foglio("Mezzi", mezzi_init)

    df_c = leggi_foglio("Componenti", COLS_COMP)
    # Se mancano le nuove voci (es. era rimasto solo il vecchio setup da 11 righe o vuoto), popola tutte le voci complete
    nomi_esistenti = set(df_c["nome_intervento"].astype(str).tolist()) if not df_c.empty else set()
    if df_c.empty or "Ceratura / Lubrificazione catena" not in nomi_esistenti:
        comp_init = pd.DataFrame([
            # CRAVE (id=1)
            [1, 1, "Ceratura / Lubrificazione catena", 250, 63.7, "2026-11-17"],
            [2, 1, "Controllo pastiglie freni", 1000, 113.7, "2026-11-17"],
            [3, 1, "Sostituzione catena", 2500, 113.7, "2026-11-17"],
            [4, 1, "Controllo lattice tubeless", 1500, 113.7, "2026-11-17"],
            [5, 1, "Revisione forcella / ammortizzatore", 3000, 113.7, "2026-11-17"],
            # VAN RYSEL (id=2)
            [6, 2, "Ceratura catena", 300, 143.9, "2026-11-17"],
            [7, 2, "Controllo pastiglie freni", 1500, 143.9, "2026-11-17"],
            [8, 2, "Controllo lattice tubeless", 1500, 143.9, "2026-11-17"],
            [9, 2, "Sostituzione catena", 4000, 143.9, "2026-11-17"],
            [10, 2, "Controllo copertoni", 3500, 143.9, "2026-11-17"],
            # MERIDA (id=3)
            [11, 3, "Ceratura catena", 300, 0.0, "2026-11-21"],
            [12, 3, "Controllo pastiglie freni", 1500, 0.0, "2026-11-21"],
            [13, 3, "Controllo lattice tubeless", 1500, 0.0, "2026-11-21"],
            [14, 3, "Sostituzione catena", 3500, 0.0, "2026-11-21"],
            [15, 3, "Controllo copertoni", 3000, 0.0, "2026-11-21"],
            # TRACER 900 GT (id=4) - aggiornata a 60.640 km come da dashboard
            [16, 4, "Ingrassatura e pulizia catena (gioco 35-40 mm)", 500, 3870.0, "2026-07-18"],
            [17, 4, "Controllo pressione e usura gomme (120/70 - 180/55 ZR17)", 10000, 5640.0, "2026-06-16"],
            [18, 4, "Cambio olio motore (Motul 7100 - 3L)", 6000, 5640.0, "2026-06-16"],
            [19, 4, "Cambio filtro olio (HIFLO HF204)", 6000, 5640.0, "2026-06-16"],
            [20, 4, "Controllo pastiglie freni (Brembo 07077 / 07HO36SP)", 8000, 5640.0, "2026-06-16"],
            [21, 4, "Controllo / Cambio filtro aria (HIFLO HFA4921)", 12000, 5640.0, "2026-06-16"],
            [22, 4, "Cambio candele (NGK CPR9EAIX-9 Iridium)", 20000, 5640.0, "2026-06-16"],
            [23, 4, "Pulizia corpo farfallato", 15000, 5640.0, "2026-06-16"],
            [24, 4, "Sostituzione liquido refrigerante (Paraflu) e olio freni", 20000, 5640.0, "2026-06-16"],
            [25, 4, "Sostituzione kit trasmissione", 20000, 6640.0, "2026-05-01"]
        ], columns=COLS_COMP)
        salva_foglio("Componenti", comp_init)

    df_s = leggi_foglio("Storico", COLS_STORICO)
    if df_s.empty:
        storico_init = pd.DataFrame([
            [1, 4, "2026-05-01", "Acquisto Yamaha Tracer 900 GT (Anno 2019)", 54000.0, 7000.0, "Acquistata a 54.000 km per 7.000 €. Scadenza revisione: Aprile 2027, Bollo: Giugno 2027."],
            [2, 4, "2026-06-01", "Acquisto ricambi: Pastiglie freni ant + post", 54500.0, 65.0, "Acquistate su eBay: Brembo 07077 (ant) e Brembo 07HO36SP (post)."],
            [3, 4, "2026-06-10", "Acquisto kit tagliando da Bucci", 54800.0, 110.0, "Candele NGK CPR9EAIX-9, filtro aria HIFLO HFA4921, filtro olio HIFLO HF204, spray corpo farfallato, 1L olio Motul 7100."],
            [4, 4, "2026-06-16", "Tagliando completo + Corpo farfallato + Gomme + Paraflu + Freni", 55000.0, 0.0, "Tagliando completo e sostituzione gomme (120/70 ZR17 - 180/55 ZR17)."],
            [5, 4, "2026-07-07", "Mappatura centralina + Taratura ventola (Valter Palombi)", 56166.0, 0.0, "Livellato il gas, intervento ventola anticipato a 100°C anziché 105°C."],
            [6, 4, "2026-07-18", "Ingrassatura e pulizia catena (gioco 35-40 mm)", 56770.0, 0.0, "Catena lavata e ingrassata a 56.770 km."]
        ], columns=COLS_STORICO)
        salva_foglio("Storico", storico_init)

    df_a = leggi_foglio("Attivita", COLS_ATTIVITA)
    if df_a.empty:
        salva_foglio("Attivita", pd.DataFrame(columns=COLS_ATTIVITA))

init_dati()

# --- FUNZIONI UTILI ---
def is_moto_o_auto(tipo, nome=""):
    t = str(tipo).upper()
    n = str(nome).upper()
    return t in ["MOTO", "AUTO"] or "TRACER" in n or "MOTO" in n

def get_icona(tipo, nome=""):
    t = str(tipo).upper()
    n = str(nome).upper()
    if t == "AUTO":
        return "🚗"
    if t == "MOTO" or "TRACER" in n or "MOTO" in n:
        return "🏍️"
    if "CRAVE" in n or "MEGAMO" in n:
        return "⚡"
    if "MERIDA" in n:
        return "🚵"
    return "🛤️"

def get_sottotitolo(row):
    nome = str(row["nome_mezzo"]).upper()
    tipo = str(row["tipo_mezzo"]).upper()
    if tipo == "MOTO" or "TRACER" in nome:
        anno_m = int(pulisci_numero(row["anno"]) or 2019)
        return f"Anno {anno_m} • Gestione manuale"
    if tipo == "AUTO":
        anno_m = int(pulisci_numero(row["anno"]) or 2020)
        return f"Auto Anno {anno_m} • Gestione manuale"
    if "CRAVE" in nome:
        return "E-MTB • Sync Garmin"
    if "VAN RYSEL" in nome:
        return "Bici da Corsa • Sync Garmin"
    if "MERIDA" in nome:
        return "Gravel / CX • Sync Garmin"
    return "Bici • Sync Garmin"

def get_foto_html(row):
    nome_upper = str(row["nome_mezzo"]).upper()
    tipo_upper = str(row["tipo_mezzo"]).upper()
    foto_val = str(row.get("foto_url", "")).strip()
    classe_extra = " moto-fit" if (tipo_upper == "MOTO" or "TRACER" in nome_upper) else ""

    if foto_val.startswith("http"):
        return f'<div class="bike-photo-box"><img class="{classe_extra.strip()}" src="{foto_val}" alt="{nome_upper}"></div>'

    # Cerca file locale nella repository GitHub
    candidati = []
    if foto_val:
        candidati.append(foto_val)
    for k, fname in MAPPA_FOTO_FILE.items():
        if k in nome_upper:
            candidati.append(fname)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    for cand in candidati:
        for path_try in [os.path.join(base_dir, cand), os.path.join(os.getcwd(), cand), cand]:
            if os.path.exists(path_try):
                ext = os.path.splitext(path_try)[1].lower()
                mime = "image/png" if ext == ".png" else "image/jpeg"
                with open(path_try, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("utf-8")
                return f'<div class="bike-photo-box"><img class="{classe_extra.strip()}" src="data:{mime};base64,{b64}" alt="{nome_upper}"></div>'

    ic = get_icona(tipo_upper, nome_upper)
    return f'<div class="bike-photo-box"><div style="font-size:3.5rem;">{ic}</div></div>'

def parse_data(d_str):
    if pd.isna(d_str) or not str(d_str).strip():
        return None
    try:
        return datetime.strptime(str(d_str)[:10], "%Y-%m-%d").date()
    except Exception:
        return None

def formatta_data_it(d_str):
    d = parse_data(d_str)
    return d.strftime("%d/%m/%Y") if d else str(d_str or "-")

def calcola_scadenza(data_str, label):
    d = parse_data(data_str)
    if not d:
        return None, None
    gg = (d - date.today()).days
    if gg < 0:
        return "rosso", f"{label} SCADUTA il {d.strftime('%d/%m/%Y')}"
    if gg <= 30:
        return "giallo", f"{label} scade tra {gg} gg ({d.strftime('%d/%m/%Y')})"
    return "verde", f"{label}: {d.strftime('%d/%m/%Y')}"

# --- SYNC GARMIN COMPLETO (TUTTO LO STORICO) ---
def sync_garmin(df_mezzi, df_comp, df_att):
    try:
        client = Garmin(GARMIN_EMAIL, GARMIN_PASSWORD)
        client.login()
    except Exception as e:
        st.error(f"Errore login Garmin: {e}")
        return

    ids_esistenti = set(df_att["garmin_activity_id"].astype(str).tolist()) if not df_att.empty else set()
    nuove = 0
    nuove_righe = []
    start = 0
    batch_size = 100
    prima_volta = len(ids_esistenti) == 0

    while True:
        attivita = client.get_activities(start, batch_size)
        if not attivita:
            break

        trovata_gia_presente = False
        for act in attivita:
            act_id = str(act['activityId'])
            if act_id in ids_esistenti:
                trovata_gia_presente = True
                continue

            tipo = act.get('activityType', {}).get('typeKey', '')
            nome_bici = None
            try:
                gear_list = client.get_activity_gear(act['activityId'])
                for g in (gear_list or []):
                    ng = (g.get('customMakeModel') or g.get('displayName') or '').lower()
                    if 'crave' in ng or 'megamo' in ng:
                        nome_bici = 'CRAVE'
                    elif 'van rysel' in ng:
                        nome_bici = 'VAN RYSEL'
                    elif 'merida' in ng:
                        nome_bici = 'MERIDA'
            except Exception:
                pass

            if not nome_bici:
                nome_bici = MAPPA_SPORT_BICI.get(tipo)

            if nome_bici:
                match = df_mezzi[df_mezzi["nome_mezzo"].str.upper() == nome_bici]
                if not match.empty:
                    id_m = int(match.iloc[0]["id_mezzo"])
                    dist = round(act.get('distance', 0) / 1000, 2)
                    disl = round(act.get('elevationGain', 0))
                    data_ora = act.get('startTimeLocal', '')

                    nuove_righe.append({
                        "garmin_activity_id": act_id,
                        "id_mezzo": id_m,
                        "tipo_attivita": tipo,
                        "data_ora": data_ora,
                        "distanza_km": dist,
                        "dislivello_m": disl
                    })
                    df_mezzi.loc[df_mezzi["id_mezzo"] == id_m, "km_totali"] = round(df_mezzi.loc[df_mezzi["id_mezzo"] == id_m, "km_totali"] + dist, 2)
                    # Somma ai componenti solo per uscite successive all'ultimo reset o in sync incrementale
                    if not prima_volta:
                        df_comp.loc[df_comp["id_mezzo"] == id_m, "km_accumulati"] = round(df_comp.loc[df_comp["id_mezzo"] == id_m, "km_accumulati"] + dist, 2)
                    nuove += 1

        if len(attivita) < batch_size or (not prima_volta and trovata_gia_presente):
            break
        start += batch_size

    if nuove > 0:
        df_att = pd.concat([df_att, pd.DataFrame(nuove_righe)], ignore_index=True)
        # Se era la prima sincronizzazione completa, calcola i km accumulati sui componenti dalla data_ultimo_reset di ciascuno
        if prima_volta:
            df_att["dt_temp"] = pd.to_datetime(df_att["data_ora"], errors="coerce")
            for idx_c, r_c in df_comp.iterrows():
                id_m_c = int(r_c["id_mezzo"])
                m_row = df_mezzi[df_mezzi["id_mezzo"] == id_m_c]
                if not m_row.empty and str(m_row.iloc[0]["tipo_mezzo"]).upper() == "BICI":
                    d_res = pd.to_datetime(r_c["data_ultimo_reset"], errors="coerce")
                    if pd.notnull(d_res):
                        km_dopo = df_att[(df_att["id_mezzo"] == id_m_c) & (df_att["dt_temp"] >= d_res)]["distanza_km"].apply(pulisci_numero).sum()
                        df_comp.at[idx_c, "km_accumulati"] = round(km_dopo, 1)
            df_att = df_att.drop(columns=["dt_temp"])

        salva_foglio("Attivita", df_att)
        salva_foglio("Mezzi", df_mezzi)
        salva_foglio("Componenti", df_comp)
        st.toast(f"✅ Aggiunte {nuove} nuove uscite da Garmin!", icon="🚲")
        st.rerun()
    else:
        st.toast("Nessuna nuova uscita su Garmin.", icon="ℹ️")

# --- CARICAMENTO DATI ---
mezzi_df = leggi_foglio("Mezzi", COLS_MEZZI)
comp_df = leggi_foglio("Componenti", COLS_COMP)
storico_df = leggi_foglio("Storico", COLS_STORICO)
att_df = leggi_foglio("Attivita", COLS_ATTIVITA)

for c in ["id_mezzo", "anno"]:
    mezzi_df[c] = mezzi_df[c].apply(pulisci_numero).astype(int)
for c in ["km_totali", "km_acquisto", "prezzo_acquisto"]:
    mezzi_df[c] = mezzi_df[c].apply(pulisci_numero)
for c in ["id_componente", "id_mezzo", "soglia_km"]:
    comp_df[c] = comp_df[c].apply(pulisci_numero).astype(int)
comp_df["km_accumulati"] = comp_df["km_accumulati"].apply(pulisci_numero)

# --- SIDEBAR (IDENTICA ALLA VERSIONE PRO) ---
with st.sidebar:
    st.title("🚲 Garage Bici & Moto")
    st.caption("Bici su Garmin • Moto manuale")

    if st.button("🔄 Sincronizza Garmin (Bici)", use_container_width=True, type="primary"):
        with st.spinner("Scaricamento storico Garmin in corso..."):
            sync_garmin(mezzi_df, comp_df, att_df)

    st.divider()

    if not att_df.empty and not mezzi_df.empty:
        m_map_sb = dict(zip(mezzi_df["id_mezzo"], mezzi_df["nome_mezzo"]))
        att_sb = att_df.copy()
        att_sb["Bici"] = att_sb["id_mezzo"].apply(pulisci_numero).astype(int).map(m_map_sb)
        att_sb["distanza_km"] = att_sb["distanza_km"].apply(pulisci_numero)
        att_sb["dislivello_m"] = att_sb["dislivello_m"].apply(pulisci_numero)
        att_sb = att_sb.sort_values("data_ora", ascending=False)

        st.markdown("**⏱️ Ultime uscite registrate (Bici)**")
        for _, m_row in mezzi_df.iterrows():
            nome_b = m_row["nome_mezzo"]
            if is_moto_o_auto(m_row["tipo_mezzo"], nome_b):
                continue
            df_b = att_sb[att_sb["Bici"] == nome_b]
            if not df_b.empty:
                u_data = pd.to_datetime(df_b["data_ora"].iloc[0]).strftime("%d/%m/%Y")
                u_km = df_b["distanza_km"].iloc[0]
                ic_b = get_icona(m_row["tipo_mezzo"], nome_b)
                st.info(f"{ic_b} **{nome_b}** • {u_data}\n\nDistanza: **{u_km} km**")

        st.markdown("**🏆 Totali Carriera (Bici)**")
        st.write(f"• Uscite totali: **{len(att_sb)}**")
        st.write(f"• Km complessivi: **{att_sb['distanza_km'].sum():,.1f} km**".replace(",", "."))
        st.write(f"• Dislivello totale: **{int(att_sb['dislivello_m'].sum()):,} m**".replace(",", "."))

        for _, m_row in mezzi_df.iterrows():
            nome_b = m_row["nome_mezzo"]
            if is_moto_o_auto(m_row["tipo_mezzo"], nome_b):
                continue
            disl_b = int(att_sb[att_sb["Bici"] == nome_b]["dislivello_m"].sum())
            ic_b = get_icona(m_row["tipo_mezzo"], nome_b)
            st.write(f"  ↳ {ic_b} {nome_b}: **{disl_b:,} m**".replace(",", "."))

    moto_rows = mezzi_df[mezzi_df.apply(lambda r: is_moto_o_auto(r["tipo_mezzo"], r["nome_mezzo"]), axis=1)]
    if not moto_rows.empty:
        st.divider()
        st.markdown("**🏍️ Riepilogo Moto / Auto**")
        for _, m_row in moto_rows.iterrows():
            km_tot_m = float(m_row["km_totali"] or 0)
            km_acq_m = float(m_row["km_acquisto"] or 0)
            km_tuoi_m = max(0.0, km_tot_m - km_acq_m)
            st.write(f"• **{m_row['nome_mezzo']}**: **{km_tot_m:,.1f} km**".replace(",", "."))
            if km_acq_m > 0:
                st.caption(f"Percorsi da te: +{km_tuoi_m:,.1f} km (presa a {km_acq_m:,.0f} km)".replace(",", "."))

    st.divider()

    if not storico_df.empty:
        csv_storico = storico_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Scarica Libretto Tagliandi (CSV)",
            data=csv_storico,
            file_name=f"libretto_tagliandi_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True
        )

# --- BANNER DI STATO IN ALTO ---
allarmi_scad_doc = []
for _, m in mezzi_df.iterrows():
    if is_moto_o_auto(m["tipo_mezzo"], m["nome_mezzo"]):
        for col_s, lbl in [("scadenza_bollo", "Bollo"), ("scadenza_revisione", "Revisione")]:
            stato, msg = calcola_scadenza(m[col_s], f"{lbl} {m['nome_mezzo']}")
            if stato in ("rosso", "giallo"):
                allarmi_scad_doc.append((stato, msg))

for st_doc, msg_doc in allarmi_scad_doc:
    if st_doc == "rosso":
        st.error(f"📅 **{msg_doc}**")
    else:
        st.warning(f"📅 **{msg_doc}**")

urgenti = comp_df[comp_df["km_accumulati"] >= comp_df["soglia_km"]]
in_scadenza = comp_df[(comp_df["km_accumulati"] >= comp_df["soglia_km"] * 0.8) & (comp_df["km_accumulati"] < comp_df["soglia_km"])]
m_map = dict(zip(mezzi_df["id_mezzo"], mezzi_df["nome_mezzo"]))

if not urgenti.empty:
    txt = ", ".join([f"{r['nome_intervento']} ({m_map.get(r['id_mezzo'], '')})" for _, r in urgenti.iterrows()])
    st.error(f"🔴 **Interventi da eseguire subito:** {txt}")
elif not in_scadenza.empty:
    txt = ", ".join([f"{r['nome_intervento']} ({m_map.get(r['id_mezzo'], '')})" for _, r in in_scadenza.iterrows()])
    st.warning(f"🟡 **Interventi in scadenza (>80%):** {txt}")
elif not allarmi_scad_doc:
    st.success("🟢 **Tutti i mezzi, bollo, revisione e manutenzioni sono in ordine!**")

# --- TABS PRINCIPALI ---
tab1, tab2, tab3, tab4 = st.tabs([
    "🔧 Stato Manutenzioni",
    "🛠️ Libretto Tagliandi & Ricambi",
    "📊 Grafici & Storico Uscite",
    "➕ Nuovo Mezzo"
])

with tab1:
    scelta_vista = st.radio(
        "Seleziona mezzo:",
        options=["Tutti"] + mezzi_df["nome_mezzo"].tolist(),
        horizontal=True
    )
    mezzi_vis = mezzi_df if scelta_vista == "Tutti" else mezzi_df[mezzi_df["nome_mezzo"] == scelta_vista]

    cols = st.columns(len(mezzi_vis), gap="medium") if len(mezzi_vis) > 0 else []
    for idx, (_, m) in enumerate(mezzi_vis.iterrows()):
        id_m = int(m["id_mezzo"])
        nome_m = m["nome_mezzo"]
        tipo_m = str(m["tipo_mezzo"])
        km_tot = float(m["km_totali"])
        moto_flag = is_moto_o_auto(tipo_m, nome_m)
        icona = get_icona(tipo_m, nome_m)
        sottotitolo = get_sottotitolo(m)
        label_km = "Contachilometri" if moto_flag else "Chilometri Totali"
        km_fmt = f"{km_tot:,.1f} km".replace(",", ".")

        with cols[idx]:
            with st.container(border=True):
                foto_html = get_foto_html(m)
                st.markdown(f"""
                    <div class="vehicle-header-card">
                        {foto_html}
                        <div class="veh-title-row">
                            <div class="veh-title-left">
                                <div class="veh-name" title="{nome_m}">{icona} {nome_m}</div>
                                <div class="veh-sub">{sottotitolo}</div>
                            </div>
                            <div class="veh-km-right">
                                <div class="veh-km-label">{label_km}</div>
                                <div class="veh-km-val">{km_fmt}</div>
                            </div>
                        </div>
                    </div>
                """, unsafe_allow_html=True)

                if moto_flag:
                    km_acq = float(m["km_acquisto"] or 0)
                    prezzo_acq = float(m["prezzo_acquisto"] or 0)
                    scad_bollo = m["scadenza_bollo"]
                    scad_rev = m["scadenza_revisione"]
                    note_tec = str(m["note_tecniche"] or "")
                    km_tuoi = max(0.0, km_tot - km_acq)

                    riga1 = f"🏁 Presa a <b>{km_acq:,.0f} km</b> (+{km_tuoi:,.0f} tuoi) • 💶 <b>{prezzo_acq:,.0f} €</b>".replace(",", ".")
                    st_bollo, msg_bollo = calcola_scadenza(scad_bollo, "Bollo")
                    st_rev, msg_rev = calcola_scadenza(scad_rev, "Rev.")
                    ic_b = "🔴" if st_bollo == "rosso" else ("🟡" if st_bollo == "giallo" else "🟢")
                    ic_r = "🔴" if st_rev == "rosso" else ("🟡" if st_rev == "giallo" else "🟢")
                    riga2 = f"{ic_b} {msg_bollo or '-'} | {ic_r} {msg_rev or '-'}"
                else:
                    df_b_att = att_df[att_df["id_mezzo"].apply(pulisci_numero).astype(int) == id_m] if not att_df.empty else pd.DataFrame()
                    if not df_b_att.empty:
                        df_b_att = df_b_att.sort_values("data_ora", ascending=False)
                        n_uscite_b = len(df_b_att)
                        disl_tot_b = int(df_b_att["dislivello_m"].apply(pulisci_numero).sum())
                        u_data_b = pd.to_datetime(df_b_att["data_ora"].iloc[0]).strftime("%d/%m/%Y")
                        u_km_b = pulisci_numero(df_b_att["distanza_km"].iloc[0])
                        riga1 = f"🏆 Uscite: <b>{n_uscite_b}</b> • Dislivello: <b>{disl_tot_b:,} m</b>".replace(",", ".")
                        riga2 = f"⏱️ Ultima uscita: <b>{u_data_b}</b> ({u_km_b} km)"
                    else:
                        riga1 = "🏆 Sincronizzazione automatica Garmin"
                        riga2 = "⏱️ Premi Sync Garmin per caricare"

                st.markdown(f"""
                    <div class="info-pill-uniform">
                        <div class="info-pill-line">{riga1}</div>
                        <div class="info-pill-line">{riga2}</div>
                    </div>
                """, unsafe_allow_html=True)

                if moto_flag:
                    act1, act2, act3 = st.columns([1.3, 1.3, 0.8], gap="small")
                    with act1:
                        with st.popover("🔢 Km", use_container_width=True):
                            nuovo_odo = st.number_input("Km cruscotto:", min_value=0.0, value=km_tot, step=10.0, key=f"odo_{id_m}")
                            if st.button("Salva Km", key=f"s_odo_{id_m}", type="primary", use_container_width=True):
                                if nuovo_odo >= km_tot:
                                    diff = nuovo_odo - km_tot
                                    mezzi_df.loc[mezzi_df["id_mezzo"] == id_m, "km_totali"] = round(nuovo_odo, 2)
                                    comp_df.loc[comp_df["id_mezzo"] == id_m, "km_accumulati"] = round(comp_df.loc[comp_df["id_mezzo"] == id_m, "km_accumulati"] + diff, 2)
                                    salva_foglio("Mezzi", mezzi_df)
                                    salva_foglio("Componenti", comp_df)
                                    st.rerun()
                                else:
                                    st.error("Km inferiori agli attuali!")
                    with act2:
                        with st.popover("📋 Scheda", use_container_width=True):
                            st.text(note_tec or "Nessuna nota")
                    with act3:
                        with st.popover("⚙️", use_container_width=True):
                            mod_anno = st.number_input("Anno:", min_value=1980, max_value=2035, value=int(m["anno"] or 2019), key=f"ma_{id_m}")
                            mod_km_acq = st.number_input("Km acquisto:", min_value=0.0, value=km_acq, step=100.0, key=f"mk_{id_m}")
                            mod_prez = st.number_input("Prezzo (€):", min_value=0.0, value=prezzo_acq, step=100.0, key=f"mp_{id_m}")
                            mod_bollo = st.date_input("Scad. Bollo:", value=parse_data(scad_bollo) or date(2027, 6, 30), key=f"mb_{id_m}")
                            mod_rev = st.date_input("Scad. Rev.:", value=parse_data(scad_rev) or date(2027, 4, 30), key=f"mr_{id_m}")
                            mod_note = st.text_area("Scheda tecnica:", value=note_tec, height=130, key=f"mn_{id_m}")
                            if st.button("💾 Salva", key=f"bsm_{id_m}", type="primary", use_container_width=True):
                                mezzi_df.loc[mezzi_df["id_mezzo"] == id_m, ["anno", "km_acquisto", "prezzo_acquisto", "scadenza_bollo", "scadenza_revisione", "note_tecniche"]] = [
                                    int(mod_anno), mod_km_acq, mod_prez, mod_bollo.strftime("%Y-%m-%d"), mod_rev.strftime("%Y-%m-%d"), mod_note
                                ]
                                salva_foglio("Mezzi", mezzi_df)
                                st.rerun()
                else:
                    if st.button("🔄 Sync Garmin", key=f"sync_c_{id_m}", use_container_width=True):
                        with st.spinner("Sincronizzazione..."):
                            sync_garmin(mezzi_df, comp_df, att_df)

            # --- COMPONENTI DI MANUTENZIONE DEL MEZZO ---
            c_mezzo = comp_df[comp_df["id_mezzo"] == id_m]
            for _, c in c_mezzo.iterrows():
                id_c = int(c["id_componente"])
                nome_c = c["nome_intervento"]
                km_acc = float(c["km_accumulati"])
                soglia = max(1, int(c["soglia_km"]))
                ultimo_res = c["data_ultimo_reset"]
                perc = min(km_acc / soglia, 1.0)
                perc_reale = (km_acc / soglia) * 100
                rim = soglia - km_acc

                if perc_reale >= 100:
                    stato_ic = "🔴"
                    stato_sub = f"⚠️ Superata soglia di <b>{abs(rim):.0f} km</b>"
                elif perc_reale >= 80:
                    stato_ic = "🟡"
                    stato_sub = f"⏳ Mancano solo <b>{rim:.0f} km</b>"
                else:
                    stato_ic = "🟢"
                    stato_sub = f"✅ Mancano <b>{rim:.0f} km</b>"

                with st.container(border=True):
                    c_left, c_right = st.columns([1.45, 1], gap="small")
                    with c_left:
                        st.markdown(f"""
                            <div class="comp-top-row">
                                <div>
                                    <div class="comp-title" title="{nome_c}">{stato_ic} {nome_c}</div>
                                    <div class="comp-sub">{stato_sub}</div>
                                </div>
                            </div>
                        """, unsafe_allow_html=True)
                    with c_right:
                        b1, b2 = st.columns(2, gap="small")
                        with b1:
                            with st.popover("✅", use_container_width=True):
                                d_fatto = st.date_input("Data:", value=date.today(), key=f"df_{id_c}")
                                costo_in = st.number_input("Costo €:", min_value=0.0, step=5.0, key=f"cst_{id_c}")
                                nota_in = st.text_input("Note:", key=f"nt_{id_c}")
                                if st.button("Conferma", key=f"rst_{id_c}", type="primary", use_container_width=True):
                                    d_str = d_fatto.strftime("%Y-%m-%d")
                                    comp_df.loc[comp_df["id_componente"] == id_c, ["km_accumulati", "data_ultimo_reset"]] = [0.0, d_str]
                                    nuovo_id_s = int(storico_df["id_storico"].apply(pulisci_numero).max() + 1) if not storico_df.empty else 1
                                    nuova_riga_s = pd.DataFrame([{
                                        "id_storico": nuovo_id_s, "id_mezzo": id_m, "data_intervento": d_str,
                                        "nome_intervento": nome_c, "km_mezzo": km_tot,
                                        "costo": costo_in, "note": nota_in
                                    }])
                                    storico_df = pd.concat([storico_df, nuova_riga_s], ignore_index=True)
                                    salva_foglio("Componenti", comp_df)
                                    salva_foglio("Storico", storico_df)
                                    st.rerun()
                        with b2:
                            with st.popover("⚙️", use_container_width=True):
                                nuovo_val = st.number_input("Km attuali:", min_value=0.0, value=km_acc, step=10.0, key=f"num_{id_c}")
                                nuova_sog = st.number_input("Soglia km:", min_value=50, value=soglia, step=50, key=f"sog_{id_c}")
                                nuova_dres = st.date_input("Ultimo reset:", value=parse_data(ultimo_res) or date.today(), key=f"dr_{id_c}")
                                if st.button("Salva", key=f"sv_{id_c}", type="primary", use_container_width=True):
                                    comp_df.loc[comp_df["id_componente"] == id_c, ["km_accumulati", "soglia_km", "data_ultimo_reset"]] = [
                                        nuovo_val, int(nuova_sog), nuova_dres.strftime("%Y-%m-%d")
                                    ]
                                    salva_foglio("Componenti", comp_df)
                                    st.rerun()
                                st.divider()
                                if st.button("🗑️ Elimina", key=f"dl_{id_c}", use_container_width=True):
                                    comp_df = comp_df[comp_df["id_componente"] != id_c]
                                    salva_foglio("Componenti", comp_df)
                                    st.rerun()

                    st.progress(perc)
                    st.markdown(
                        f'<div class="comp-footer">Percorsi: <b>{km_acc:.1f} / {soglia} km</b> ({perc_reale:.0f}%) • Reset: {formatta_data_it(ultimo_res)}</div>',
                        unsafe_allow_html=True
                    )

            with st.expander(f"➕ Aggiungi controllo a {nome_m}"):
                nuovo_nome_c = st.text_input("Nome intervento:", key=f"nc_{id_m}")
                nuova_sog_c = st.number_input("Ogni quanti km:", min_value=50, value=1000, step=50, key=f"ns_{id_m}")
                if st.button("Crea intervento", key=f"addc_{id_m}", use_container_width=True):
                    if nuovo_nome_c.strip():
                        nuovo_id_c = int(comp_df["id_componente"].apply(pulisci_numero).max() + 1) if not comp_df.empty else 1
                        nuova_c = pd.DataFrame([{
                            "id_componente": nuovo_id_c, "id_mezzo": id_m,
                            "nome_intervento": nuovo_nome_c.strip(),
                            "soglia_km": int(nuova_sog_c), "km_accumulati": 0.0,
                            "data_ultimo_reset": date.today().strftime("%Y-%m-%d")
                        }])
                        comp_df = pd.concat([comp_df, nuova_c], ignore_index=True)
                        salva_foglio("Componenti", comp_df)
                        st.rerun()

with tab2:
    col_tab_s, col_form_s = st.columns([1.6, 1], gap="medium")
    with col_tab_s:
        st.subheader("📋 Registro Lavori Eseguiti & Ricambi")
        if not storico_df.empty:
            vis_s = storico_df.copy()
            vis_s["Mezzo"] = vis_s["id_mezzo"].apply(pulisci_numero).astype(int).map(m_map)
            vis_s["costo_num"] = vis_s["costo"].apply(pulisci_numero)
            spesa_tot = vis_s[~vis_s["nome_intervento"].str.contains("Acquisto Yamaha", na=False)]["costo_num"].sum()
            st.metric("Totale Spese Ricambi & Lavori (escluso acquisto mezzo)", f"{spesa_tot:,.2f} €".replace(",", "."))
            vis_s["Data"] = vis_s["data_intervento"].apply(formatta_data_it)
            vis_s["Km_Mezzo"] = vis_s["km_mezzo"].apply(lambda x: f"{pulisci_numero(x):,.1f} km".replace(",", "."))
            vis_s["Costo"] = vis_s["costo_num"].apply(lambda x: f"{x:,.2f} €".replace(",", ".") if x > 0 else "-")
            st.dataframe(
                vis_s[["Data", "Mezzo", "nome_intervento", "Km_Mezzo", "Costo", "note"]].rename(columns={"nome_intervento": "Intervento", "note": "Note"}),
                use_container_width=True,
                hide_index=True
            )
    with col_form_s:
        st.subheader("➕ Nuovo Intervento / Ricambio")
        if not mezzi_df.empty:
            with st.container(border=True):
                m_nomi = dict(zip(mezzi_df["nome_mezzo"], mezzi_df["id_mezzo"]))
                m_scelto = st.selectbox("Mezzo:", list(m_nomi.keys()))
                d_scelta = st.date_input("Data:", value=date.today())
                lavoro = st.text_input("Descrizione lavoro:")
                km_lav = st.number_input("Km al momento:", min_value=0.0, value=float(mezzi_df[mezzi_df["nome_mezzo"] == m_scelto]["km_totali"].iloc[0]), step=10.0)
                costo_lav = st.number_input("Costo (€):", min_value=0.0, step=5.0)
                note_lav = st.text_input("Note / Codici ricambi:")
                if st.button("Salva nel Libretto", type="primary", use_container_width=True):
                    if lavoro.strip():
                        nuovo_id_s = int(storico_df["id_storico"].apply(pulisci_numero).max() + 1) if not storico_df.empty else 1
                        nuova_riga = pd.DataFrame([{
                            "id_storico": nuovo_id_s, "id_mezzo": m_nomi[m_scelto],
                            "data_intervento": d_scelta.strftime("%Y-%m-%d"),
                            "nome_intervento": lavoro.strip(), "km_mezzo": km_lav,
                            "costo": costo_lav, "note": note_lav
                        }])
                        storico_df = pd.concat([storico_df, nuova_riga], ignore_index=True)
                        salva_foglio("Storico", storico_df)
                        st.rerun()

with tab3:
    st.subheader("📊 Grafici & Storico Uscite Bici")
    if not att_df.empty:
        att_df["Bici"] = att_df["id_mezzo"].apply(pulisci_numero).astype(int).map(m_map)
        att_df["distanza_km"] = att_df["distanza_km"].apply(pulisci_numero)
        att_df["dislivello_m"] = att_df["dislivello_m"].apply(pulisci_numero)
        att_df["Data_dt"] = pd.to_datetime(att_df["data_ora"])
        att_df["Anno"] = att_df["Data_dt"].dt.year
        att_df["Mese_Num"] = att_df["Data_dt"].dt.month
        att_df["Anno_Mese"] = att_df["Data_dt"].dt.strftime("%Y-%m")
        att_df["Data_Str"] = att_df["Data_dt"].dt.strftime("%d/%m/%Y %H:%M")

        f1, f2 = st.columns(2, gap="medium")
        with f1:
            bici_scelta = st.multiselect("Filtra per Bici:", options=att_df["Bici"].dropna().unique(), default=att_df["Bici"].dropna().unique())
        with f2:
            anni_disp = sorted(att_df["Anno"].dropna().unique(), reverse=True)
            anno_scelto = st.multiselect("Filtra per Anno:", options=anni_disp, default=anni_disp)

        df_filtrato = att_df[(att_df["Bici"].isin(bici_scelta)) & (att_df["Anno"].isin(anno_scelto))]

        c1, c2, c3 = st.columns(3, gap="medium")
        c1.metric("Uscite selezionate", len(df_filtrato))
        c2.metric("Chilometri nel periodo", f"{df_filtrato['distanza_km'].sum():,.1f} km".replace(",", "."))
        c3.metric("Dislivello positivo totale", f"{int(df_filtrato['dislivello_m'].sum()):,} m".replace(",", "."))

        st.divider()
        if not df_filtrato.empty:
            g1, g2 = st.columns(2, gap="medium")
            with g1:
                st.markdown("**🛣️ Chilometri Mensili per Bici (km)**")
                pivot_km = df_filtrato.pivot_table(index="Anno_Mese", columns="Bici", values="distanza_km", aggfunc="sum", fill_value=0).sort_index()
                st.bar_chart(pivot_km, use_container_width=True)
            with g2:
                st.markdown("**⛰️ Dislivello Positivo Mensile per Bici (m)**")
                pivot_disl = df_filtrato.pivot_table(index="Anno_Mese", columns="Bici", values="dislivello_m", aggfunc="sum", fill_value=0).sort_index()
                st.bar_chart(pivot_disl, use_container_width=True)

            st.markdown("**📈 Confronto Annuale Cumulativo (Km progressivi da Gennaio a Dicembre)**")
            df_bici_f = att_df[att_df["Bici"].isin(bici_scelta)]
            pivot_ann = df_bici_f.pivot_table(index="Mese_Num", columns="Anno", values="distanza_km", aggfunc="sum", fill_value=0).reindex(range(1, 13), fill_value=0).cumsum()
            pivot_ann.index = ["01-Gen", "02-Feb", "03-Mar", "04-Apr", "05-Mag", "06-Giu", "07-Lug", "08-Ago", "09-Set", "10-Ott", "11-Nov", "12-Dic"]
            pivot_ann.columns = [str(col) for col in pivot_ann.columns]
            st.line_chart(pivot_ann, use_container_width=True)

        st.divider()
        st.dataframe(
            df_filtrato[["Data_Str", "Bici", "distanza_km", "dislivello_m", "tipo_attivita"]].sort_values("Data_Str", ascending=False).rename(columns={"Data_Str": "Data"}),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("Premi 'Sincronizza Garmin (Bici)' nella barra laterale per scaricare lo storico completo.")

with tab4:
    st.subheader("➕ Aggiungi Moto, Auto o Bici")
    with st.form("nuovo_mezzo_form"):
        n_tipo = st.selectbox("Tipo:", ["Moto", "Auto", "Bici"])
        n_nome = st.text_input("Modello (es. Audi A4):")
        n_anno = st.number_input("Anno:", min_value=1970, max_value=2030, value=2020)
        n_km = st.number_input("Km attuali:", min_value=0.0, step=100.0)
        n_bollo = st.date_input("Scadenza Bollo:", value=date.today() + relativedelta(years=1))
        n_rev = st.date_input("Scadenza Revisione:", value=date.today() + relativedelta(years=2))
        n_note = st.text_area("Note / Ricambi:")
        if st.form_submit_button("Salva Mezzo", type="primary"):
            if n_nome.strip():
                nuovo_id = int(mezzi_df["id_mezzo"].apply(pulisci_numero).max() + 1) if not mezzi_df.empty else 1
                nuovo_m = pd.DataFrame([{
                    "id_mezzo": nuovo_id, "nome_mezzo": n_nome.strip(), "tipo_mezzo": n_tipo,
                    "targa": "", "anno": int(n_anno), "km_totali": n_km, "km_acquisto": n_km,
                    "data_acquisto": date.today().strftime("%Y-%m-%d"), "prezzo_acquisto": 0.0,
                    "scadenza_bollo": n_bollo.strftime("%Y-%m-%d"),
                    "scadenza_revisione": n_rev.strftime("%Y-%m-%d"),
                    "note_tecniche": n_note, "foto_url": ""
                }])
                mezzi_df = pd.concat([mezzi_df, nuovo_m], ignore_index=True)
                salva_foglio("Mezzi", mezzi_df)
                st.success("Mezzo aggiunto!")
                st.rerun()

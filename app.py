import streamlit as st
import requests
import pandas as pd
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
from garminconnect import Garmin

# --- CONFIGURAZIONE PAGINA ---
st.set_page_config(
    page_title="Garage Bici, Moto & Auto",
    page_icon="🏍️",
    layout="wide",
    initial_sidebar_state="collapsed"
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

SCHEDA_TECNICA_TRACER = """• Modello: Yamaha Tracer 900 GT (Anno 2019)
• Olio motore: Motul 7100 (3 litri con filtro)
• Filtro olio: HIFLO HF204 | Filtro aria: HIFLO HFA4921
• Candele Iridium: NGK CPR9EAIX-9 | Normali: NGK CPR9EA-9
• Pastiglie Ant: Brembo 07077 | Pastiglie Post: Brembo 07HO36SP
• Gioco catena: 35-40 mm | Connettore: MT090-2 Sumitomo PIN contatti
• Pneumatico Ant: 120/70 ZR 17 (58W) | Post: 180/55 ZR 17 (73W)
• Mappatura Valter Palombi: livellato gas, intervento ventola a 100°C (anziché 105°C)"""

# --- FUNZIONI LETTURA/SCRITTURA GOOGLE APPS SCRIPT ---
def leggi_foglio(nome_foglio, colonne_default):
    try:
        resp = requests.get(APPS_SCRIPT_URL, params={"sheet": nome_foglio}, timeout=15)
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
    requests.post(APPS_SCRIPT_URL, json={"sheet": nome_foglio, "rows": rows}, timeout=15)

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

# --- INIZIALIZZAZIONE DATI AL PRIMO AVVIO ---
def init_dati():
    df_m = leggi_foglio("Mezzi", COLS_MEZZI)
    if df_m.empty:
        mezzi_init = pd.DataFrame([
            [1, "CRAVE", "Bici", "", 2023, 0.0, 0.0, "", 0.0, "", "", "E-MTB • Sync Garmin", ""],
            [2, "VAN RYSEL", "Bici", "", 2023, 0.0, 0.0, "", 0.0, "", "", "Bici da Corsa • Sync Garmin", ""],
            [3, "MERIDA", "Bici", "", 2022, 0.0, 0.0, "", 0.0, "", "", "Gravel / CX • Sync Garmin", ""],
            [4, "TRACER 900 GT", "Moto", "", 2019, 56770.0, 54000.0, "2026-05-01", 7000.0, "2027-06-30", "2027-04-30", SCHEDA_TECNICA_TRACER, ""]
        ], columns=COLS_MEZZI)
        salva_foglio("Mezzi", mezzi_init)

        km_da_55k = 1770.0
        comp_init = pd.DataFrame([
            [1, 4, "Ingrassatura e pulizia catena (gioco 35-40 mm)", 500, 0.0, "2026-07-18"],
            [2, 4, "Controllo pressione e usura gomme", 1500, km_da_55k, "2026-06-16"],
            [3, 4, "Cambio olio motore (Motul 7100 - 3L)", 6000, km_da_55k, "2026-06-16"],
            [4, 4, "Cambio filtro olio (HIFLO HF204)", 6000, km_da_55k, "2026-06-16"],
            [5, 4, "Controllo pastiglie freni (Brembo)", 8000, km_da_55k, "2026-06-16"],
            [6, 4, "Controllo / Cambio filtro aria (HFA4921)", 12000, km_da_55k, "2026-06-16"],
            [7, 4, "Cambio candele (NGK CPR9EAIX-9)", 20000, km_da_55k, "2026-06-16"],
            [8, 4, "Sostituzione kit trasmissione", 20000, 2770.0, "2026-05-01"],
            [9, 1, "Lubrificazione catena", 250, 0.0, "2026-07-01"],
            [10, 2, "Lubrificazione catena", 300, 0.0, "2026-07-01"],
            [11, 3, "Lubrificazione catena", 250, 0.0, "2026-07-01"]
        ], columns=COLS_COMP)
        salva_foglio("Componenti", comp_init)

        storico_init = pd.DataFrame([
            [1, 4, "2026-05-01", "Acquisto Yamaha Tracer 900 GT", 54000.0, 7000.0, "Presa a 54.000 km"],
            [2, 4, "2026-06-16", "Tagliando completo + Gomme + Liquidi", 55000.0, 175.0, "Motul 7100, filtri HIFLO, candele NGK, gomme"],
            [3, 4, "2026-07-07", "Mappatura Valter Palombi", 56166.0, 0.0, "Livellato gas, ventola a 100°C"],
            [4, 4, "2026-07-18", "Pulizia e ingrassaggio catena", 56770.0, 0.0, "Gioco 35-40 mm"]
        ], columns=COLS_STORICO)
        salva_foglio("Storico", storico_init)

        att_init = pd.DataFrame(columns=COLS_ATTIVITA)
        salva_foglio("Attivita", att_init)

init_dati()

# --- FUNZIONI UTILI ---
def get_icona(tipo):
    t = str(tipo).upper()
    if t == "MOTO": return "🏍️"
    if t == "AUTO": return "🚗"
    return "🚲"

def parse_data(d_str):
    if pd.isna(d_str) or not str(d_str).strip(): return None
    try: return datetime.strptime(str(d_str)[:10], "%Y-%m-%d").date()
    except: return None

def calcola_scadenza(data_str, label):
    d = parse_data(data_str)
    if not d: return None, None
    gg = (d - date.today()).days
    if gg < 0: return "rosso", f"{label} SCADUTA il {d.strftime('%d/%m/%Y')}"
    if gg <= 30: return "giallo", f"{label} scade tra {gg} gg ({d.strftime('%d/%m/%Y')})"
    return "verde", f"{label}: {d.strftime('%d/%m/%Y')}"

# --- SYNC GARMIN ---
def sync_garmin(df_mezzi, df_comp, df_att):
    try:
        client = Garmin(GARMIN_EMAIL, GARMIN_PASSWORD)
        client.login()
    except Exception as e:
        st.error(f"Errore login Garmin: {e}")
        return

    attivita = client.get_activities(0, 25)
    ids_esistenti = set(df_att["garmin_activity_id"].astype(str).tolist()) if not df_att.empty else set()
    nuove = 0
    nuove_righe = []

    for act in attivita:
        act_id = str(act['activityId'])
        if act_id in ids_esistenti:
            continue

        tipo = act.get('activityType', {}).get('typeKey', '')
        nome_bici = None
        try:
            gear_list = client.get_activity_gear(act['activityId'])
            for g in (gear_list or []):
                ng = (g.get('customMakeModel') or g.get('displayName') or '').lower()
                if 'crave' in ng or 'megamo' in ng: nome_bici = 'CRAVE'
                elif 'van rysel' in ng: nome_bici = 'VAN RYSEL'
                elif 'merida' in ng: nome_bici = 'MERIDA'
        except:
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
                df_comp.loc[df_comp["id_mezzo"] == id_m, "km_accumulati"] = round(df_comp.loc[df_comp["id_mezzo"] == id_m, "km_accumulati"] + dist, 2)
                nuove += 1

    if nuove > 0:
        df_att = pd.concat([df_att, pd.DataFrame(nuove_righe)], ignore_index=True)
        salva_foglio("Attivita", df_att)
        salva_foglio("Mezzi", df_mezzi)
        salva_foglio("Componenti", df_comp)
        st.success(f"✅ Aggiunte {nuove} nuove uscite da Garmin!")
        st.rerun()
    else:
        st.info("Nessuna nuova uscita su Garmin.")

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

# --- INTESTAZIONE & PULSANTE SYNC RAPIDO ---
col_tit, col_sync = st.columns([2, 1])
with col_tit:
    st.title("🏍️🚲 Garage Pro")
with col_sync:
    st.write("")
    if st.button("🔄 Sync Garmin", type="primary", use_container_width=True):
        with st.spinner("Sincronizzazione Garmin..."):
            sync_garmin(mezzi_df, comp_df, att_df)

# --- AVVISI SCADENZE ---
for _, m in mezzi_df.iterrows():
    for col_s, lbl in [("scadenza_bollo", "Bollo"), ("scadenza_revisione", "Revisione")]:
        stato, msg = calcola_scadenza(m[col_s], f"{lbl} {m['nome_mezzo']}")
        if stato == "rosso": st.error(f"📅 {msg}")
        elif stato == "giallo": st.warning(f"📅 {msg}")

urgenti = comp_df[comp_df["km_accumulati"] >= comp_df["soglia_km"]]
if not urgenti.empty:
    m_map = dict(zip(mezzi_df["id_mezzo"], mezzi_df["nome_mezzo"]))
    txt = ", ".join([f"{r['nome_intervento']} ({m_map.get(r['id_mezzo'], '')})" for _, r in urgenti.iterrows()])
    st.error(f"🔴 **Interventi scaduti:** {txt}")

# --- TABS PRINCIPALI ---
tab1, tab2, tab3, tab4 = st.tabs(["🔧 Manutenzioni", "🛠️ Tagliandi", "📊 Uscite Bici", "➕ Nuovo Mezzo"])

with tab1:
    scelta_vista = st.radio(
        "Seleziona mezzo:",
        options=["Tutti"] + mezzi_df["nome_mezzo"].tolist(),
        horizontal=True
    )
    mezzi_vis = mezzi_df if scelta_vista == "Tutti" else mezzi_df[mezzi_df["nome_mezzo"] == scelta_vista]

    cols = st.columns(len(mezzi_vis)) if len(mezzi_vis) > 0 else []
    for idx, (_, m) in enumerate(mezzi_vis.iterrows()):
        id_m = m["id_mezzo"]
        nome_m = m["nome_mezzo"]
        tipo_m = str(m["tipo_mezzo"])
        km_tot = float(m["km_totali"])

        with cols[idx]:
            with st.container(border=True):
                if str(m["foto_url"]).startswith("http"):
                    st.image(m["foto_url"], use_container_width=True)

                st.subheader(f"{get_icona(tipo_m)} {nome_m}")
                st.metric("Chilometri Totali", f"{km_tot:,.1f} km".replace(",", "."))

                if tipo_m.upper() in ["MOTO", "AUTO"]:
                    _, msg_b = calcola_scadenza(m["scadenza_bollo"], "Bollo")
                    _, msg_r = calcola_scadenza(m["scadenza_revisione"], "Rev.")
                    if msg_b or msg_r:
                        st.caption(f"{msg_b or ''} • {msg_r or ''}")

                    b_km, b_info = st.columns(2)
                    with b_km:
                        with st.popover("🔢 Aggiorna Km", use_container_width=True):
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
                    with b_info:
                        with st.popover("📋 Scheda", use_container_width=True):
                            st.text(m["note_tecniche"] or "Nessuna nota")

            c_mezzo = comp_df[comp_df["id_mezzo"] == id_m]
            for _, c in c_mezzo.iterrows():
                id_c = c["id_componente"]
                km_acc = float(c["km_accumulati"])
                soglia = max(1, int(c["soglia_km"]))
                perc = min(km_acc / soglia, 1.0)
                rim = soglia - km_acc
                ic = "🔴" if km_acc >= soglia else ("🟡" if perc >= 0.8 else "🟢")

                with st.container(border=True):
                    c_left, c_right = st.columns([2.2, 1])
                    with c_left:
                        st.markdown(f"**{ic} {c['nome_intervento']}**")
                        st.caption(f"{km_acc:.0f} / {soglia} km (Mancano {max(0, rim):.0f} km)")
                    with c_right:
                        with st.popover("✅", use_container_width=True):
                            costo_in = st.number_input("Costo €:", min_value=0.0, step=5.0, key=f"cst_{id_c}")
                            nota_in = st.text_input("Note:", key=f"nt_{id_c}")
                            if st.button("Conferma Reset", key=f"rst_{id_c}", type="primary", use_container_width=True):
                                oggi_str = date.today().strftime("%Y-%m-%d")
                                comp_df.loc[comp_df["id_componente"] == id_c, ["km_accumulati", "data_ultimo_reset"]] = [0.0, oggi_str]
                                nuovo_id_s = int(storico_df["id_storico"].apply(pulisci_numero).max() + 1) if not storico_df.empty else 1
                                nuova_riga_s = pd.DataFrame([{
                                    "id_storico": nuovo_id_s, "id_mezzo": id_m, "data_intervento": oggi_str,
                                    "nome_intervento": c["nome_intervento"], "km_mezzo": km_tot,
                                    "costo": costo_in, "note": nota_in
                                }])
                                storico_df = pd.concat([storico_df, nuova_riga_s], ignore_index=True)
                                salva_foglio("Componenti", comp_df)
                                salva_foglio("Storico", storico_df)
                                st.rerun()
                    st.progress(perc)

with tab2:
        with st.expander("➕ Registra lavoro manuale"):
            if not mezzi_df.empty:
                m_nomi = dict(zip(mezzi_df["nome_mezzo"], mezzi_df["id_mezzo"]))
                m_scelto = st.selectbox("Mezzo:", list(m_nomi.keys()))
                d_scelta = st.date_input("Data:", value=date.today())
                lavoro = st.text_input("Descrizione lavoro:")
                km_lav = st.number_input("Km al momento:", min_value=0.0, value=float(mezzi_df[mezzi_df["nome_mezzo"] == m_scelto]["km_totali"].iloc[0]))
                costo_lav = st.number_input("Costo (€):", min_value=0.0, step=5.0)
                note_lav = st.text_input("Note:")
                if st.button("Salva nel Libretto", type="primary"):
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
                else:
                    st.warning("⚠️ Nessun mezzo caricato. Verifica che l'URL di Google Apps Script nei Secrets sia corretto e accessibile a 'Chiunque'.")


    with st.expander("➕ Registra lavoro manuale"):
        m_nomi = dict(zip(mezzi_df["nome_mezzo"], mezzi_df["id_mezzo"]))
        m_scelto = st.selectbox("Mezzo:", list(m_nomi.keys()))
        d_scelta = st.date_input("Data:", value=date.today())
        lavoro = st.text_input("Descrizione lavoro:")
        km_lav = st.number_input("Km al momento:", min_value=0.0, value=float(mezzi_df[mezzi_df["nome_mezzo"] == m_scelto]["km_totali"].iloc[0]))
        costo_lav = st.number_input("Costo (€):", min_value=0.0, step=5.0)
        note_lav = st.text_input("Note:")
        if st.button("Salva nel Libretto", type="primary"):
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
    st.subheader("📊 Statistiche Bici")
    if not att_df.empty:
        m_map = dict(zip(mezzi_df["id_mezzo"], mezzi_df["nome_mezzo"]))
        att_df["Bici"] = att_df["id_mezzo"].apply(pulisci_numero).astype(int).map(m_map)
        att_df["distanza_km"] = att_df["distanza_km"].apply(pulisci_numero)
        att_df["dislivello_m"] = att_df["dislivello_m"].apply(pulisci_numero)

        c1, c2, c3 = st.columns(3)
        c1.metric("Uscite", len(att_df))
        c2.metric("Km Totali", f"{att_df['distanza_km'].sum():,.1f} km")
        c3.metric("Dislivello", f"{att_df['dislivello_m'].sum():,.0f} m")
        st.dataframe(att_df[["data_ora", "Bici", "distanza_km", "dislivello_m", "tipo_attivita"]].sort_values("data_ora", ascending=False), use_container_width=True, hide_index=True)
    else:
        st.info("Premi 'Sync Garmin' in alto per scaricare le uscite.")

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

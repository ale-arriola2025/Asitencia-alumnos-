import streamlit as st
import pandas as pd
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime, date

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Asistencia Corrientes", layout="wide")

# --- LÓGICA DE FECHAS (Tus rangos) ---
def es_fecha_computable(fecha_dt):
    if isinstance(fecha_dt, datetime):
        fecha_dt = fecha_dt.date()
    anio = fecha_dt.year
    # Rango 1: 23 de marzo al 10 de julio
    inicio_1 = date(anio, 3, 23)
    fin_1 = date(anio, 7, 10)
    # Rango 2: 18 de agosto al 30 de noviembre
    inicio_2 = date(anio, 8, 18)
    fin_2 = date(anio, 11, 30)
    return (inicio_1 <= fecha_dt <= fin_1) or (inicio_2 <= fecha_dt <= fin_2)

# --- CONEXIÓN A GOOGLE SHEETS ---
def conectar_google_sheet():
    # Recuerda: Tu hoja "Asistencia_DB" debe estar compartida con:
    # robot-asistencia@asistenciaapp-484814.iam.gserviceaccount.com
    
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    try:
        # Leemos las credenciales desde los Secretos de Streamlit Cloud
        creds_dict = dict(st.secrets["gcp_service_account"])
        creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
        client = gspread.authorize(creds)
        
        # Abre la hoja
        sheet = client.open("Asistencia_DB")
        return sheet
    except Exception as e:
        st.error(f"⚠️ Error de Conexión: {e}")
        st.info("Verifica: 1. ¿Pegaste el JSON en Streamlit Secrets? 2. ¿La hoja se llama 'Asistencia_DB'? 3. ¿Compartiste la hoja con el robot?")
        st.stop()

# --- INTERFAZ PRINCIPAL ---
def main():
    st.title("📱 Asistencia Modular")
    
    # Conexión
    sh = conectar_google_sheet()
    
    # Pestañas de la hoja
    try:
        ws_estudiantes = sh.worksheet("Estudiantes")
        ws_asistencia = sh.worksheet("Asistencia")
        ws_clases = sh.worksheet("Registro_Clases")
    except:
        st.error("Faltan pestañas en tu Excel. Crea: 'Estudiantes', 'Asistencia', 'Registro_Clases'")
        st.stop()

    # --- BARRA LATERAL (Sidebar) ---
    with st.sidebar:
        st.header("Configuración")
        fecha_hoy = st.date_input("Fecha", date.today())
        
        # Cargar

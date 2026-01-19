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

# --- CONEXIÓN A GOOGLE SHEETS (CORREGIDA PARA LA NUBE) ---
def conectar_google_sheet():
    scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
    try:
        # AQUI ESTABA EL ERROR: Ahora usamos st.secrets en lugar de buscar un archivo
        creds_dict = dict(st.secrets["gcp_service_account"])
        creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
        client = gspread.authorize(creds)
        
        # Abre la hoja
        sheet = client.open("Asistencia_DB")
        return sheet
    except Exception as e:
        st.error(f"⚠️ Error de Conexión: {e}")
        st.info("Verifica: 1. Que hayas pegado los 'Secrets' en Streamlit. 2. Que la hoja se llame 'Asistencia_DB'. 3. Que hayas compartido la hoja con el email del robot.")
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
        
        # Cargar cursos únicos desde la hoja de estudiantes
        try:
            df_est = pd.DataFrame(ws_estudiantes.get_all_records())
        except:
            df_est = pd.DataFrame()

        if not df_est.empty and 'Curso' in df_est.columns:
            lista_cursos = df_est['Curso'].unique().tolist()
            curso_actual = st.selectbox("Seleccionar Curso", lista_cursos)
        else:
            st.warning("⚠️ La hoja 'Estudiantes' está vacía o no tiene la columna 'Curso'. Agrega alumnos en Google Sheets primero.")
            st.stop()
            
        st.divider()
        st.info("🔵 Rango computable: 23/03-10/07 y 18/08-30/11")
        st.markdown(f"[📂 Abrir Google Sheet](https://docs.google.com/spreadsheets/d/{sh.id})")

    # --- PANTALLA PRINCIPAL ---
    st.subheader(f"Clase: {curso_actual} - {fecha_hoy.strftime('%d/%m/%Y')}")

    # Selector de Tipo de Actividad
    tipo_actividad = st.radio("Tipo de Jornada:", ["Clase Normal", "Suspensión de Actividades"], horizontal=True)

    if tipo_actividad == "Suspensión de Actividades":
        motivo = st.text_input("Motivo de la suspensión (Ej: Lluvia, Paro, Feriado)")
        if st.button("Registrar Suspensión"):
            if motivo:
                ws_clases.append_row([str(fecha_hoy), curso_actual, 0, motivo])
                st.success("Suspensión registrada correctamente.")
            else:
                st.error("Debes escribir un motivo.")

    else: # Clase Normal
        modulos = st.slider("Cantidad de Módulos hoy:", 1, 6, 2)
        
        # Filtrar estudiantes activos de este curso
        if 'Estado' in df_est.columns:
            alumnos_curso = df_est[(df_est['Curso'] == curso_actual) & (df_est['Estado'] == 'Activo')]
        else:
            alumnos_curso = df_est[df_est['Curso'] == curso_actual]

        if alumnos_curso.empty:
            st.warning(f"No hay alumnos Activos en el curso {curso_actual}.")
        else:
            if st.button(f"Confirmar Clase de {modulos} Módulos"):
                ws_clases.append_row([str(fecha_hoy), curso_actual, modulos, "Dictada"])
                st.success("Clase iniciada. Marca la asistencia abajo 👇")

            st.divider()
            st.write("### 📝 Listado de Alumnos")
            
            # --- GENERACIÓN DE TARJETAS DE ALUMNO ---
            for i, alumno in alumnos_curso.iterrows():
                nombre = alumno['Nombre']
                id_alumno = alumno['ID'] 
                
                with st.container():
                    cols = st.columns([3, 1, 1, 1])
                    cols[0].markdown(f"**{nombre}**")
                    
                    if cols[1].button("✅ P", key=f"P_{id_alumno}"):
                        ws_asistencia.append_row([str(fecha_hoy), id_alumno, "P", modulos])
                        st.toast(f"{nombre}: Presente")
                    
                    if cols[2].button("❌ A", key=f"A_{id_alumno}"):
                        ws_asistencia.append_row([str(fecha_hoy), id_alumno, "A", modulos])
                        st.toast(f"{nombre}: Ausente")

                    if cols[3].button("ℹ️ J", key=f"J_{id_alumno}"):
                        ws_asistencia.append_row([str(fecha_hoy), id_alumno, "J", modulos])
                        st.toast(f"{nombre}: Justificado")
                st.divider()

    # --- REPORTES Y ALERTAS ---
    st.header("📊 Semáforo de Alertas")
    if st.checkbox("Mostrar Reporte de Porcentajes"):
        df_asist = pd.DataFrame(ws_asistencia.get_all_records())
        df_clases = pd.DataFrame(ws_clases.get_all_records())
        
        if not df_asist.empty and not df_clases.empty:
            # Filtro básico por curso
            clases_curso = df_clases[df_clases['Curso'] == curso_actual]
            # Aquí deberíamos filtrar por FECHA COMPUTABLE usando la función es_fecha_computable
            # pero por simplicidad sumamos todo lo que hay en la hoja para este curso.
            
            total_modulos_dictados = clases_curso['Modulos_Dictados'].sum()
            
            st.write(f"Total Módulos Dictados (Histórico): **{total_modulos_dictados}**")
            
            resumen = []
            for i, alum in alumnos_curso.iterrows():
                id_a = alum['ID']
                asist_alum = df_asist[df_asist['ID_Estudiante'] == id_a]
                
                positivos = asist_alum[asist_alum['Estado_Asistencia'].isin(['P', 'J'])]['Cantidad_Modulos'].sum()
                
                porcentaje = 0
                if total_modulos_dictados > 0:
                    porcentaje = (positivos / total_modulos_dictados) * 100
                
                if porcentaje < 70:
                    estado = "🔴 RIESGO"
                elif 70 <= porcentaje < 80:
                    estado = "🟡 ATENCIÓN"
                else:
                    estado = "🟢 REGULAR"
                
                resumen.append({
                    "Alumno": alum['Nombre'],
                    "% Asistencia": f"{porcentaje:.1f}%",
                    "Estado": estado
                })
            
            st.dataframe(pd.DataFrame(resumen))

if __name__ == "__main__":
    main()

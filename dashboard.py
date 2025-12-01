import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
import numpy as np

# ==============================================================================
# 1. CONFIGURAÇÃO E CONEXÃO
# ==============================================================================
st.set_page_config(page_title="Dashboard Epidemiológico - Pará", layout="wide")

# Conexão com o Banco
CONEXAO_BD = "postgresql://postgres:1234@localhost:5432/projetoisaac"

@st.cache_data
def carregar_dados():
    engine = create_engine(CONEXAO_BD)
    
    # QUERY SEGURA: Traz apenas dados 1-para-1.
    # Removemos tabelas que causam duplicação (teste, sintomas, vacina_doses)
    query = """
    SELECT 
        n.id_notificacao,
        n.datanotificacao,
        n.municipionotificacao,
        n.estadonotificacao,
        p.idade,
        p.sexo,
        p.racacor,
        p.profissionalsaude,
        p.codigorecebeuvacina,
        d.classificacaofinal,
        d.evolucaocaso
    FROM notificacao n
    JOIN paciente p ON n.id_paciente = p.id_paciente
    LEFT JOIN desfecho d ON n.id_notificacao = d.id_notificacao
    WHERE n.estadonotificacao = 'Pará'
    """
    df = pd.read_sql(query, engine)
    
    # --- TRAVA DE SEGURANÇA ---
    # Garante que cada notificação apareça apenas UMA vez.
    # Se o SQL trouxe duplicatas por algum motivo, o Python remove aqui.
    tamanho_antes = len(df)
    df = df.drop_duplicates(subset=['id_notificacao'])
    
    return df, tamanho_antes

# Coordenadas (Mockup)
COORDENADAS_PA = {
    'Belém': [-1.4558, -48.4902], 'Ananindeua': [-1.3636, -48.3733],
    'Santarém': [-2.4430, -54.7083], 'Marabá': [-5.3686, -49.1176],
    'Parauapebas': [-6.0675, -49.9022], 'Castanhal': [-1.2964, -47.9244],
    'Tucuruí': [-3.7663, -49.6722], 'Altamira': [-3.2034, -52.2134],
    'Itaituba': [-4.2763, -55.9836], 'Redenção': [-8.0242, -50.0317]
}

try:
    with st.spinner('Carregando dados...'):
        df, qtd_bruta = carregar_dados()
except Exception as e:
    st.error(f"Erro de conexão: {e}")
    st.stop()

# ==============================================================================
# 2. BARRA LATERAL (FILTROS)
# ==============================================================================
st.sidebar.title("Filtros")
cidades = st.sidebar.multiselect("Selecione Município(s)", options=sorted(df['municipionotificacao'].unique()))

df_filtrado = df.copy()
if cidades:
    df_filtrado = df_filtrado[df_filtrado['municipionotificacao'].isin(cidades)]

# ==============================================================================
# 3. KPIs
# ==============================================================================
st.title("Dashboard Epidemiológico: Síndrome Gripal (Pará)")

# Debug (Aparece pequeno se houver discrepância)
if len(df) != qtd_bruta:
    st.caption(f"Nota: O sistema removeu automaticamente {qtd_bruta - len(df)} linhas duplicadas do banco.")

total_casos = len(df_filtrado)
# Filtro insensível a maiúsculas/minúsculas
confirmados = len(df_filtrado[df_filtrado['classificacaofinal'].astype(str).str.contains('Confirmado', case=False, na=False)])
obitos = len(df_filtrado[df_filtrado['evolucaocaso'].astype(str).str.contains('Óbito', case=False, na=False)])
taxa_letalidade = (obitos / confirmados * 100) if confirmados > 0 else 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Notificações", f"{total_casos:,.0f}")
col2.metric("Casos Confirmados", f"{confirmados:,.0f}")
col3.metric("Óbitos", f"{obitos}")
col4.metric("Taxa de Letalidade", f"{taxa_letalidade:.2f}%")

# ==============================================================================
# 4. GRÁFICOS
# ==============================================================================
tab1, tab2, tab3, tab4, tab5 = st.tabs(["📈 Evolução", "👥 Perfil", "💉 Vacinação", "🗺️ Mapa", "🤖 IA Preditiva"])

with tab1:
    st.subheader("Curva Epidemiológica")
    if not df_filtrado.empty:
        df_tempo = df_filtrado.groupby(pd.to_datetime(df_filtrado['datanotificacao'])).size().reset_index(name='Casos')
        fig_tempo = px.line(df_tempo, x='datanotificacao', y='Casos', title='Casos por Dia')
        st.plotly_chart(fig_tempo, use_container_width=True)

with tab2:
    col_a, col_b = st.columns(2)
    with col_a:
        fig_sexo = px.pie(df_filtrado, names='sexo', title='Distribuição por Sexo')
        st.plotly_chart(fig_sexo, use_container_width=True)
    with col_b:
        # Remove idades nulas e 0 (se quiser focar em >0)
        idades_validas = df_filtrado[df_filtrado['idade'] > 0]['idade']
        fig_idade = px.histogram(idades_validas, x='idade', nbins=20, title='Faixa Etária')
        st.plotly_chart(fig_idade, use_container_width=True)

with tab3:
    st.subheader("Relação Vacina x Resultado")
    df_vac = df_filtrado.copy()
    df_vac['Status'] = df_vac['codigorecebeuvacina'].map({1: 'Sim', 2: 'Não'}).fillna('Ignorado')
    df_vac['Resultado'] = df_vac['classificacaofinal'].apply(lambda x: 'Confirmado' if str(x).startswith('Confirmado') else 'Descartado/Outro')
    
    fig_vac = px.histogram(df_vac, x="Status", color="Resultado", barmode='group')
    st.plotly_chart(fig_vac, use_container_width=True)

with tab4:
    st.subheader("Mapa de Calor")
    df_mapa = df_filtrado['municipionotificacao'].value_counts().reset_index()
    df_mapa.columns = ['municipio', 'casos']
    
    # Mapeia coordenadas
    df_mapa['lat'] = df_mapa['municipio'].map(lambda x: COORDENADAS_PA.get(x, [None, None])[0])
    df_mapa['lon'] = df_mapa['municipio'].map(lambda x: COORDENADAS_PA.get(x, [None, None])[1])
    df_mapa = df_mapa.dropna()

    if not df_mapa.empty:
        fig_map = px.density_mapbox(df_mapa, lat='lat', lon='lon', z='casos', radius=20,
                                    center=dict(lat=-3.7, lon=-52), zoom=5,
                                    mapbox_style="open-street-map")
        st.plotly_chart(fig_map, use_container_width=True)
    else:
        st.warning("Cidades sem coordenadas cadastradas.")

with tab5:
    st.subheader("🤖 Simulador de Risco (IA)")
    
    df_ml = df[['idade', 'sexo', 'profissionalsaude', 'classificacaofinal']].copy().dropna()
    df_ml['target'] = df_ml['classificacaofinal'].apply(lambda x: 1 if 'Confirmado' in str(x) else 0)
    
    if len(df_ml) > 50 and df_ml['target'].nunique() > 1:
        le_sexo = LabelEncoder()
        df_ml['sexo_code'] = le_sexo.fit_transform(df_ml['sexo'].astype(str))
        le_prof = LabelEncoder()
        df_ml['prof_code'] = le_prof.fit_transform(df_ml['profissionalsaude'].astype(str))

        X = df_ml[['idade', 'sexo_code', 'prof_code']]
        y = df_ml['target']
        
        modelo = LogisticRegression()
        modelo.fit(X, y)
        
        col1, col2, col3 = st.columns(3)
        id_input = col1.number_input("Idade", 0, 120, 30)
        sex_input = col2.selectbox("Sexo", df_ml['sexo'].unique())
        prof_input = col3.selectbox("Prof. Saúde", df_ml['profissionalsaude'].unique())
        
        if st.button("Calcular"):
            s_val = le_sexo.transform([sex_input])[0]
            p_val = le_prof.transform([prof_input])[0]
            prob = modelo.predict_proba([[id_input, s_val, p_val]])[0][1]
            st.metric("Probabilidade de Positivo", f"{prob:.1%}")
    else:
        st.warning("Dados insuficientes para IA.")
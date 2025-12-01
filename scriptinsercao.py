import pandas as pd
from sqlalchemy import create_engine
import numpy as np
import os

# -------------------------------------------------------------------
# PASSO 0: CONFIGURAÇÃO
# -------------------------------------------------------------------
PASTA_PROJETO = "C:/projetoGRANDE64"
NOME_ARQUIVO = "dados_limpos_para_banco.xlsx"
CAMINHO_COMPLETO = os.path.join(PASTA_PROJETO, NOME_ARQUIVO)
CONEXAO_BD = "postgresql://postgres:1234@localhost:5432/projetoisaac"

COLUNAS_PACIENTE_UNICO = ['idade', 'sexo', 'racacor', 'estado', 'municipio']

print(f"Iniciando script de carga v19 (Correção Duplicatas Vacina)...")

# -------------------------------------------------------------------
# PASSO 1: CONEXÃO E LEITURA
# -------------------------------------------------------------------
try:
    engine = create_engine(CONEXAO_BD)
    df = pd.read_excel(CAMINHO_COMPLETO)
    
    # Otimizações e Correções Iniciais
    df.dropna(how='all', inplace=True)
    df.columns = df.columns.str.lower()
    
    mapa_booleano = {'FALSO': False, 'falso': False, 'VERDADEIRO': True, 'verdadeiro': True, 'False': False, 'True': True}
    if 'excluido' in df.columns: df['excluido'] = df['excluido'].map(mapa_booleano).fillna(False)
    if 'validado' in df.columns: df['validado'] = df['validado'].map(mapa_booleano).fillna(False)

    print(f"Arquivo carregado. {len(df)} linhas.")
except Exception as e:
    print(f"ERRO: {e}"); exit()

# -------------------------------------------------------------------
# PASSO 2: PACIENTE
# -------------------------------------------------------------------
print("Inserindo Pacientes...")
colunas_paciente = COLUNAS_PACIENTE_UNICO + [
    'codigocontemcomunidadetradicional', 'estadoibge', 'municipioibge', 
    'profissionalsaude', 'profissionalseguranca', 'codigorecebeuvacina'
]
df_paciente = df[colunas_paciente].copy()
df_paciente.drop_duplicates(subset=COLUNAS_PACIENTE_UNICO, inplace=True)
try: df_paciente.to_sql('paciente', engine, if_exists='append', index=False)
except: pass

# Linkar IDs (Necessário para as próximas etapas)
df = pd.merge(df, pd.read_sql("SELECT * FROM paciente", engine), on=COLUNAS_PACIENTE_UNICO, how="left")

# -------------------------------------------------------------------
# PASSO 3: NOTIFICACAO
# -------------------------------------------------------------------
print("Inserindo Notificações...")
colunas_notificacao = [
    'id_paciente', 'source_id', 'datanotificacao', 'datainiciosintomas', 
    'estadonotificacao', 'estadonotificacaoibge', 'municipionotificacao', 
    'municipionotificacaoibge', 'origem', 'excluido', 'validado'
]
df_notificacao = df[colunas_notificacao].copy()
df_notificacao.drop_duplicates(subset=['source_id'], inplace=True)
try: df_notificacao.to_sql('notificacao', engine, if_exists='append', index=False)
except: pass

# Linkar IDs
df = pd.merge(df, pd.read_sql("SELECT id_notificacao, source_id FROM notificacao", engine), on='source_id', how="left")

# -------------------------------------------------------------------
# PASSO 4: PROFISSIONAL SAÚDE
# -------------------------------------------------------------------
print("Inserindo Profissional...")
df[['id_paciente', 'cbo']].dropna(subset=['cbo']).drop_duplicates('id_paciente').to_sql('profissionaldasaude', engine, if_exists='append', index=False)

# -------------------------------------------------------------------
# PASSO 5: VACINAS (CORRIGIDO)
# -------------------------------------------------------------------
print("Inserindo Vacinas (Normalizadas)...")

# 1. Renomeia
df_vac = df.rename(columns={
    'dataprimeiradose': 'data_aplicacao_1',
    'codigolaboratorioprimeiradose': 'laboratorio_1',
    'loteprimeiradose': 'lote_1',
    'datasegundadose': 'data_aplicacao_2',
    'codigolaboratoriosegundadose': 'laboratorio_2',
    'lotesegundadose': 'lote_2'
})

# 2. *** CORREÇÃO AQUI: Remove pacientes duplicados ***
# Como a vacina é do Paciente, e o paciente repete nas notificações, precisamos de unicidade.
df_vac = df_vac.drop_duplicates(subset=['id_paciente'])

# 3. Transforma Colunas em Linhas
df_vac_long = pd.wide_to_long(
    df_vac,
    stubnames=['data_aplicacao', 'laboratorio', 'lote'],
    i=['id_paciente'], 
    j='dose_num',
    sep='_'
).reset_index()

# 4. Limpeza e Inserção
df_vac_long = df_vac_long.dropna(subset=['data_aplicacao'])
df_vac_long['dose'] = df_vac_long['dose_num'].map({1: '1ª Dose', 2: '2ª Dose'})
cols_finais_vacina = ['id_paciente', 'dose', 'data_aplicacao', 'laboratorio', 'lote']
df_vac_long[cols_finais_vacina].to_sql('vacina', engine, if_exists='append', index=False)

# -------------------------------------------------------------------
# PASSO 6: ESTRATÉGIA E DETALHES
# -------------------------------------------------------------------
print("Inserindo Estratégias...")
cols_est = ['id_notificacao', 'codigoestrategiacovid', 'codigolocalrealizacaotestagem']
df[cols_est].dropna(subset=['id_notificacao']).drop_duplicates('id_notificacao').to_sql('estrategia_testagem', engine, if_exists='append', index=False)
df = pd.merge(df, pd.read_sql("SELECT id_estrategia, id_notificacao FROM estrategia_testagem", engine), on='id_notificacao', how="left")

df[['id_estrategia', 'codigobuscaativaassintomatico', 'outrobuscaativaassintomatico']].dropna(subset=['codigobuscaativaassintomatico']).drop_duplicates('id_estrategia').to_sql('detalhe_busca_ativa', engine, if_exists='append', index=False)
df[['id_estrategia', 'codigotriagempopulacaoespecifica', 'outrotriagempopulacaoespecifica']].dropna(subset=['codigotriagempopulacaoespecifica']).drop_duplicates('id_estrategia').to_sql('detalhe_triagem', engine, if_exists='append', index=False)
df[['id_estrategia', 'outrolocalrealizacaotestagem']].dropna(subset=['outrolocalrealizacaotestagem']).drop_duplicates('id_estrategia').to_sql('detalhe_local_testagem', engine, if_exists='append', index=False)

# -------------------------------------------------------------------
# PASSO 7: DESFECHO E TESTES
# -------------------------------------------------------------------
print("Inserindo Desfechos e Testes...")
df[['id_notificacao', 'evolucaocaso', 'classificacaofinal', 'dataencerramento']].dropna(subset=['evolucaocaso']).drop_duplicates('id_notificacao').to_sql('desfecho', engine, if_exists='append', index=False)

df_testes = df.rename(columns={
    'datacoletateste1': 'datacoletateste_1', 'codigoestadoteste1': 'codigoestadoteste_1', 'codigotipoteste1': 'codigotipoteste_1', 'codigofabricanteteste1': 'codigofabricanteteste_1', 'codigoresultadoteste1': 'codigoresultadoteste_1',
    'datacoletateste2': 'datacoletateste_2', 'codigoestadoteste2': 'codigoestadoteste_2', 'codigotipoteste2': 'codigotipoteste_2', 'codigofabricanteteste2': 'codigofabricanteteste_2', 'codigoresultadoteste2': 'codigoresultadoteste_2',
    'datacoletateste3': 'datacoletateste_3', 'codigoestadoteste3': 'codigoestadoteste_3', 'codigotipoteste3': 'codigotipoteste_3', 'codigofabricanteteste3': 'codigofabricanteteste_3', 'codigoresultadoteste3': 'codigoresultadoteste_3',
    'datacoletateste4': 'datacoletateste_4', 'codigoestadoteste4': 'codigoestadoteste_4', 'codigotipoteste4': 'codigotipoteste_4', 'codigofabricanteteste4': 'codigofabricanteteste_4', 'codigoresultadoteste4': 'codigoresultadoteste_4',
})
df_testes = df_testes.drop_duplicates('id_notificacao')
df_melt = pd.wide_to_long(df_testes, stubnames=['datacoletateste', 'codigoestadoteste', 'codigotipoteste', 'codigofabricanteteste', 'codigoresultadoteste'], i=['id_notificacao'], j='num', sep='_').reset_index()
cols_teste = ['id_notificacao', 'datacoletateste', 'codigoestadoteste', 'codigotipoteste', 'codigofabricanteteste', 'codigoresultadoteste']
df_melt.dropna(subset=['datacoletateste'])[cols_teste].to_sql('teste', engine, if_exists='append', index=False)

# -------------------------------------------------------------------
# PASSO 8: SINTOMAS E CONDIÇÕES (CONSOLIDADOS)
# -------------------------------------------------------------------
print("Inserindo Multivalorados...")
df_sint = df[['id_notificacao', 'sintomas']].dropna()
# Garante unicidade da notificação antes de explodir
df_sint = df_sint.drop_duplicates(subset=['id_notificacao'])
df_sint = df_sint.assign(s=df_sint['sintomas'].str.split(', ')).explode('s')
df_sint['sintoma'] = df_sint['s'].str.strip()
df_sint[['id_notificacao', 'sintoma']].dropna().drop_duplicates().to_sql('notificacao_sintoma', engine, if_exists='append', index=False)

df_cond = df[['id_notificacao', 'condicoes']].dropna()
df_cond = df_cond.drop_duplicates(subset=['id_notificacao'])
df_cond = df_cond.assign(c=df_cond['condicoes'].str.split(', ')).explode('c')
df_cond['condicao'] = df_cond['c'].str.strip()
df_cond[['id_notificacao', 'condicao']].dropna().drop_duplicates().to_sql('notificacao_condicao', engine, if_exists='append', index=False)

print("\n--- 🚀 SUCESSO TOTAL! ---")
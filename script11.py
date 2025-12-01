import pandas as pd
import numpy as np
import re

# -------------------------------------------------------------------
# PASSO 0: CONFIGURAÇÃO
# -------------------------------------------------------------------
NOME_ARQUIVO_ENTRADA = "dados.xlsx"
NOME_ARQUIVO_SAIDA = "dados_limpos_para_banco.xlsx" 

COLUNAS_DE_DATA = [
    'dataNotificacao',
    'dataInicioSintomas',
    'dataEncerramento',
    'dataPrimeiraDose',
    'dataSegundaDose',
    'dataColetaTeste1',
    'dataColetaTeste2',
    'dataColetaTeste3',
    'dataColetaTeste4'
]

# -------------------------------------------------------------------
# FUNÇÕES DE LIMPEZA
# -------------------------------------------------------------------
def limpeza_profunda_texto(serie):
    """Limpa campos de texto livre."""
    if not pd.api.types.is_string_dtype(serie):
        serie = serie.astype(str)
    serie = serie.str.replace(r'\d+', '', regex=True)
    serie = serie.str.replace(r'[^\w\s,]', '', regex=True)
    serie = serie.str.replace(r'\s*,\s*', ',', regex=True)
    serie = serie.str.replace(r',,+', ',', regex=True)
    serie = serie.str.strip(' ,')
    serie = serie.str.replace(r'\s+', ' ', regex=True)
    serie = serie.replace(r'^\s*$', np.nan, regex=True).replace('nan', np.nan)
    return serie

def normalizar_multivalor(texto):
    """Normaliza Sintomas (REMOVE números). Ex: 'tosse, febre'."""
    if pd.isnull(texto) or texto == 'Sem Informação':
        return texto
    texto = str(texto).lower()
    texto = re.sub(r'\d+', '', texto)
    texto = re.sub(r'[^\w\s,]', '', texto)
    texto = re.sub(r'\s*,\s*', ',', texto)
    texto = texto.strip(' ,')
    itens = [item.strip() for item in texto.split(',') if item.strip()]
    if not itens: return np.nan
    itens.sort()
    return ', '.join(itens)

def ordenar_numeros_vacina(texto):
    """
    Ordena apenas números. Ex: '3, 1' -> '1, 3'.
    Mantém Nulo se não tiver número.
    """
    if pd.isnull(texto) or str(texto).strip() == '':
        return np.nan
    
    # Converte para string e acha apenas os dígitos
    texto = str(texto)
    # Regex para pegar números inteiros separados por vírgula ou espaço
    itens = re.findall(r'\d+', texto)
    
    if not itens:
        return np.nan
    
    # Converte para inteiro para ordenar corretamente (1, 2, 10 em vez de 1, 10, 2)
    itens = [int(i) for i in itens]
    itens.sort()
    
    # Junta de volta como string "1, 2, 3"
    return ', '.join(map(str, itens))

print("Iniciando o pipeline de limpeza...")

# -------------------------------------------------------------------
# PASSO 1: CARREGAR OS DADOS
# -------------------------------------------------------------------
try:
    df = pd.read_excel(NOME_ARQUIVO_ENTRADA)
    print(f"Arquivo '{NOME_ARQUIVO_ENTRADA}' carregado. {len(df)} linhas encontradas.")
except FileNotFoundError:
    print(f"ERRO: Arquivo '{NOME_ARQUIVO_ENTRADA}' não encontrado.")
    exit()
except Exception as e:
    print(f"ERRO ao ler o arquivo: {e}")
    exit()

# -------------------------------------------------------------------
# PASSO 2: IMPUTAÇÃO DE DADOS FALTANTES (TEXTO)
# -------------------------------------------------------------------
print("Iniciando Passo 2: Imputação de dados faltantes...")

mapa_imputacao_texto = {
    'sexo': 'Sem Informação',
    'racaCor': 'Ignorado',
    'estado': 'Sem Informação',
    'municipio': 'Sem Informação',
    'profissionalSaude': 'Ignorado', 
    'sintomas': 'Sem Informação',
    'estadoNotificacao': 'Sem Informação',
    'municipioNotificacao': 'Sem Informação'
    # 'codigoDosesVacina' REMOVIDO DAQUI (Fica Nulo se vazio)
}

for coluna, valor_padrao in mapa_imputacao_texto.items():
    if coluna in df.columns:
        contagem_nulos = df[coluna].isnull().sum()
        if contagem_nulos > 0:
            df[coluna].fillna(valor_padrao, inplace=True)

# -------------------------------------------------------------------
# PASSO 3: PADRONIZAÇÃO DE CATEGORIAS
# -------------------------------------------------------------------
print("Iniciando Passo 3: Padronização de categorias...")

if 'sintomas' in df.columns:
    df['sintomas'] = df['sintomas'].apply(normalizar_multivalor)
if 'condicoes' in df.columns:
    df['condicoes'] = df['condicoes'].apply(normalizar_multivalor)

# *** ORDENAÇÃO DE VACINAS (NUMÉRICA) ***
if 'codigoDosesVacina' in df.columns:
    print("Ordenando doses de vacina (ex: '3, 1' -> '1, 3')...")
    df['codigoDosesVacina'] = df['codigoDosesVacina'].apply(ordenar_numeros_vacina)

mapa_racaCor = {'Parda': 'Parda', 'parda': 'Parda', 'Preta': 'Preta', 'Branca': 'Branca', 'Amarela': 'Amarela', 'Indígena': 'Indígena', 'Ignorado': 'Ignorado'}
df['racaCor'] = df['racaCor'].map(mapa_racaCor).fillna(df['racaCor'])
mapa_sexo = {'Masculino': 'Masculino', 'Feminino': 'Feminino', 'M': 'Masculino', 'F': 'Feminino', 'Sem Informação': 'Sem Informação'}
df['sexo'] = df['sexo'].map(mapa_sexo).fillna(df['sexo'])
mapa_evolucao = {'Cura': 'Cura', 'Óbito': 'Óbito', 'Internado': 'Internado', 'Em tratamento domiciliar': 'Em tratamento domiciliar'}
df['evolucaoCaso'] = df['evolucaoCaso'].map(mapa_evolucao).fillna(df['evolucaoCaso'])

# -------------------------------------------------------------------
# PASSO 3.5: LIMPEZA PROFUNDA E DE DEPENDÊNCIAS
# -------------------------------------------------------------------
print("Iniciando Passo 3.5: Limpando colunas dependentes...")

colunas_outros_gatilho = {'outrosSintomas': 'sintomas', 'outrasCondicoes': 'condicoes'}
for col_outro, col_gatilho in colunas_outros_gatilho.items():
    if col_outro in df.columns:
        df[col_outro] = df[col_outro].where(df[col_gatilho].astype(str).str.contains('outros', na=False, case=False), np.nan)
        df[col_outro] = limpeza_profunda_texto(df[col_outro])

colunas_estrategia_gatilho = {
    'outroBuscaAtivaAssintomatico': ('codigoBuscaAtivaAssintomatico', 6),
    'outroTriagemPopulacaoEspecifica': ('codigoTriagemPopulacaoEspecifica', 6),
    'outroLocalRealizacaoTestagem': ('codigoLocalRealizacaoTestagem', 7) 
}

for col_outro, (col_gatilho, valor_padrao) in colunas_estrategia_gatilho.items():
    if col_outro in df.columns and col_gatilho in df.columns:
        df[col_outro] = df[col_outro].where(df[col_gatilho] == valor_padrao, np.nan)
        df[col_outro] = limpeza_profunda_texto(df[col_outro])

# Limpeza de datas de vacina se código for "Não"
if 'codigoRecebeuVacina' in df.columns:
    condicao_vacina = (df['codigoRecebeuVacina'] == 2) | (df['codigoRecebeuVacina'].isnull())
    df['dataPrimeiraDose'] = df['dataPrimeiraDose'].where(~condicao_vacina, np.nan)
    df['dataSegundaDose'] = df['dataSegundaDose'].where(~condicao_vacina, np.nan)
    df['codigoLaboratorioPrimeiraDose'] = df['codigoLaboratorioPrimeiraDose'].where(~condicao_vacina, np.nan)
    df['codigoLaboratorioSegundaDose'] = df['codigoLaboratorioSegundaDose'].where(~condicao_vacina, np.nan)

print("Limpeza de dependências concluída.")

# -------------------------------------------------------------------
# PASSO 4: CORREÇÃO DE DATAS
# -------------------------------------------------------------------
print("Iniciando Passo 4: Corrigindo formatos de data...")
for col in COLUNAS_DE_DATA: 
    if col in df.columns:
        df[col] = pd.to_datetime(df[col], errors='coerce') 
        
# -------------------------------------------------------------------
# PASSO 5: TRATAMENTO DE OUTLIERS
# -------------------------------------------------------------------
print("Iniciando Passo 5: Tratamento de outliers...")
condicao_outlier = (df['idade'] < 0) | (df['idade'] > 120)
contagem_outlier = condicao_outlier.sum()
if contagem_outlier > 0:
    df.loc[condicao_outlier, 'idade'] = np.nan 
    print(f"Foram transformados {contagem_outlier} registros de idade (outliers) em Nulo.")

# -------------------------------------------------------------------
# PASSO 6: REMOÇÃO DE DUPLICATAS
# -------------------------------------------------------------------
print("Iniciando Passo 6: Remoção de duplicatas...")
df.drop_duplicates(inplace=True)

# -------------------------------------------------------------------
# PASSO 7: EXPORTAÇÃO
# -------------------------------------------------------------------
print("\n--- 📊 RELATÓRIO DE INTEGRIDADE E LIMPEZA 📊 ---")
print(f"Total de linhas limpas (prontas para o banco): {len(df)}")

df.to_excel(NOME_ARQUIVO_SAIDA, index=False)
print(f"\nArquivo limpo salvo com sucesso em: '{NOME_ARQUIVO_SAIDA}'")
import pandas as pd
import numpy as np
import re # Importando a biblioteca de Expressões Regulares

# -------------------------------------------------------------------
# PASSO 0: CONFIGURAÇÃO
# -------------------------------------------------------------------
NOME_ARQUIVO_ENTRADA = "dados.xlsx"
NOME_ARQUIVO_SAIDA = "dados10.xlsx" 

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
# FUNÇÕES DE LIMPEZA (A FUNÇÃO 2 É NOVA)
# -------------------------------------------------------------------

def limpeza_profunda_texto(serie):
    """Limpa campos de texto livre (para 'outrosSintomas', etc.)"""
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

# *** NOVA FUNÇÃO (PASSO CHAVE PARA CORRIGIR "agua, fogo" vs "fogo, agua") ***
def normalizar_multivalor(texto):
    """
    Normaliza campos multivalorados (como sintomas e condicoes)
    para que a ordem não importe.
    Ex: "Tosse, Febre" e "Febre, Tosse" viram "Febre, Tosse"
    """
    if pd.isnull(texto):
        return np.nan
    
    # 1. Limpeza básica (lowercase, remove números e símbolos)
    texto = str(texto).lower()
    texto = re.sub(r'\d+', '', texto) # remove números
    texto = re.sub(r'[^\w\s,]', '', texto) # remove símbolos (exceto vírgula e \w)
    texto = re.sub(r'\s*,\s*', ',', texto) # padroniza vírgulas
    texto = texto.strip(' ,')

    # 2. Divide em uma lista, remove itens vazios e espaços extras
    itens = [item.strip() for item in texto.split(',') if item.strip()]
    
    # 3. Se a lista estiver vazia (ex: campo era "---"), retorna Nulo
    if not itens:
        return np.nan
        
    # 4. Ordena a lista alfabeticamente
    itens.sort()
    
    # 5. Junta de volta em um string padronizado (com ", ")
    return ', '.join(itens)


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

log_relatorio = {}
log_relatorio['total_linhas_antes'] = len(df)
log_relatorio['imputacoes'] = {} 
log_relatorio['remocoes'] = {}

# -------------------------------------------------------------------
# PASSO 2: IMPUTAÇÃO DE DADOS FALTANTES (TEXTO)
# -------------------------------------------------------------------
print("Iniciando Passo 2: Imputação de dados faltantes (Somente Texto)...")

mapa_imputacao_texto = {
    'sexo': 'Sem Informação',
    'racaCor': 'Ignorado',
    'estado': 'Sem Informação',
    'municipio': 'Sem Informação',
    'profissionalSaude': 'Ignorado', 
    'sintomas': 'Sem Informação', # Será aplicado antes da normalização
    'estadoNotificacao': 'Sem Informação',
    'municipioNotificacao': 'Sem Informação'
}

for coluna, valor_padrao in mapa_imputacao_texto.items():
    if coluna in df.columns:
        contagem_nulos = df[coluna].isnull().sum()
        if contagem_nulos > 0:
            df[coluna].fillna(valor_padrao, inplace=True)
            log_relatorio['imputacoes'][coluna] = contagem_nulos
            print(f"Preenchidas {contagem_nulos} linhas nulas na coluna '{coluna}' com '{valor_padrao}'.")

# -------------------------------------------------------------------
# PASSO 3: PADRONIZAÇÃO DE CATEGORIAS
# -------------------------------------------------------------------
print("Iniciando Passo 3: Padronização de categorias...")

# *** ALTERAÇÃO AQUI: APLICA A NORMALIZAÇÃO DE ORDEM ***
print("Normalizando campos multivalorados (sintomas, condicoes)...")
if 'sintomas' in df.columns:
    df['sintomas'] = df['sintomas'].apply(normalizar_multivalor)
if 'condicoes' in df.columns:
    df['condicoes'] = df['condicoes'].apply(normalizar_multivalor)

# Mapas de padronização (continua o mesmo)
mapa_racaCor = {'Parda': 'Parda', 'parda': 'Parda', 'Preta': 'Preta', 'Branca': 'Branca', 'Amarela': 'Amarela', 'Indígena': 'Indígena', 'Ignorado': 'Ignorado'}
df['racaCor'] = df['racaCor'].map(mapa_racaCor).fillna(df['racaCor'])
mapa_sexo = {'Masculino': 'Masculino', 'Feminino': 'Feminino', 'M': 'Masculino', 'F': 'Feminino', 'Sem Informação': 'Sem Informação'}
df['sexo'] = df['sexo'].map(mapa_sexo).fillna(df['sexo'])
mapa_evolucao = {'Cura': 'Cura', 'Óbito': 'Óbito', 'Internado': 'Internado', 'Em tratamento domiciliar': 'Em tratamento domiciliar'}
df['evolucaoCaso'] = df['evolucaoCaso'].map(mapa_evolucao).fillna(df['evolucaoCaso'])

# -------------------------------------------------------------------
# PASSO 3.5: LIMPEZA PROFUNDA E DE DEPENDÊNCIAS
# -------------------------------------------------------------------
print("Iniciando Passo 3.5: Limpando colunas dependentes e redundantes...")
if 'codigoDosesVacina' in df.columns:
    df.drop(columns=['codigoDosesVacina'], inplace=True)
    print("Coluna 'codigoDosesVacina' removida.")

colunas_outros_gatilho = {'outrosSintomas': 'sintomas', 'outrasCondicoes': 'condicoes'}
for col_outro, col_gatilho in colunas_outros_gatilho.items():
    if col_outro in df.columns:
        # A lógica de "gating" (só preenche se o gatilho tiver "outros")
        df[col_outro] = df[col_outro].where(df[col_gatilho].astype(str).str.contains('outros', na=False, case=False), np.nan)
        # Limpeza profunda do que sobrou
        df[col_outro] = limpeza_profunda_texto(df[col_outro])

colunas_estrategia_gatilho = {
    'outroBuscaAtivaAssintomatico': ('codigoBuscaAtivaAssintomatico', 6),
    'outroTriagemPopulacaoEspecifica': ('codigoTriagemPopulacaoEspecifica', 6),
    'outroLocalRealizacaoTestagem': ('codigoLocalRealizacaoTestagem', 8)
}
for col_outro, (col_gatilho, valor_padrao) in colunas_estrategia_gatilho.items():
    if col_outro in df.columns and col_gatilho in df.columns:
        df[col_outro] = df[col_outro].where(df[col_gatilho] == valor_padrao, np.nan)
        df[col_outro] = limpeza_profunda_texto(df[col_outro])

if 'codigoRecebeuVacina' in df.columns:
    condicao_vacina = (df['codigoRecebeuVacina'] == 2) | (df['codigoRecebeuVacina'].isnull())
    df['dataPrimeiraDose'] = df['dataPrimeiraDose'].where(~condicao_vacina, np.nan)
    df['dataSegundaDose'] = df['dataSegundaDose'].where(~condicao_vacina, np.nan)
    df['codigoLaboratorioPrimeiraDose'] = df['codigoLaboratorioPrimeiraDose'].where(~condicao_vacina, np.nan)
    df['codigoLaboratorioSegundaDose'] = df['codigoLaboratorioSegundaDose'].where(~condicao_vacina, np.nan)
if 'dataPrimeiraDose' in df.columns:
    condicao_dose1 = df['dataPrimeiraDose'].isnull()
    df['dataSegundaDose'] = df['dataSegundaDose'].where(~condicao_dose1, np.nan)
    df['codigoLaboratorioSegundaDose'] = df['codigoLaboratorioSegundaDose'].where(~condicao_dose1, np.nan)

print("Limpeza de dependências concluída.")

# -------------------------------------------------------------------
# PASSO 4: CORREÇÃO DE DATAS
# -------------------------------------------------------------------
print("Iniciando Passo 4: Corrigindo formatos de data...")
for col in COLUNAS_DE_DATA: 
    if col in df.columns:
        df[col] = pd.to_datetime(df[col], errors='coerce') 
        
# -------------------------------------------------------------------
# PASSO 5: TRATAMENTO DE OUTLIERS (NÃO REMOVE 0)
# -------------------------------------------------------------------
print("Iniciando Passo 5: Tratamento de outliers...")
condicao_outlier = (df['idade'] < 0) | (df['idade'] > 120)
contagem_outlier = condicao_outlier.sum()
if contagem_outlier > 0:
    df.loc[condicao_outlier, 'idade'] = np.nan 
    log_relatorio['imputacoes']['idade_outlier_para_nulo'] = contagem_outlier
    print(f"Foram transformados {contagem_outlier} registros de idade (outliers) em Nulo.")

# -------------------------------------------------------------------
# PASSO 6: REMOÇÃO DE DUPLICATAS (REQUISITO DA ETAPA 2)
# -------------------------------------------------------------------
print("Iniciando Passo 6: Remoção de duplicatas...")
tamanho_antes_duplicatas = len(df)
df.drop_duplicates(inplace=True)
linhas_removidas_duplicatas = tamanho_antes_duplicatas - len(df)
log_relatorio['remocoes']['duplicatas'] = linhas_removidas_duplicatas
print(f"Foram removidas {linhas_removidas_duplicatas} linhas duplicadas.")

# -------------------------------------------------------------------
# PASSO 7: RELATÓRIO FINAL E EXPORTAÇÃO
# -------------------------------------------------------------------
print("\n--- 📊 RELATÓRIO DE INTEGRIDADE E LIMPEZA 📊 ---")
log_relatorio['total_linhas_depois'] = len(df) 

print(f"Total de linhas no arquivo original: {log_relatorio['total_linhas_antes']}")
print("\nRegistros Imputados (preenchidos):")
for motivo, contagem in log_relatorio['imputacoes'].items():
    if contagem > 0:
        print(f"  - {motivo}: {contagem} linhas")

print("\nRegistros Removidos:")
for motivo, contagem in log_relatorio['remocoes'].items():
    if contagem > 0:
        print(f"  - {motivo}: {contagem}")

print(f"\nTotal de linhas limpas (prontas para o banco): {log_relatorio['total_linhas_depois']}")

df.to_excel(NOME_ARQUIVO_SAIDA, index=False)
print(f"\nArquivo limpo salvo com sucesso em: '{NOME_ARQUIVO_SAIDA}'")
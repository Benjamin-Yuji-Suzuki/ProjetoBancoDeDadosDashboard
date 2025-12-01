import pandas as pd
import numpy as np
import re
import unicodedata
from fuzzywuzzy import process

# -------------------------------------------------------------------
# PASSO 0: CONFIGURAÇÃO
# -------------------------------------------------------------------
NOME_ARQUIVO_ENTRADA = "dados.xlsx"
NOME_ARQUIVO_SAIDA = "dados_limpos_para_banco.xlsx" 

COLUNAS_DE_DATA = [
    'dataNotificacao', 'dataInicioSintomas', 'dataEncerramento',
    'dataPrimeiraDose', 'dataSegundaDose',
    'dataColetaTeste1', 'dataColetaTeste2', 'dataColetaTeste3', 'dataColetaTeste4'
]

# ===================================================================
# 1. LISTA BRANCA (GABARITO OFICIAL)
# ===================================================================
# A palavra "Outros" NÃO está aqui, então ela será rejeitada automaticamente.
VALID_SINTOMAS = [
    "Cefaleia", "Coriza", "Obstrução Nasal", "Dor de Garganta", "Tosse", 
    "Mialgia", "Artralgia", "Fadiga", "Febre", "Calafrios", 
    "Dispneia", "Saturação", "Dor Torácica",
    "Diarreia", "Vômito", "Náusea", "Dor Abdominal", "Cólica",
    "Anosmia", "Ageusia", "Assintomático", "Dor Retroorbital", "Dor Lombar",
    "Espirros", "Mal-estar", "Prostração", "Tremor", "Dor no Corpo",
    "Dor nos Olhos", "Irritação Ocular", "Odinofagia", "Alteração Tomográfica",
    "Sem Informação"
]

VALID_CONDICOES = [
    "Doença Cardíaca", "Hipertensão", "Diabetes", "Obesidade", 
    "Doença Respiratória", "Asma", "Bronquite", "Rinite/Sinusite",
    "Doença Renal", "Imunossupressão", "Neoplasia",
    "Gestante", "Puérpera", "Transtorno Mental", "Doença Neurológica",
    "Tabagismo", "Dislipidemia", "Alergia", "Sem Informação"
]

# Mapeamento explícito para limpeza e correção
AJUDA_DICIONARIO = {
    'dm': 'Diabetes', 'has': 'Hipertensão', 'dpoc': 'Doença Respiratória',
    'kbeca': 'Cefaleia', '0dinofagia': 'Odinofagia', 'dinofagia': 'Odinofagia',
    'tc vidro fosco': 'Alteração Tomográfica', 
    'dor de barriga': 'Dor Abdominal', 'estomago': 'Dor Abdominal',
    'falta de ar': 'Dispneia', 'cansaco': 'Fadiga', 'sat': 'Baixa Saturação',
    
    # TERMOS DELETADOS (Mapeados para None)
    'outros': None, 'outro': None, 'sintomas': None, 'nenhum': None, 
    'nao': None, 'sim': None, 'ignorado': None, 'sem informacao': None, 
    'paciente': None, 'usuario': None, 'refere': None, 'relata': None,
    'apresenta': None, 'obs': None, 'contato': None, 'isolamento': None,
    'monitoramento': None, 'alta': None, 'cura': None
}

# ===================================================================
# FUNÇÕES
# ===================================================================

def remover_acentos(texto):
    if not isinstance(texto, str): return str(texto)
    return ''.join(c for c in unicodedata.normalize('NFD', texto) if unicodedata.category(c) != 'Mn')

def limpeza_estrita(texto, lista_permitida, threshold=85):
    """Padroniza e Filtra apenas termos permitidos."""
    if pd.isnull(texto) or str(texto).strip() in ['', 'nan', 'Sem Informação', 'Ignorado']:
        return np.nan
    
    texto_limpo = str(texto).lower()
    texto_limpo = remover_acentos(texto_limpo)
    
    # Regex de Limpeza (O Lixeiro)
    texto_limpo = re.sub(r'\b(not|sint|exame|inicio|dia|mes|ano|data|resultado|amostra|coleta)\s*:?\s*\d*', ' ', texto_limpo)
    texto_limpo = re.sub(r'\b(igg|igm|iga|pcr|reagente|positivo|negativo)\b', ' ', texto_limpo)
    texto_limpo = re.sub(r'\b(20[1-2]\d)\b|\d{1,2}/\d{1,2}', ' ', texto_limpo)
    texto_limpo = re.sub(r'\b\d+\b', ' ', texto_limpo) 
    
    texto_limpo = re.sub(r'\s+e\s+', ',', texto_limpo) 
    texto_limpo = re.sub(r'[;/+.]', ',', texto_limpo)
    
    itens_sujos = [x.strip() for x in texto_limpo.split(',') if x.strip()]
    itens_validos = set()
    
    for item in itens_sujos:
        if len(item) < 3: continue
        
        # Verifica dicionário de ajuda/limpeza
        if item in AJUDA_DICIONARIO:
            ajuda = AJUDA_DICIONARIO[item]
            if ajuda: # Se não for None
                itens_validos.add(ajuda)
            continue # Se foi None, ignora e passa pro próximo
            
        # Fuzzy na lista branca
        melhor_match, pontuacao = process.extractOne(item, lista_permitida)
        
        if pontuacao >= threshold:
            itens_validos.add(melhor_match)

    if not itens_validos:
        return np.nan
        
    return ', '.join(sorted(list(itens_validos)))

def consolidar_colunas(linha, col_principal, col_outros):
    """
    Move dados válidos de 'Outros' para 'Principal'.
    Retorna a tupla (Principal_Atualizado, Outros_Limpo).
    """
    val_princ = linha[col_principal]
    val_outros = linha[col_outros]
    
    # Prepara listas dos valores atuais
    set_final = set()
    
    # Adiciona valores da coluna principal
    if pd.notnull(val_princ) and val_princ != 'Sem Informação':
        set_final.update([x.strip() for x in str(val_princ).split(',')])
        
    # Adiciona valores da coluna outros (Enriquecimento)
    if pd.notnull(val_outros) and val_outros != 'Sem Informação':
        set_final.update([x.strip() for x in str(val_outros).split(',')])
    
    # Remove "Outros" e "Sem Informação" se sobraram
    set_final.discard('Outros')
    set_final.discard('Sem Informação')
    
    # Se ficou vazio, define padrão
    if not set_final:
        return 'Sem Informação', np.nan
        
    # Resultado: Principal fica com TUDO, Outros fica VAZIO (pois já foi transferido)
    return ', '.join(sorted(list(set_final))), np.nan

def ordenar_numeros_vacina(texto):
    if pd.isnull(texto) or str(texto).strip() == '': return np.nan
    itens = re.findall(r'\d+', str(texto))
    if not itens: return np.nan
    itens = [int(i) for i in itens]
    itens.sort()
    return ', '.join(map(str, itens))

# -------------------------------------------------------------------
# EXECUÇÃO
# -------------------------------------------------------------------
print("Iniciando Pipeline v36 (Consolidação e Limpeza Total)...")

try:
    df = pd.read_excel(NOME_ARQUIVO_ENTRADA)
    print(f"Arquivo carregado. {len(df)} linhas.")
except Exception as e:
    print(f"Erro ao ler arquivo: {e}"); exit()

# 1. Preenchimento Inicial
mapa_imputacao = {
    'sexo': 'Sem Informação', 'racaCor': 'Ignorado', 'estado': 'Sem Informação',
    'municipio': 'Sem Informação', 'profissionalSaude': 'Ignorado', 
    'sintomas': 'Sem Informação', 'estadoNotificacao': 'Sem Informação',
    'municipioNotificacao': 'Sem Informação'
}
for col, val in mapa_imputacao.items():
    if col in df.columns: df[col] = df[col].fillna(val)

# 2. Limpeza Individual (Filtra Lixo)
print("Limpando textos...")
cols_limpeza = ['sintomas', 'outrosSintomas', 'condicoes', 'outrasCondicoes']
listas_validas = [VALID_SINTOMAS, VALID_SINTOMAS, VALID_CONDICOES, VALID_CONDICOES]

for col, lista in zip(cols_limpeza, listas_validas):
    if col in df.columns:
        df[col] = df[col].apply(lambda x: limpeza_estrita(x, lista))

# 3. Consolidação (Move Outros -> Principal)
print("Consolidando colunas...")
if 'sintomas' in df.columns and 'outrosSintomas' in df.columns:
    # Aplica a consolidação e atualiza as duas colunas de uma vez
    resultado = df.apply(lambda row: consolidar_colunas(row, 'sintomas', 'outrosSintomas'), axis=1, result_type='expand')
    df['sintomas'] = resultado[0]
    df['outrosSintomas'] = resultado[1] # Ficará vazio ou NaN

if 'condicoes' in df.columns and 'outrasCondicoes' in df.columns:
    resultado = df.apply(lambda row: consolidar_colunas(row, 'condicoes', 'outrasCondicoes'), axis=1, result_type='expand')
    df['condicoes'] = resultado[0]
    df['outrasCondicoes'] = resultado[1]

# 4. Estratégias
colunas_estrategia = {
    'outroBuscaAtivaAssintomatico': ('codigoBuscaAtivaAssintomatico', 6),
    'outroTriagemPopulacaoEspecifica': ('codigoTriagemPopulacaoEspecifica', 6),
    'outroLocalRealizacaoTestagem': ('codigoLocalRealizacaoTestagem', 7)
}
MAPA_ESTRATEGIA = {
    'contato': 'Contato com Caso', 'empresa': 'No Trabalho', 'trabalho': 'No Trabalho',
    'surto': 'Surto', 'espontanea': 'Demanda Espontânea', 'drive': 'Drive Thru',
    'hospital': 'Hospital', 'domicilio': 'Domicílio'
}
def limpeza_estrategia(texto):
    res = limpeza_estrita(texto, list(MAPA_ESTRATEGIA.values()))
    return res if res else np.nan

for col, (gatilho, val) in colunas_estrategia.items():
    if col in df.columns:
        df[col] = df[col].where(df[gatilho] == val, np.nan)
        df[col] = df[col].apply(limpeza_estrategia)

# 5. Vacinas e Datas
if 'codigoDosesVacina' in df.columns:
    df['codigoDosesVacina'] = df['codigoDosesVacina'].apply(ordenar_numeros_vacina)

mapa_racaCor = {'Parda': 'Parda', 'parda': 'Parda', 'Preta': 'Preta', 'Branca': 'Branca', 'Amarela': 'Amarela', 'Indígena': 'Indígena', 'Ignorado': 'Ignorado'}
df['racaCor'] = df['racaCor'].map(mapa_racaCor).fillna(df['racaCor'])
mapa_sexo = {'Masculino': 'Masculino', 'Feminino': 'Feminino', 'M': 'Masculino', 'F': 'Feminino', 'Sem Informação': 'Sem Informação'}
df['sexo'] = df['sexo'].map(mapa_sexo).fillna(df['sexo'])

for col in COLUNAS_DE_DATA:
    if col in df.columns: df[col] = pd.to_datetime(df[col], errors='coerce')

if 'codigoRecebeuVacina' in df.columns:
    condicao_vacina = (df['codigoRecebeuVacina'] == 2) | (df['codigoRecebeuVacina'].isnull())
    cols_limpar = ['dataPrimeiraDose', 'dataSegundaDose', 'codigoLaboratorioPrimeiraDose', 'codigoLaboratorioSegundaDose']
    for c in cols_limpar:
        if c in df.columns: df[c] = df[c].where(~condicao_vacina, np.nan)

# 6. Outliers e Duplicatas
print("Tratando outliers e duplicatas...")
df.loc[(df['idade'] < 0) | (df['idade'] > 120), 'idade'] = np.nan
df.drop_duplicates(inplace=True)

# Garante unicidade do ID
if 'source_id' in df.columns:
    df.drop_duplicates(subset=['source_id'], keep='first', inplace=True)

print(f"Total de linhas finais: {len(df)}")
df.to_excel(NOME_ARQUIVO_SAIDA, index=False)
print(f"Arquivo salvo: {NOME_ARQUIVO_SAIDA}")
from sqlalchemy import create_engine
import sys

# TENTE ESTAS SENHAS UMA POR UMA AQUI:
# Opção 1: 'postgres' (Padrão)
# Opção 2: 'admin'
# Opção 3: 'root'
# Opção 4: '123456'
SENHA_TESTE = "1234" 

print(f"--- Testando conexão com senha: {SENHA_TESTE} ---")

string_conexao = f"postgresql://postgres:{SENHA_TESTE}@localhost:5432/projetoisaac"

try:
    engine = create_engine(string_conexao)
    with engine.connect() as conn:
        print("✅ SUCESSO! A senha está correta.")
        print("Pode usar essa configuração no script principal.")
except Exception as e:
    # Tratamento para o erro do "ç" não travar o script
    erro_msg = str(e).encode('utf-8', 'replace').decode('utf-8', 'replace')
    print(f"❌ FALHA DE CONEXÃO.")
    print(f"O banco respondeu: {erro_msg}")
    print("\nDICA: Se o erro for 'password authentication failed', tente outra senha no código.")
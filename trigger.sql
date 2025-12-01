/* ========================================================
   ETAPA 3: AUTOMAÇÃO, AUDITORIA E VIEWS ANALÍTICAS
   ======================================================== */

-----------------------------------------------------------
-- BLOCO 1: SISTEMA DE AUDITORIA (RASTREABILIDADE)
-----------------------------------------------------------

-- 1.1. Tabela para guardar o histórico de mudanças
CREATE TABLE IF NOT EXISTS log_alteracoes (
    id_log SERIAL PRIMARY KEY,
    tabela_afetada VARCHAR(50) NOT NULL,
    operacao VARCHAR(10) NOT NULL, -- 'INSERT', 'UPDATE', 'DELETE'
    usuario_db VARCHAR(50) DEFAULT current_user,
    data_hora TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    dados_antigos JSONB, -- O que existia antes (para UPDATE/DELETE)
    dados_novos JSONB    -- O que passou a existir (para INSERT/UPDATE)
);

-- 1.2. Função Gatilho (Trigger) Genérica
-- Esta função detecta o tipo de operação e grava no log
CREATE OR REPLACE FUNCTION fn_auditoria_geral()
RETURNS TRIGGER AS $$
BEGIN
    IF (TG_OP = 'INSERT') THEN
        INSERT INTO log_alteracoes (tabela_afetada, operacao, dados_novos)
        VALUES (TG_TABLE_NAME, 'INSERT', row_to_json(NEW));
        RETURN NEW;
    ELSIF (TG_OP = 'UPDATE') THEN
        INSERT INTO log_alteracoes (tabela_afetada, operacao, dados_antigos, dados_novos)
        VALUES (TG_TABLE_NAME, 'UPDATE', row_to_json(OLD), row_to_json(NEW));
        RETURN NEW;
    ELSIF (TG_OP = 'DELETE') THEN
        INSERT INTO log_alteracoes (tabela_afetada, operacao, dados_antigos)
        VALUES (TG_TABLE_NAME, 'DELETE', row_to_json(OLD));
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- 1.3. Ativando a Auditoria nas Tabelas Críticas
-- Sempre que mexerem nessas tabelas, o log será gravado.

DROP TRIGGER IF EXISTS trg_auditoria_notificacao ON notificacao;
CREATE TRIGGER trg_auditoria_notificacao
AFTER INSERT OR UPDATE OR DELETE ON notificacao
FOR EACH ROW EXECUTE FUNCTION fn_auditoria_geral();

DROP TRIGGER IF EXISTS trg_auditoria_teste ON teste;
CREATE TRIGGER trg_auditoria_teste
AFTER INSERT OR UPDATE OR DELETE ON teste
FOR EACH ROW EXECUTE FUNCTION fn_auditoria_geral();

DROP TRIGGER IF EXISTS trg_auditoria_paciente ON paciente;
CREATE TRIGGER trg_auditoria_paciente
AFTER INSERT OR UPDATE OR DELETE ON paciente
FOR EACH ROW EXECUTE FUNCTION fn_auditoria_geral();


-----------------------------------------------------------
-- BLOCO 2: FUNÇÕES DE NEGÓCIO (INDICADORES AUTOMÁTICOS)
-----------------------------------------------------------

-- 2.1. Tabela para armazenar os indicadores calculados
CREATE TABLE IF NOT EXISTS indicadores_municipais (
    id_indicador SERIAL PRIMARY KEY,
    municipio VARCHAR(150),
    data_calculo DATE DEFAULT CURRENT_DATE,
    periodo_analisado VARCHAR(50),
    taxa_positividade DECIMAL(5,2),
    tempo_medio_sintoma_teste DECIMAL(5,2),
    pct_prof_saude_infectados DECIMAL(5,2)
);

-- 2.2. Função para calcular indicadores de um município
-- Exemplo de uso: SELECT fx_calcular_indicadores('Tucuruí', '2021-01-01', '2022-12-31');
CREATE OR REPLACE FUNCTION fx_calcular_indicadores(
    p_municipio VARCHAR, 
    p_data_inicio DATE, 
    p_data_fim DATE
)
RETURNS VOID AS $$
DECLARE
    v_total_testes INT;
    v_positivos INT;
    v_taxa_positividade DECIMAL(5,2);
    v_tempo_medio DECIMAL(5,2);
    v_total_profissionais INT;
    v_profissionais_positivos INT;
    v_pct_prof_saude DECIMAL(5,2);
BEGIN
    -- A. Taxa de Positividade (Considerando código 1 como Positivo/Detectável)
    -- Ajuste o 'IN (1)' se no seu dicionário houver outros códigos para positivo
    SELECT 
        COUNT(*),
        COUNT(*) FILTER (WHERE t.codigoresultadoteste = 1)
    INTO v_total_testes, v_positivos
    FROM teste t
    JOIN notificacao n ON t.id_notificacao = n.id_notificacao
    WHERE n.municipionotificacao = p_municipio
      AND n.datanotificacao BETWEEN p_data_inicio AND p_data_fim;

    IF v_total_testes > 0 THEN
        v_taxa_positividade := (v_positivos::DECIMAL / v_total_testes) * 100;
    ELSE
        v_taxa_positividade := 0;
    END IF;

    -- B. Tempo Médio (Início Sintomas -> Notificação)
    SELECT AVG(n.datanotificacao - n.datainiciosintomas)
    INTO v_tempo_medio
    FROM notificacao n
    WHERE n.municipionotificacao = p_municipio
      AND n.datanotificacao BETWEEN p_data_inicio AND p_data_fim
      AND n.datainiciosintomas IS NOT NULL
      AND n.datanotificacao >= n.datainiciosintomas;

    -- C. Percentual de Profissionais de Saúde Infectados
    -- Considera infectado quem tem 'Confirmado' na classificação final
    SELECT 
        COUNT(*),
        COUNT(*) FILTER (WHERE d.classificacaofinal ILIKE '%Confirmado%')
    INTO v_total_profissionais, v_profissionais_positivos
    FROM paciente p
    JOIN notificacao n ON p.id_paciente = n.id_paciente
    JOIN desfecho d ON n.id_notificacao = d.id_notificacao
    WHERE n.municipionotificacao = p_municipio
      AND n.datanotificacao BETWEEN p_data_inicio AND p_data_fim
      AND p.profissionalsaude = 'Sim';

    IF v_total_profissionais > 0 THEN
        v_pct_prof_saude := (v_profissionais_positivos::DECIMAL / v_total_profissionais) * 100;
    ELSE
        v_pct_prof_saude := 0;
    END IF;

    -- Grava o resultado
    INSERT INTO indicadores_municipais 
    (municipio, periodo_analisado, taxa_positividade, tempo_medio_sintoma_teste, pct_prof_saude_infectados)
    VALUES 
    (p_municipio, p_data_inicio || ' a ' || p_data_fim, COALESCE(v_taxa_positividade, 0), COALESCE(v_tempo_medio, 0), COALESCE(v_pct_prof_saude, 0));

END;
$$ LANGUAGE plpgsql;


-----------------------------------------------------------
-- BLOCO 3: VIEWS ANALÍTICAS (PARA O DASHBOARD)
-----------------------------------------------------------

-- 3.1. Visão Geral por Município e Mês
-- Facilita gráficos de linha (evolução temporal) e mapas.
CREATE OR REPLACE VIEW vw_casos_por_municipio AS
SELECT 
    n.municipionotificacao AS municipio,
    n.estadonotificacao AS estado,
    TO_CHAR(n.datanotificacao, 'YYYY-MM') AS mes_ano,
    COUNT(*) AS total_notificacoes,
    SUM(CASE WHEN d.classificacaofinal ILIKE '%Confirmado%' THEN 1 ELSE 0 END) AS casos_confirmados,
    SUM(CASE WHEN d.classificacaofinal ILIKE '%Descartado%' THEN 1 ELSE 0 END) AS casos_descartados,
    SUM(CASE WHEN d.evolucaocaso ILIKE '%Óbito%' THEN 1 ELSE 0 END) AS total_obitos,
    SUM(CASE WHEN d.evolucaocaso ILIKE '%Cura%' THEN 1 ELSE 0 END) AS total_curados
FROM notificacao n
LEFT JOIN desfecho d ON n.id_notificacao = d.id_notificacao
GROUP BY n.municipionotificacao, n.estadonotificacao, TO_CHAR(n.datanotificacao, 'YYYY-MM')
ORDER BY mes_ano DESC;

-- 3.2. Vacinação vs. Gravidade
-- Ajuda a responder: "A vacina reduziu casos graves?"
CREATE OR REPLACE VIEW vw_vacinacao_por_resultado AS
SELECT 
    CASE 
        WHEN p.codigorecebeuvacina = 1 THEN 'Vacinado'
        WHEN p.codigorecebeuvacina = 2 THEN 'Não Vacinado'
        ELSE 'Ignorado'
    END AS status_vacinal,
    COALESCE(d.classificacaofinal, 'Em Análise') AS resultado_final,
    COALESCE(d.evolucaocaso, 'Em Acompanhamento') AS evolucao,
    COUNT(*) AS total_pacientes
FROM paciente p
JOIN notificacao n ON p.id_paciente = n.id_paciente
LEFT JOIN desfecho d ON n.id_notificacao = d.id_notificacao
GROUP BY p.codigorecebeuvacina, d.classificacaofinal, d.evolucaocaso;

-- 3.3. Top Sintomas (Nuvem de Palavras)
-- Usa a tabela normalizada para contar facilmente.
CREATE OR REPLACE VIEW vw_sintomas_frequentes AS
SELECT 
    ns.sintoma,
    COUNT(*) AS frequencia
FROM notificacao_sintoma ns
JOIN notificacao n ON ns.id_notificacao = n.id_notificacao
JOIN desfecho d ON n.id_notificacao = d.id_notificacao
WHERE d.classificacaofinal ILIKE '%Confirmado%' -- Apenas casos confirmados de Covid
GROUP BY ns.sintoma
ORDER BY frequencia DESC;
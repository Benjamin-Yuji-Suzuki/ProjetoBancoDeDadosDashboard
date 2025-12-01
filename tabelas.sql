DROP SCHEMA public CASCADE;
CREATE SCHEMA public;
GRANT ALL ON SCHEMA public TO postgres;
GRANT ALL ON SCHEMA public TO public;

-- 1. PACIENTE
CREATE TABLE paciente (
    id_paciente SERIAL PRIMARY KEY,
    idade INT,
    sexo VARCHAR(50),
    racacor VARCHAR(50),
    codigocontemcomunidadetradicional VARCHAR(50),
    estado VARCHAR(50),
    estadoibge VARCHAR(20),
    municipio VARCHAR(150),
    municipioibge VARCHAR(20),
    profissionalsaude VARCHAR(20),
    profissionalseguranca VARCHAR(20),
    codigorecebeuvacina INT
);

-- 2. PROFISSIONAL DE SAUDE
CREATE TABLE profissionaldasaude (
    id_profissionaldasaude SERIAL PRIMARY KEY,
    id_paciente INT UNIQUE NOT NULL, 
    cbo TEXT, 
    FOREIGN KEY (id_paciente) REFERENCES paciente(id_paciente)
);

-- 3. VACINA (A SOLUÇÃO 3NF PERFEITA)
-- Substitui 'detalhe_vacinacao' e 'paciente_dose_vacina'
CREATE TABLE vacina (
    id_vacina SERIAL PRIMARY KEY,
    id_paciente INT NOT NULL, 
    dose VARCHAR(20), -- "1ª Dose", "2ª Dose"
    data_aplicacao TIMESTAMP,
    laboratorio VARCHAR(50),
    lote VARCHAR(100),
    FOREIGN KEY (id_paciente) REFERENCES paciente(id_paciente)
);

-- 4. NOTIFICACAO
CREATE TABLE notificacao (
    id_notificacao SERIAL PRIMARY KEY,
    id_paciente INT NOT NULL, 
    source_id VARCHAR(255) UNIQUE, 
    datanotificacao DATE,
    datainiciosintomas DATE,
    estadonotificacao VARCHAR(50),
    estadonotificacaoibge VARCHAR(20), 
    municipionotificacao VARCHAR(150),
    municipionotificacaoibge VARCHAR(20), 
    origem VARCHAR(100),
    excluido BOOLEAN,
    validado BOOLEAN,
    FOREIGN KEY (id_paciente) REFERENCES paciente(id_paciente)
);

-- 5. ESTRATEGIA
CREATE TABLE estrategia_testagem (
    id_estrategia SERIAL PRIMARY KEY,
    id_notificacao INT UNIQUE NOT NULL, 
    codigoestrategiacovid INT,
    codigolocalrealizacaotestagem INT,
    FOREIGN KEY (id_notificacao) REFERENCES notificacao(id_notificacao)
);

-- 6. DETALHES ESTRATEGIA
CREATE TABLE detalhe_busca_ativa (
    id_detalhe_busca SERIAL PRIMARY KEY,
    id_estrategia INT UNIQUE NOT NULL, 
    codigobuscaativaassintomatico INT,
    outrobuscaativaassintomatico TEXT,
    FOREIGN KEY (id_estrategia) REFERENCES estrategia_testagem(id_estrategia)
);

CREATE TABLE detalhe_triagem (
    id_detalhe_triagem SERIAL PRIMARY KEY,
    id_estrategia INT UNIQUE NOT NULL, 
    codigotriagempopulacaoespecifica INT,
    outrotriagempopulacaoespecifica TEXT,
    FOREIGN KEY (id_estrategia) REFERENCES estrategia_testagem(id_estrategia)
);

CREATE TABLE detalhe_local_testagem (
    id_detalhe_local SERIAL PRIMARY KEY,
    id_estrategia INT UNIQUE NOT NULL, 
    outrolocalrealizacaotestagem TEXT,
    FOREIGN KEY (id_estrategia) REFERENCES estrategia_testagem(id_estrategia)
);

-- 7. DESFECHO
CREATE TABLE desfecho (
    id_desfecho SERIAL PRIMARY KEY,
    id_notificacao INT UNIQUE NOT NULL, 
    evolucaocaso TEXT, 
    classificacaofinal TEXT, 
    dataencerramento DATE,
    FOREIGN KEY (id_notificacao) REFERENCES notificacao(id_notificacao)
);

-- 8. TESTE
CREATE TABLE teste (
    id_teste SERIAL PRIMARY KEY,
    id_notificacao INT NOT NULL, 
    datacoletateste DATE,
    codigoestadoteste INT,
    codigotipoteste INT,
    codigofabricanteteste INT,
    codigoresultadoteste INT,
    FOREIGN KEY (id_notificacao) REFERENCES notificacao(id_notificacao)
);

-- 9. SINTOMAS
CREATE TABLE notificacao_sintoma (
    id_notificacao_sintoma SERIAL PRIMARY KEY,
    id_notificacao INT NOT NULL, 
    sintoma VARCHAR(100) NOT NULL, 
    FOREIGN KEY (id_notificacao) REFERENCES notificacao(id_notificacao)
);

-- 10. CONDICOES
CREATE TABLE notificacao_condicao (
    id_notificacao_condicao SERIAL PRIMARY KEY,
    id_notificacao INT NOT NULL, 
    condicao VARCHAR(100) NOT NULL, 
    FOREIGN KEY (id_notificacao) REFERENCES notificacao(id_notificacao)
);
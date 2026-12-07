-- Salvado360 | Esquema completo v3 (MySQL 8.0+)
-- Projeto demonstrativo: utilize somente dados ficticios em desenvolvimento e portfolio.
-- As restricoes administrativas, judiciais ou financeiras NAO sao cadastradas nesta versao.
-- Elas devem ser verificadas por procedimentos externos e podem impedir ou atrasar a transferencia.

CREATE DATABASE IF NOT EXISTS salvado360
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

USE salvado360;

-- 1. Sinistros: registro inicial da ocorrencia.
CREATE TABLE IF NOT EXISTS sinistros (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    numero_sinistro VARCHAR(40) NOT NULL,
    data_ocorrencia DATE NOT NULL,
    data_abertura DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    nome_segurado VARCHAR(150) NULL,
    descricao_ocorrencia TEXT NULL,
    status_sinistro ENUM('ABERTO', 'EM_AVALIACAO', 'CLASSIFICADO', 'ENCERRADO') NOT NULL DEFAULT 'ABERTO',
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_sinistros_numero (numero_sinistro),
    KEY idx_sinistros_data_ocorrencia (data_ocorrencia),
    KEY idx_sinistros_status (status_sinistro)
) ENGINE=InnoDB;

-- 2. Veiculos: nesta primeira versao, cada sinistro possui um veiculo principal.
CREATE TABLE IF NOT EXISTS veiculos (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    sinistro_id BIGINT UNSIGNED NOT NULL,
    placa VARCHAR(10) NULL,
    marca VARCHAR(80) NOT NULL,
    modelo VARCHAR(100) NOT NULL,
    ano_fabricacao SMALLINT UNSIGNED NULL,
    ano_modelo SMALLINT UNSIGNED NULL,
    cor VARCHAR(40) NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_veiculos_sinistro (sinistro_id),
    KEY idx_veiculos_placa (placa),
    CONSTRAINT fk_veiculos_sinistros
      FOREIGN KEY (sinistro_id) REFERENCES sinistros (id)
      ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- 3. Avaliacao: guarda a classificacao atual do veiculo.
-- Resultado REPARAVEL: segue para reparacao e nao gera registro de salvado.
-- Resultado PT: permite a abertura do processo de salvado.
CREATE TABLE IF NOT EXISTS avaliacoes (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    sinistro_id BIGINT UNSIGNED NOT NULL,
    data_avaliacao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resultado ENUM('REPARAVEL', 'PT') NOT NULL,
    valor_estimado_reparo DECIMAL(12,2) NULL,
    parecer_tecnico TEXT NULL,
    nome_avaliador VARCHAR(120) NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uk_avaliacoes_sinistro (sinistro_id),
    KEY idx_avaliacoes_resultado (resultado),
    CONSTRAINT fk_avaliacoes_sinistros
      FOREIGN KEY (sinistro_id) REFERENCES sinistros (id)
      ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- 4. Salvados: criado somente quando a avaliacao classifica o veiculo como PT.
CREATE TABLE IF NOT EXISTS salvados (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    sinistro_id BIGINT UNSIGNED NOT NULL,
    numero_controle VARCHAR(40) NOT NULL,
    data_entrada DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status_documental ENUM(
      'AGUARDANDO_DOCUMENTOS',
      'DOCUMENTOS_RECEBIDOS',
      'EM_ANALISE',
      'PENDENCIA_DOCUMENTAL',
      'DOCUMENTACAO_REGULAR'
    ) NOT NULL DEFAULT 'AGUARDANDO_DOCUMENTOS',
    responsavel_atual VARCHAR(120) NULL,
    responsavel_atribuido_em DATETIME NULL,
    data_inicio_analise DATETIME NULL,
    data_conclusao_documental DATETIME NULL,
    observacoes TEXT NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_salvados_sinistro (sinistro_id),
    UNIQUE KEY uk_salvados_numero_controle (numero_controle),
    KEY idx_salvados_status_documental (status_documental),
    KEY idx_salvados_responsavel (responsavel_atual),
    KEY idx_salvados_data_entrada (data_entrada),
    CONSTRAINT fk_salvados_sinistros
      FOREIGN KEY (sinistro_id) REFERENCES sinistros (id)
      ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- 5. Documentos do salvado: catalogo flexivel por processo.
-- Os tipos/documentos exigidos podem variar conforme seguradora e situacao do veiculo.
CREATE TABLE IF NOT EXISTS documentos_salvado (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    salvado_id BIGINT UNSIGNED NOT NULL,
    nome_documento VARCHAR(150) NOT NULL,
    obrigatorio BOOLEAN NOT NULL DEFAULT TRUE,
    status_documento ENUM(
      'AGUARDANDO_RECEBIMENTO',
      'RECEBIDO',
      'EM_ANALISE',
      'VALIDADO',
      'NECESSITA_CORRECAO',
      'DISPENSADO'
    ) NOT NULL DEFAULT 'AGUARDANDO_RECEBIMENTO',
    data_recebimento DATETIME NULL,
    data_analise DATETIME NULL,
    responsavel_analise VARCHAR(120) NULL,
    observacao TEXT NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_documentos_salvado (salvado_id),
    KEY idx_documentos_status (status_documento),
    CONSTRAINT fk_documentos_salvado
      FOREIGN KEY (salvado_id) REFERENCES salvados (id)
      ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- 6. Anexos: metadados no MySQL; conteúdo binário no armazenamento local privado.
CREATE TABLE IF NOT EXISTS anexos_documentos (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    documento_id BIGINT UNSIGNED NOT NULL,
    nome_original VARCHAR(255) NOT NULL,
    caminho_armazenamento VARCHAR(255) NOT NULL,
    tipo_mime VARCHAR(100) NOT NULL,
    tamanho_bytes INT UNSIGNED NOT NULL,
    sha256 CHAR(64) NOT NULL,
    enviado_por VARCHAR(120) NULL,
    enviado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_anexo_documento_hash (documento_id, sha256),
    KEY idx_anexos_documento_data (documento_id, enviado_em),
    CONSTRAINT fk_anexos_documentos
      FOREIGN KEY (documento_id) REFERENCES documentos_salvado (id)
      ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- 7. Historico: trilha simples das principais movimentacoes do processo.
CREATE TABLE IF NOT EXISTS historico_eventos (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    sinistro_id BIGINT UNSIGNED NOT NULL,
    salvado_id BIGINT UNSIGNED NULL,
    tipo_evento VARCHAR(60) NOT NULL,
    descricao TEXT NOT NULL,
    responsavel VARCHAR(120) NULL,
    ocorrido_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_historico_sinistro_data (sinistro_id, ocorrido_em),
    KEY idx_historico_salvado_data (salvado_id, ocorrido_em),
    CONSTRAINT fk_historico_sinistros
      FOREIGN KEY (sinistro_id) REFERENCES sinistros (id)
      ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_historico_salvados
      FOREIGN KEY (salvado_id) REFERENCES salvados (id)
      ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

-- Visao resumida para apoiar listagens e indicadores do painel.
CREATE OR REPLACE VIEW vw_salvados_resumo AS
SELECT
    s.id AS salvado_id,
    s.numero_controle,
    si.numero_sinistro,
    si.data_ocorrencia,
    v.placa,
    v.marca,
    v.modelo,
    v.ano_fabricacao,
    v.ano_modelo,
    s.data_entrada,
    s.status_documental,
    s.responsavel_atual,
    s.responsavel_atribuido_em,
    s.data_inicio_analise,
    s.data_conclusao_documental,
    COUNT(d.id) AS quantidade_documentos,
    (SELECT COUNT(*)
       FROM anexos_documentos ad
       INNER JOIN documentos_salvado d2 ON d2.id = ad.documento_id
      WHERE d2.salvado_id = s.id) AS quantidade_anexos,
    SUM(CASE WHEN d.obrigatorio = TRUE
              AND d.status_documento NOT IN ('VALIDADO', 'DISPENSADO')
             THEN 1 ELSE 0 END) AS documentos_obrigatorios_pendentes
FROM salvados s
INNER JOIN sinistros si ON si.id = s.sinistro_id
INNER JOIN veiculos v ON v.sinistro_id = si.id
LEFT JOIN documentos_salvado d ON d.salvado_id = s.id
GROUP BY
    s.id, s.numero_controle, si.numero_sinistro, si.data_ocorrencia,
    v.placa, v.marca, v.modelo, v.ano_fabricacao, v.ano_modelo,
    s.data_entrada, s.status_documental, s.responsavel_atual,
    s.responsavel_atribuido_em, s.data_inicio_analise, s.data_conclusao_documental;

-- Observacao de regra de negocio:
-- O status DOCUMENTACAO_REGULAR indica que os documentos cadastrados foram conferidos.
-- Ele NAO garante, por si so, que a transferencia esteja juridicamente liberada.
-- Restricoes externas podem impedir ou atrasar a transferencia para a seguradora.

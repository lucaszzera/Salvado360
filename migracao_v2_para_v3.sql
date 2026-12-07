-- Salvado360 | migracao v2 -> v3 | MySQL 8.0+
-- Execute uma unica vez depois de instalar a versao 0.2.
-- Nao remove nem altera os registros documentais existentes.

USE salvado360;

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

-- O conteudo dos arquivos fica em UPLOAD_DIR, fora do banco de dados.
-- Faça backup do banco e da pasta de anexos em conjunto.

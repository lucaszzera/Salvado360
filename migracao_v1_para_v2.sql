-- Salvado360 | migracao v1 -> v2 | MySQL 8.0+
-- Execute uma única vez, depois de criar o banco com salvado360_v1.sql.
-- Não remove dados existentes.

USE salvado360;

ALTER TABLE salvados
    ADD COLUMN responsavel_atual VARCHAR(120) NULL AFTER status_documental,
    ADD COLUMN responsavel_atribuido_em DATETIME NULL AFTER responsavel_atual,
    ADD COLUMN data_inicio_analise DATETIME NULL AFTER responsavel_atribuido_em,
    ADD COLUMN data_conclusao_documental DATETIME NULL AFTER data_inicio_analise,
    ADD INDEX idx_salvados_responsavel (responsavel_atual);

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

-- Migração do Módulo de Balaústres (lojas_db)
-- Multi-tenancy por loja_id, 1 balaústre por sessão, cadeia de assinaturas (Secretário -> Orador -> VM).

CREATE TABLE IF NOT EXISTS balaustres (
    id SERIAL PRIMARY KEY,
    loja_id INTEGER NOT NULL REFERENCES lojas(id),
    sessao_id INTEGER NOT NULL UNIQUE REFERENCES sessoes_maconicas(id),
    documento_id INTEGER NULL REFERENCES documentos(id),
    numero_ata INTEGER NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'RASCUNHO',
    dados_formulario JSONB NOT NULL DEFAULT '{}'::jsonb,
    caminho_docx VARCHAR(512) NULL,
    caminho_pdf VARCHAR(512) NULL,
    hash_documento VARCHAR(64) NULL,
    versao INTEGER NOT NULL DEFAULT 1,
    observacao_devolucao TEXT NULL,
    criado_por_obreiro_id INTEGER NULL REFERENCES obreiros(id),
    criado_em TIMESTAMPTZ DEFAULT NOW(),
    atualizado_em TIMESTAMPTZ NULL,
    publicado_em TIMESTAMPTZ NULL
);

CREATE INDEX IF NOT EXISTS ix_balaustres_loja_id ON balaustres(loja_id);
CREATE INDEX IF NOT EXISTS ix_balaustres_status ON balaustres(status);
CREATE INDEX IF NOT EXISTS ix_balaustres_hash_documento ON balaustres(hash_documento);

CREATE TABLE IF NOT EXISTS assinaturas_balaustres (
    id SERIAL PRIMARY KEY,
    balaustre_id INTEGER NOT NULL REFERENCES balaustres(id) ON DELETE CASCADE,
    obreiro_id INTEGER NOT NULL REFERENCES obreiros(id),
    cargo_id INTEGER NOT NULL,
    papel VARCHAR(30) NOT NULL,
    ordem_etapa INTEGER NOT NULL,
    acao VARCHAR(30) NOT NULL DEFAULT 'APROVADO',
    hash_conteudo VARCHAR(64) NOT NULL,
    observacao TEXT NULL,
    assinado_em TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT uq_assinatura_balaustre_papel_acao UNIQUE (balaustre_id, papel, acao)
);

CREATE INDEX IF NOT EXISTS ix_assinaturas_balaustres_balaustre_id ON assinaturas_balaustres(balaustre_id);

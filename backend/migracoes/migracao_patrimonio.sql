-- Migração do Módulo de Controle de Patrimônio (lojas_db)
-- Arquitetura Modular Isolada: tabelas com prefixo pat_ e multi-tenancy por loja_id.

CREATE TABLE IF NOT EXISTS pat_locais_fisicos (
    id SERIAL PRIMARY KEY,
    loja_id INTEGER NOT NULL REFERENCES lojas(id),
    pai_id INTEGER NULL REFERENCES pat_locais_fisicos(id),
    nome VARCHAR(150) NOT NULL,
    tipo VARCHAR(50) NOT NULL DEFAULT 'Sala',
    descricao TEXT NULL,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em TIMESTAMPTZ DEFAULT NOW(),
    atualizado_em TIMESTAMPTZ NULL
);

CREATE INDEX IF NOT EXISTS ix_pat_locais_fisicos_loja_id ON pat_locais_fisicos(loja_id);
CREATE INDEX IF NOT EXISTS ix_pat_locais_fisicos_pai_id ON pat_locais_fisicos(pai_id);

CREATE TABLE IF NOT EXISTS pat_modelos_bens (
    id SERIAL PRIMARY KEY,
    loja_id INTEGER NOT NULL REFERENCES lojas(id),
    nome VARCHAR(200) NOT NULL,
    categoria VARCHAR(100) NOT NULL DEFAULT 'Geral',
    fabricante_modelo VARCHAR(150) NULL,
    descricao TEXT NULL,
    foto_referencia_caminho VARCHAR(500) NULL,
    valor_referencia DOUBLE PRECISION NULL,
    especificacoes_json JSONB NULL,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em TIMESTAMPTZ DEFAULT NOW(),
    atualizado_em TIMESTAMPTZ NULL
);

CREATE INDEX IF NOT EXISTS ix_pat_modelos_bens_loja_id ON pat_modelos_bens(loja_id);

CREATE TABLE IF NOT EXISTS pat_bens_patrimoniais (
    id SERIAL PRIMARY KEY,
    loja_id INTEGER NOT NULL REFERENCES lojas(id),
    modelo_id INTEGER NOT NULL REFERENCES pat_modelos_bens(id),
    local_atual_id INTEGER NULL REFERENCES pat_locais_fisicos(id),
    codigo_tombamento VARCHAR(60) NOT NULL,
    codigo_qr VARCHAR(64) NOT NULL UNIQUE,
    responsavel_obreiro_id INTEGER NULL REFERENCES obreiros(id),
    responsavel_nome VARCHAR(180) NULL,
    estado_conservacao VARCHAR(30) NOT NULL DEFAULT 'Bom',
    status VARCHAR(30) NOT NULL DEFAULT 'Ativo',
    data_aquisicao DATE NULL,
    valor_aquisicao DOUBLE PRECISION NULL,
    numero_nota_fiscal VARCHAR(80) NULL,
    observacoes TEXT NULL,
    foto_especifica_caminho VARCHAR(500) NULL,
    criado_em TIMESTAMPTZ DEFAULT NOW(),
    atualizado_em TIMESTAMPTZ NULL,
    CONSTRAINT uq_pat_loja_tombamento UNIQUE (loja_id, codigo_tombamento)
);

CREATE INDEX IF NOT EXISTS ix_pat_bens_loja_id ON pat_bens_patrimoniais(loja_id);
CREATE INDEX IF NOT EXISTS ix_pat_bens_codigo_qr ON pat_bens_patrimoniais(codigo_qr);
CREATE INDEX IF NOT EXISTS ix_pat_bem_loja_local_modelo ON pat_bens_patrimoniais(loja_id, local_atual_id, modelo_id);

CREATE TABLE IF NOT EXISTS pat_movimentacoes_bens (
    id SERIAL PRIMARY KEY,
    loja_id INTEGER NOT NULL REFERENCES lojas(id),
    bem_id INTEGER NOT NULL REFERENCES pat_bens_patrimoniais(id),
    local_origem_id INTEGER NULL REFERENCES pat_locais_fisicos(id),
    local_destino_id INTEGER NULL REFERENCES pat_locais_fisicos(id),
    responsavel_anterior_nome VARCHAR(180) NULL,
    responsavel_novo_nome VARCHAR(180) NULL,
    usuario_id_esigma VARCHAR(120) NULL,
    motivo VARCHAR(200) NULL,
    observacao TEXT NULL,
    criado_em TIMESTAMPTZ DEFAULT NOW(),
    atualizado_em TIMESTAMPTZ NULL
);

CREATE INDEX IF NOT EXISTS ix_pat_movimentacoes_bem_id ON pat_movimentacoes_bens(bem_id);

CREATE TABLE IF NOT EXISTS pat_inventarios (
    id SERIAL PRIMARY KEY,
    loja_id INTEGER NOT NULL REFERENCES lojas(id),
    local_id INTEGER NULL REFERENCES pat_locais_fisicos(id),
    titulo VARCHAR(200) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'Aberto',
    responsavel_nome VARCHAR(180) NULL,
    data_inicio TIMESTAMPTZ DEFAULT NOW(),
    data_fim TIMESTAMPTZ NULL,
    criado_em TIMESTAMPTZ DEFAULT NOW(),
    atualizado_em TIMESTAMPTZ NULL
);

CREATE INDEX IF NOT EXISTS ix_pat_inventarios_loja_id ON pat_inventarios(loja_id);

CREATE TABLE IF NOT EXISTS pat_itens_inventario (
    id SERIAL PRIMARY KEY,
    loja_id INTEGER NOT NULL REFERENCES lojas(id),
    inventario_id INTEGER NOT NULL REFERENCES pat_inventarios(id) ON DELETE CASCADE,
    bem_id INTEGER NOT NULL REFERENCES pat_bens_patrimoniais(id),
    local_esperado_id INTEGER NULL REFERENCES pat_locais_fisicos(id),
    local_encontrado_id INTEGER NULL REFERENCES pat_locais_fisicos(id),
    conferido BOOLEAN NOT NULL DEFAULT FALSE,
    conferido_em TIMESTAMPTZ NULL,
    metodo_conferencia VARCHAR(30) NULL,
    divergencia BOOLEAN NOT NULL DEFAULT FALSE,
    observacao TEXT NULL,
    criado_em TIMESTAMPTZ DEFAULT NOW(),
    atualizado_em TIMESTAMPTZ NULL,
    CONSTRAINT uq_pat_inventario_bem UNIQUE (inventario_id, bem_id)
);

CREATE INDEX IF NOT EXISTS ix_pat_itens_inventario_inv_id ON pat_itens_inventario(inventario_id);

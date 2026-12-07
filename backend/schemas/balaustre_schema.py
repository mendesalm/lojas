# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""
Schemas Pydantic para o Módulo de Balaústres (Atas de Sessões Maçônicas).
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


class BalaustreDadosFormulario(BaseModel):
    numero_sessao: Optional[str] = None
    classe_sessao: Optional[str] = None
    hora_inicio: Optional[str] = None
    dia_sessao: Optional[str] = None
    veneravel: Optional[str] = None
    primeiro_vigilante: Optional[str] = None
    segundo_vigilante: Optional[str] = None
    orador: Optional[str] = None
    secretario: Optional[str] = None
    tesoureiro: Optional[str] = None
    chanceler: Optional[str] = None
    data_sessao_anterior: Optional[str] = None
    emendas_tipo: str = "sem"  # "sem" | "com"
    emendas_texto: Optional[str] = None
    expediente_recebido: Optional[str] = None
    expediente_expedido: Optional[str] = None
    saco_proposta: Optional[str] = None
    ordem_dia: Optional[str] = None
    tempo_instrucao: Optional[str] = None
    tronco_beneficencia: Optional[str] = "R$ 0,00"
    palavra: Optional[str] = None
    encerramento: Optional[str] = None
    data_assinatura: Optional[str] = None


class BalaustreCreate(BaseModel):
    sessao_id: int
    numero_ata: Optional[int] = None
    dados_formulario: BalaustreDadosFormulario


class BalaustreUpdate(BaseModel):
    numero_ata: Optional[int] = None
    dados_formulario: BalaustreDadosFormulario


class BalaustreAcaoAprovacaoPayload(BaseModel):
    observacao: Optional[str] = Field(None, description="Parecer ou motivo de devolução (obrigatório ao devolver).")


class AssinaturaBalaustreResponse(BaseModel):
    id: int
    obreiro_id: int
    obreiro_nome: Optional[str] = None
    cargo_id: int
    papel: str
    ordem_etapa: int
    acao: str
    hash_conteudo: str
    observacao: Optional[str] = None
    assinado_em: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class BalaustreResumo(BaseModel):
    id: int
    loja_id: int
    sessao_id: int
    sessao_titulo: Optional[str] = None
    sessao_data: Optional[str] = None
    numero_ata: Optional[int] = None
    status: str
    versao: int
    documento_id: Optional[int] = None
    criado_em: Optional[datetime] = None
    publicado_em: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class BalaustreResponse(BalaustreResumo):
    dados_formulario: BalaustreDadosFormulario
    caminho_docx: Optional[str] = None
    caminho_pdf: Optional[str] = None
    hash_documento: Optional[str] = None
    observacao_devolucao: Optional[str] = None
    texto_renderizado: Optional[str] = None
    assinaturas: List[AssinaturaBalaustreResponse] = []

    model_config = ConfigDict(from_attributes=True)


class BalaustrePrePreenchimentoResponse(BaseModel):
    sessao_id: int
    numero_ata: Optional[int] = None
    dados_formulario: BalaustreDadosFormulario
    nome_loja: str
    numero_loja: Optional[str] = None
    filiacao_formatada: str
    endereco_templo: str
    oriente: str

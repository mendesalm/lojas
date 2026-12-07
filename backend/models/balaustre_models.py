# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""
Modelos SQLAlchemy do Módulo de Balaústres (Atas de Sessões Maçônicas).
Suporta preenchimento determinístico via template DOCX, fluxo de aprovação digital
em cadeia (Secretário -> Orador -> Venerável Mestre) e publicação oficial em `documentos`.
"""
import enum
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from models.models import BaseModel


class StatusBalaustreEnum(str, enum.Enum):
    RASCUNHO = "RASCUNHO"
    AGUARDANDO_ORADOR = "AGUARDANDO_ORADOR"
    AGUARDANDO_VM = "AGUARDANDO_VM"
    EM_CORRECAO = "EM_CORRECAO"
    PUBLICADO = "PUBLICADO"


class Balaustre(BaseModel):
    __tablename__ = "balaustres"

    id = Column(Integer, primary_key=True, index=True)
    loja_id = Column(Integer, ForeignKey("lojas.id"), nullable=False, index=True)
    sessao_id = Column(Integer, ForeignKey("sessoes_maconicas.id"), nullable=False, unique=True, index=True)
    documento_id = Column(Integer, ForeignKey("documentos.id"), nullable=True, index=True)

    numero_ata = Column(Integer, nullable=True)
    status = Column(String(30), nullable=False, default=StatusBalaustreEnum.RASCUNHO.value, index=True)
    dados_formulario = Column(JSON, nullable=False, default=dict)

    caminho_docx = Column(String(512), nullable=True)
    caminho_pdf = Column(String(512), nullable=True)
    hash_documento = Column(String(64), nullable=True, index=True)
    versao = Column(Integer, nullable=False, default=1)
    observacao_devolucao = Column(Text, nullable=True)

    criado_por_obreiro_id = Column(Integer, ForeignKey("obreiros.id"), nullable=True)
    criado_em = Column(DateTime(timezone=True), server_default=func.now())
    atualizado_em = Column(DateTime(timezone=True), onupdate=func.now())
    publicado_em = Column(DateTime(timezone=True), nullable=True)

    loja = relationship("Loja", backref="balaustres")
    sessao = relationship("SessaoMaconica", backref="balaustre")
    documento = relationship("Documento", backref="balaustre")
    criado_por = relationship("Obreiro", foreign_keys=[criado_por_obreiro_id])
    assinaturas = relationship(
        "AssinaturaBalaustre",
        back_populates="balaustre",
        cascade="all, delete-orphan",
        order_by="AssinaturaBalaustre.ordem_etapa",
    )


class AssinaturaBalaustre(BaseModel):
    __tablename__ = "assinaturas_balaustres"

    id = Column(Integer, primary_key=True, index=True)
    balaustre_id = Column(Integer, ForeignKey("balaustres.id", ondelete="CASCADE"), nullable=False, index=True)
    obreiro_id = Column(Integer, ForeignKey("obreiros.id"), nullable=False)
    cargo_id = Column(Integer, nullable=False)
    papel = Column(String(30), nullable=False)  # SECRETARIO, ORADOR, VENERAVEL_MESTRE
    ordem_etapa = Column(Integer, nullable=False)  # 1, 2, 3
    acao = Column(String(30), nullable=False, default="APROVADO")  # APROVADO, DEVOLVIDO
    hash_conteudo = Column(String(64), nullable=False)
    observacao = Column(Text, nullable=True)
    assinado_em = Column(DateTime(timezone=True), server_default=func.now())

    balaustre = relationship("Balaustre", back_populates="assinaturas")
    obreiro = relationship("Obreiro")

    __table_args__ = (
        UniqueConstraint("balaustre_id", "papel", "acao", name="uq_assinatura_balaustre_papel_acao"),
    )

# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""
Modelos de banco de dados do módulo de Controle de Patrimônio.

Arquitetura isolada (Monólito Modular):
- Todas as tabelas usam o prefixo `pat_` para facilitar eventual extração futura.
- Multi-tenancy lógico por `loja_id` (`ForeignKey("lojas.id")`).
- Separação entre Catálogo (`PatModeloBem`, 1 foto compartilhada) e
  Instância Física (`PatBemPatrimonial`, N tombamentos com QR Code único).
"""
import enum
import uuid

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy import Enum as SQLAlchemyEnum
from sqlalchemy.orm import relationship

from database import Base


class PatBaseModel(Base):
    __abstract__ = True
    criado_em = Column(DateTime(timezone=True), server_default=func.now())
    atualizado_em = Column(DateTime(timezone=True), onupdate=func.now())


class EstadoConservacaoEnum(str, enum.Enum):
    NOVO = "Novo"
    BOM = "Bom"
    REGULAR = "Regular"
    AVARIADO = "Avariado"
    INSERVIVEL = "Inservível"


class StatusBemEnum(str, enum.Enum):
    ATIVO = "Ativo"
    EM_MANUTENCAO = "Em Manutenção"
    BAIXADO = "Baixado"


class StatusInventarioEnum(str, enum.Enum):
    ABERTO = "Aberto"
    EM_ANDAMENTO = "Em Andamento"
    CONCLUIDO = "Concluído"
    CANCELADO = "Cancelado"


class MetodoConferenciaEnum(str, enum.Enum):
    QR_CODE = "QR Code"
    MANUAL = "Manual"
    FOTO_ASSISTIDA = "Foto Assistida"


class PatLocalFisico(PatBaseModel):
    """Hierarquia espacial em cascata (Unidade -> Prédio -> Andar -> Sala)."""
    __tablename__ = "pat_locais_fisicos"

    id = Column(Integer, primary_key=True, index=True)
    loja_id = Column(Integer, ForeignKey("lojas.id"), nullable=False, index=True)
    pai_id = Column(Integer, ForeignKey("pat_locais_fisicos.id"), nullable=True, index=True)

    nome = Column(String(150), nullable=False)
    tipo = Column(String(50), nullable=False, default="Sala")
    descricao = Column(Text, nullable=True)
    ativo = Column(Boolean, nullable=False, default=True)

    sublocais = relationship("PatLocalFisico", backref="local_pai", remote_side=[id])
    bens = relationship("PatBemPatrimonial", back_populates="local_atual")


class PatModeloBem(PatBaseModel):
    """Catálogo de modelos de bens patrimoniais (armazena a foto única de referência)."""
    __tablename__ = "pat_modelos_bens"

    id = Column(Integer, primary_key=True, index=True)
    loja_id = Column(Integer, ForeignKey("lojas.id"), nullable=False, index=True)

    nome = Column(String(200), nullable=False)
    categoria = Column(String(100), nullable=False, default="Geral")
    fabricante_modelo = Column(String(150), nullable=True)
    descricao = Column(Text, nullable=True)
    foto_referencia_caminho = Column(String(500), nullable=True)
    valor_referencia = Column(Float, nullable=True)
    especificacoes_json = Column(JSON, nullable=True)
    ativo = Column(Boolean, nullable=False, default=True)

    bens = relationship("PatBemPatrimonial", back_populates="modelo")


class PatBemPatrimonial(PatBaseModel):
    """Unidade física tombada (instância individual vinculada a um modelo de catálogo)."""
    __tablename__ = "pat_bens_patrimoniais"

    id = Column(Integer, primary_key=True, index=True)
    loja_id = Column(Integer, ForeignKey("lojas.id"), nullable=False, index=True)
    modelo_id = Column(Integer, ForeignKey("pat_modelos_bens.id"), nullable=False, index=True)
    local_atual_id = Column(Integer, ForeignKey("pat_locais_fisicos.id"), nullable=True, index=True)

    codigo_tombamento = Column(String(60), nullable=False)
    codigo_qr = Column(String(64), nullable=False, unique=True, index=True, default=lambda: str(uuid.uuid4()))

    responsavel_obreiro_id = Column(Integer, ForeignKey("obreiros.id"), nullable=True)
    responsavel_nome = Column(String(180), nullable=True)

    estado_conservacao = Column(
        SQLAlchemyEnum(EstadoConservacaoEnum),
        nullable=False,
        default=EstadoConservacaoEnum.BOM,
    )
    status = Column(
        SQLAlchemyEnum(StatusBemEnum),
        nullable=False,
        default=StatusBemEnum.ATIVO,
    )

    data_aquisicao = Column(Date, nullable=True)
    valor_aquisicao = Column(Float, nullable=True)
    numero_nota_fiscal = Column(String(80), nullable=True)
    observacoes = Column(Text, nullable=True)
    foto_especifica_caminho = Column(String(500), nullable=True)

    modelo = relationship("PatModeloBem", back_populates="bens")
    local_atual = relationship("PatLocalFisico", back_populates="bens")
    movimentacoes = relationship("PatMovimentacaoBem", back_populates="bem", order_by="PatMovimentacaoBem.id.desc()")

    __table_args__ = (
        UniqueConstraint("loja_id", "codigo_tombamento", name="uq_pat_loja_tombamento"),
        Index("ix_pat_bem_loja_local_modelo", "loja_id", "local_atual_id", "modelo_id"),
    )


class PatMovimentacaoBem(PatBaseModel):
    """Histórico auditável de transferências de local e mudança de custódia."""
    __tablename__ = "pat_movimentacoes_bens"

    id = Column(Integer, primary_key=True, index=True)
    loja_id = Column(Integer, ForeignKey("lojas.id"), nullable=False, index=True)
    bem_id = Column(Integer, ForeignKey("pat_bens_patrimoniais.id"), nullable=False, index=True)

    local_origem_id = Column(Integer, ForeignKey("pat_locais_fisicos.id"), nullable=True)
    local_destino_id = Column(Integer, ForeignKey("pat_locais_fisicos.id"), nullable=True)
    responsavel_anterior_nome = Column(String(180), nullable=True)
    responsavel_novo_nome = Column(String(180), nullable=True)
    usuario_id_esigma = Column(String(120), nullable=True)
    motivo = Column(String(200), nullable=True)
    observacao = Column(Text, nullable=True)

    bem = relationship("PatBemPatrimonial", back_populates="movimentacoes")


class PatInventario(PatBaseModel):
    """Campanha de conferência física de patrimônio (suporta sincronização offline)."""
    __tablename__ = "pat_inventarios"

    id = Column(Integer, primary_key=True, index=True)
    loja_id = Column(Integer, ForeignKey("lojas.id"), nullable=False, index=True)
    local_id = Column(Integer, ForeignKey("pat_locais_fisicos.id"), nullable=True)

    titulo = Column(String(200), nullable=False)
    status = Column(
        SQLAlchemyEnum(StatusInventarioEnum),
        nullable=False,
        default=StatusInventarioEnum.ABERTO,
    )
    responsavel_nome = Column(String(180), nullable=True)
    data_inicio = Column(DateTime(timezone=True), server_default=func.now())
    data_fim = Column(DateTime(timezone=True), nullable=True)

    itens = relationship("PatItemInventario", back_populates="inventario", cascade="all, delete-orphan")


class PatItemInventario(PatBaseModel):
    """Registro individual de conferência de um bem dentro de uma campanha de inventário."""
    __tablename__ = "pat_itens_inventario"

    id = Column(Integer, primary_key=True, index=True)
    loja_id = Column(Integer, ForeignKey("lojas.id"), nullable=False, index=True)
    inventario_id = Column(Integer, ForeignKey("pat_inventarios.id"), nullable=False, index=True)
    bem_id = Column(Integer, ForeignKey("pat_bens_patrimoniais.id"), nullable=False, index=True)

    local_esperado_id = Column(Integer, ForeignKey("pat_locais_fisicos.id"), nullable=True)
    local_encontrado_id = Column(Integer, ForeignKey("pat_locais_fisicos.id"), nullable=True)

    conferido = Column(Boolean, nullable=False, default=False)
    conferido_em = Column(DateTime(timezone=True), nullable=True)
    metodo_conferencia = Column(SQLAlchemyEnum(MetodoConferenciaEnum), nullable=True)
    divergencia = Column(Boolean, nullable=False, default=False)
    observacao = Column(Text, nullable=True)

    inventario = relationship("PatInventario", back_populates="itens")
    bem = relationship("PatBemPatrimonial")

    __table_args__ = (
        UniqueConstraint("inventario_id", "bem_id", name="uq_pat_inventario_bem"),
    )

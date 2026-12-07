# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""Schemas Pydantic v2 do módulo de Controle de Patrimônio."""
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from models.patrimonio_models import (
    EstadoConservacaoEnum,
    MetodoConferenciaEnum,
    StatusBemEnum,
    StatusInventarioEnum,
)


# ==============================================================================
# LOCAIS FÍSICOS (HIERARQUIA EM CASCATA)
# ==============================================================================
class LocalFisicoCreate(BaseModel):
    nome: str = Field(..., min_length=2, max_length=150)
    tipo: str = Field(default="Sala", max_length=50)
    pai_id: Optional[int] = None
    descricao: Optional[str] = None


class LocalFisicoUpdate(BaseModel):
    nome: Optional[str] = Field(default=None, min_length=2, max_length=150)
    tipo: Optional[str] = Field(default=None, max_length=50)
    pai_id: Optional[int] = None
    descricao: Optional[str] = None
    ativo: Optional[bool] = None


class LocalFisicoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    loja_id: int
    pai_id: Optional[int] = None
    nome: str
    tipo: str
    descricao: Optional[str] = None
    ativo: bool


class LocalArvoreNode(BaseModel):
    id: int
    pai_id: Optional[int] = None
    nome: str
    tipo: str
    total_bens_diretos: int = 0
    total_bens_acumulado: int = 0
    sublocais: List["LocalArvoreNode"] = Field(default_factory=list)


# ==============================================================================
# MODELOS DE BENS (CATÁLOGO - 1 FOTO COMPARTILHADA)
# ==============================================================================
class ModeloBemCreate(BaseModel):
    nome: str = Field(..., min_length=2, max_length=200)
    categoria: str = Field(default="Geral", max_length=100)
    fabricante_modelo: Optional[str] = Field(default=None, max_length=150)
    descricao: Optional[str] = None
    valor_referencia: Optional[float] = Field(default=None, ge=0)
    especificacoes_json: Optional[Dict[str, Any]] = None


class ModeloBemUpdate(BaseModel):
    nome: Optional[str] = Field(default=None, min_length=2, max_length=200)
    categoria: Optional[str] = Field(default=None, max_length=100)
    fabricante_modelo: Optional[str] = Field(default=None, max_length=150)
    descricao: Optional[str] = None
    valor_referencia: Optional[float] = Field(default=None, ge=0)
    especificacoes_json: Optional[Dict[str, Any]] = None
    ativo: Optional[bool] = None


class ModeloBemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    loja_id: int
    nome: str
    categoria: str
    fabricante_modelo: Optional[str] = None
    descricao: Optional[str] = None
    foto_referencia_caminho: Optional[str] = None
    valor_referencia: Optional[float] = None
    especificacoes_json: Optional[Dict[str, Any]] = None
    ativo: bool


# ==============================================================================
# BENS PATRIMONIAIS (INSTÂNCIAS FÍSICAS + CADASTRO EM LOTE)
# ==============================================================================
class BemPatrimonialCreate(BaseModel):
    modelo_id: int
    local_atual_id: Optional[int] = None
    codigo_tombamento: str = Field(..., min_length=1, max_length=60)
    responsavel_obreiro_id: Optional[int] = None
    responsavel_nome: Optional[str] = Field(default=None, max_length=180)
    estado_conservacao: EstadoConservacaoEnum = EstadoConservacaoEnum.BOM
    status: StatusBemEnum = StatusBemEnum.ATIVO
    data_aquisicao: Optional[date] = None
    valor_aquisicao: Optional[float] = Field(default=None, ge=0)
    numero_nota_fiscal: Optional[str] = Field(default=None, max_length=80)
    observacoes: Optional[str] = None


class CadastroLoteRequest(BaseModel):
    modelo_id: int
    local_atual_id: Optional[int] = None
    quantidade: int = Field(..., ge=1, le=2000)
    prefixo_tombamento: str = Field(default="PAT", min_length=1, max_length=20)
    numero_inicial: int = Field(default=1, ge=1)
    digitos_sequencia: int = Field(default=5, ge=1, le=10)
    responsavel_obreiro_id: Optional[int] = None
    responsavel_nome: Optional[str] = Field(default=None, max_length=180)
    estado_conservacao: EstadoConservacaoEnum = EstadoConservacaoEnum.NOVO
    data_aquisicao: Optional[date] = None
    valor_aquisicao: Optional[float] = Field(default=None, ge=0)
    numero_nota_fiscal: Optional[str] = Field(default=None, max_length=80)
    observacoes: Optional[str] = None


class BemResumoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    modelo_id: int
    local_atual_id: Optional[int] = None
    codigo_tombamento: str
    codigo_qr: str
    responsavel_nome: Optional[str] = None
    estado_conservacao: EstadoConservacaoEnum
    status: StatusBemEnum


class CadastroLoteResponse(BaseModel):
    quantidade_criada: int
    modelo_id: int
    primeiro_tombamento: str
    ultimo_tombamento: str
    bens: List[BemResumoResponse]


class MovimentacaoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    local_origem_id: Optional[int] = None
    local_destino_id: Optional[int] = None
    responsavel_anterior_nome: Optional[str] = None
    responsavel_novo_nome: Optional[str] = None
    motivo: Optional[str] = None
    observacao: Optional[str] = None
    criado_em: Optional[datetime] = None


class BemDetalheResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    loja_id: int
    modelo_id: int
    modelo_nome: str
    modelo_categoria: str
    foto_efetiva_disponivel: bool
    local_atual_id: Optional[int] = None
    local_atual_nome: Optional[str] = None
    codigo_tombamento: str
    codigo_qr: str
    responsavel_obreiro_id: Optional[int] = None
    responsavel_nome: Optional[str] = None
    estado_conservacao: EstadoConservacaoEnum
    status: StatusBemEnum
    data_aquisicao: Optional[date] = None
    valor_aquisicao: Optional[float] = None
    numero_nota_fiscal: Optional[str] = None
    observacoes: Optional[str] = None
    movimentacoes: List[MovimentacaoResponse] = Field(default_factory=list)


class GrupoModeloResumo(BaseModel):
    """Agrupamento de bens por modelo dentro de um local (visão em cascata)."""
    modelo_id: int
    modelo_nome: str
    categoria: str
    possui_foto: bool
    quantidade_total: int
    quantidade_ativos: int
    quantidade_manutencao: int
    tombamento_exemplo_inicial: str
    tombamento_exemplo_final: str


class MovimentarBemRequest(BaseModel):
    local_destino_id: Optional[int] = None
    responsavel_obreiro_id: Optional[int] = None
    responsavel_nome: Optional[str] = Field(default=None, max_length=180)
    estado_conservacao: Optional[EstadoConservacaoEnum] = None
    status: Optional[StatusBemEnum] = None
    motivo: str = Field(default="Transferência de local", max_length=200)
    observacao: Optional[str] = None


class EtiquetasPdfRequest(BaseModel):
    bem_ids: List[int] = Field(..., min_length=1, max_length=2000)
    url_base_qr: Optional[str] = Field(
        default=None,
        description="Prefixo opcional de URL para compor o conteúdo do QR Code",
    )


# ==============================================================================
# INVENTÁRIO / CONFERÊNCIA (ONLINE E OFFLINE-FIRST)
# ==============================================================================
class InventarioCreate(BaseModel):
    titulo: str = Field(..., min_length=3, max_length=200)
    local_id: Optional[int] = None
    responsavel_nome: Optional[str] = Field(default=None, max_length=180)


class ConferenciaItemInput(BaseModel):
    codigo_qr: Optional[str] = None
    bem_id: Optional[int] = None
    local_encontrado_id: Optional[int] = None
    metodo_conferencia: MetodoConferenciaEnum = MetodoConferenciaEnum.QR_CODE
    observacao: Optional[str] = None


class SincronizarOfflineRequest(BaseModel):
    conferencias: List[ConferenciaItemInput] = Field(..., min_length=1)


class InventarioResumoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    loja_id: int
    local_id: Optional[int] = None
    titulo: str
    status: StatusInventarioEnum
    responsavel_nome: Optional[str] = None
    data_inicio: Optional[datetime] = None
    data_fim: Optional[datetime] = None
    total_itens: int = 0
    total_conferidos: int = 0
    total_divergencias: int = 0


# ==============================================================================
# IMPORTAÇÃO CSV EM LOTE
# ==============================================================================
class ImportacaoCsvErro(BaseModel):
    linha: int
    motivo: str


class ImportacaoCsvResponse(BaseModel):
    total_linhas: int
    importados: int
    ignorados_duplicados: int
    modelos_criados: int
    locais_criados: int
    erros: List[ImportacaoCsvErro] = Field(default_factory=list)

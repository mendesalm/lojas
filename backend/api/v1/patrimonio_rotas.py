# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""Rotas da API v1 para o módulo de Controle de Patrimônio."""
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from core.constants import CARGOS_PATRIMONIO
from core.dependencies import (
    UsuarioEsigma,
    _e_webmaster_da_loja,
    _possui_cargos_na_loja,
    exigir_gestao_patrimonio_da_loja,
    get_db,
    get_usuario_e_obreiro,
)
from core.resolver_loja import resolver_loja_id_ou_404
from models.models import Loja, Obreiro
from models.patrimonio_models import EstadoConservacaoEnum, StatusBemEnum
from schemas.patrimonio_schema import (
    BemDetalheResponse,
    BemPatrimonialCreate,
    BemResumoResponse,
    CadastroLoteRequest,
    CadastroLoteResponse,
    ConferenciaItemInput,
    EtiquetasPdfRequest,
    GrupoModeloResumo,
    ImportacaoCsvResponse,
    InventarioCreate,
    InventarioResumoResponse,
    LocalArvoreNode,
    LocalFisicoCreate,
    LocalFisicoResponse,
    LocalFisicoUpdate,
    ModeloBemCreate,
    ModeloBemResponse,
    ModeloBemUpdate,
    MovimentarBemRequest,
    SincronizarOfflineRequest,
)
from services.patrimonio_qrcode_service import (
    gerar_imagem_qr_bytes,
    gerar_pdf_etiquetas_qr,
)
from services.patrimonio_relatorio_service import (
    gerar_modelo_importacao_csv,
    gerar_relatorio_patrimonio_csv,
    gerar_relatorio_patrimonio_pdf,
)
from services.patrimonio_service import (
    atualizar_local,
    atualizar_modelo,
    cadastrar_bem_individual,
    cadastrar_bens_em_lote,
    concluir_inventario,
    conferir_itens_inventario,
    consultar_bens_para_relatorio,
    criar_inventario,
    criar_local,
    criar_modelo,
    importar_bens_csv,
    listar_arvore_locais_com_contagem,
    listar_bens_do_modelo_no_local,
    listar_bens_para_etiquetas,
    listar_modelos,
    movimentar_bem,
    obter_bem_por_id,
    obter_bem_por_qr,
    obter_caminho_absoluto_foto_modelo,
    obter_resumo_local_em_cascata,
    salvar_foto_modelo,
)

router = APIRouter(tags=["Patrimônio"])


@router.get(
    "/lojas/{loja_id}/patrimonio/permissao",
    summary="Verifica se o usuário autenticado possui credencial para acessar o módulo Patrimônio",
)
def rota_verificar_permissao_patrimonio(
    loja_id: str,
    db: Session = Depends(get_db),
    contexto: tuple[UsuarioEsigma, Optional[Obreiro]] = Depends(get_usuario_e_obreiro),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    usuario, obreiro = contexto
    pode_acessar = bool(
        usuario.is_super_admin
        or _e_webmaster_da_loja(db, usuario, loja_id_int)
        or (obreiro is not None and _possui_cargos_na_loja(db, obreiro.id, loja_id_int, CARGOS_PATRIMONIO))
    )
    return {"pode_acessar": pode_acessar}


# ==============================================================================
# LOCAIS FÍSICOS (HIERARQUIA EM CASCATA)
# ==============================================================================
@router.get(
    "/lojas/{loja_id}/patrimonio/locais/arvore",
    response_model=List[LocalArvoreNode],
    summary="Árvore de locais físicos com contagem de bens",
)
def rota_listar_arvore_locais(
    loja_id: str,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return listar_arvore_locais_com_contagem(db, loja_id_int)


@router.post(
    "/lojas/{loja_id}/patrimonio/locais",
    response_model=LocalFisicoResponse,
    status_code=201,
    summary="Criar local físico (Prédio, Andar, Sala, Depósito)",
)
def rota_criar_local(
    loja_id: str,
    payload: LocalFisicoCreate,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return criar_local(db, loja_id_int, payload)


@router.patch(
    "/lojas/{loja_id}/patrimonio/locais/{local_id}",
    response_model=LocalFisicoResponse,
    summary="Atualizar local físico",
)
def rota_atualizar_local(
    loja_id: str,
    local_id: int,
    payload: LocalFisicoUpdate,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return atualizar_local(db, loja_id_int, local_id, payload)


# ==============================================================================
# MODELOS DE BENS (CATÁLOGO - 1 FOTO COMPARTILHADA)
# ==============================================================================
@router.get(
    "/lojas/{loja_id}/patrimonio/modelos",
    response_model=List[ModeloBemResponse],
    summary="Listar catálogo de modelos de bens",
)
def rota_listar_modelos(
    loja_id: str,
    busca: Optional[str] = Query(None, description="Filtro por nome do modelo"),
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return listar_modelos(db, loja_id_int, busca=busca)


@router.post(
    "/lojas/{loja_id}/patrimonio/modelos",
    response_model=ModeloBemResponse,
    status_code=201,
    summary="Cadastrar modelo no catálogo",
)
def rota_criar_modelo(
    loja_id: str,
    payload: ModeloBemCreate,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return criar_modelo(db, loja_id_int, payload)


@router.patch(
    "/lojas/{loja_id}/patrimonio/modelos/{modelo_id}",
    response_model=ModeloBemResponse,
    summary="Atualizar modelo no catálogo",
)
def rota_atualizar_modelo(
    loja_id: str,
    modelo_id: int,
    payload: ModeloBemUpdate,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return atualizar_modelo(db, loja_id_int, modelo_id, payload)


@router.post(
    "/lojas/{loja_id}/patrimonio/modelos/{modelo_id}/foto",
    response_model=ModeloBemResponse,
    summary="Enviar foto de referência única do modelo",
)
async def rota_upload_foto_modelo(
    loja_id: str,
    modelo_id: int,
    arquivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return await salvar_foto_modelo(db, loja_id_int, modelo_id, arquivo)


@router.get(
    "/lojas/{loja_id}/patrimonio/modelos/{modelo_id}/foto",
    summary="Obter foto de referência do modelo",
)
def rota_obter_foto_modelo(
    loja_id: str,
    modelo_id: int,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    caminho = obter_caminho_absoluto_foto_modelo(db, loja_id_int, modelo_id)
    return FileResponse(caminho)


# ==============================================================================
# BENS PATRIMONIAIS (INDIVIDUAL, LOTE E VISÃO EM CASCATA)
# ==============================================================================
@router.post(
    "/lojas/{loja_id}/patrimonio/bens",
    response_model=BemResumoResponse,
    status_code=201,
    summary="Cadastrar bem patrimonial individual",
)
def rota_cadastrar_bem(
    loja_id: str,
    payload: BemPatrimonialCreate,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return cadastrar_bem_individual(db, loja_id_int, payload)


@router.post(
    "/lojas/{loja_id}/patrimonio/bens/lote",
    response_model=CadastroLoteResponse,
    status_code=201,
    summary="Cadastrar bens em lote (ex: 100 cadeiras ligadas a 1 foto)",
)
def rota_cadastrar_bens_lote(
    loja_id: str,
    payload: CadastroLoteRequest,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return cadastrar_bens_em_lote(db, loja_id_int, payload)


@router.get(
    "/lojas/{loja_id}/patrimonio/cascata/resumo",
    response_model=List[GrupoModeloResumo],
    summary="Visão em cascata: resumo agrupado por modelo (por local ou geral)",
)
def rota_resumo_cascata(
    loja_id: str,
    local_id: Optional[int] = Query(None, description="Filtrar por ID do local físico"),
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return obter_resumo_local_em_cascata(db, loja_id_int, local_id)


@router.get(
    "/lojas/{loja_id}/patrimonio/cascata/unidades",
    response_model=List[BemResumoResponse],
    summary="Expansão sob demanda: lista unidades individuais de um modelo",
)
def rota_listar_unidades_modelo(
    loja_id: str,
    modelo_id: int = Query(...),
    local_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return listar_bens_do_modelo_no_local(db, loja_id_int, modelo_id, local_id)


@router.get(
    "/lojas/{loja_id}/patrimonio/bens/{bem_id}",
    response_model=BemDetalheResponse,
    summary="Detalhes completos de um bem patrimonial",
)
def rota_detalhe_bem(
    loja_id: str,
    bem_id: int,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return obter_bem_por_id(db, loja_id_int, bem_id)


@router.get(
    "/lojas/{loja_id}/patrimonio/qr/{codigo_qr}",
    response_model=BemDetalheResponse,
    summary="Consultar bem via leitura de QR Code",
)
def rota_consultar_por_qr(
    loja_id: str,
    codigo_qr: str,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return obter_bem_por_qr(db, loja_id_int, codigo_qr)


@router.post(
    "/lojas/{loja_id}/patrimonio/bens/{bem_id}/movimentar",
    response_model=BemDetalheResponse,
    summary="Movimentar bem entre locais, alterar responsável ou estado",
)
def rota_movimentar_bem(
    loja_id: str,
    bem_id: int,
    payload: MovimentarBemRequest,
    db: Session = Depends(get_db),
    contexto: tuple[Optional[UsuarioEsigma], Optional[Obreiro]] = Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    usuario, _ = contexto
    usuario_id = usuario.user_id if usuario else None
    return movimentar_bem(db, loja_id_int, bem_id, payload, usuario_id_esigma=usuario_id)


# ==============================================================================
# ETIQUETAS QR CODE (IMAGEM PNG E PDF EM LOTE)
# ==============================================================================
@router.get(
    "/lojas/{loja_id}/patrimonio/bens/{bem_id}/qrcode.png",
    summary="Gerar imagem PNG do QR Code de um bem",
)
def rota_qrcode_png(
    loja_id: str,
    bem_id: int,
    url_base: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    bem = obter_bem_por_id(db, loja_id_int, bem_id)
    conteudo = f"{url_base.rstrip('/')}/{bem.codigo_qr}" if url_base else bem.codigo_qr
    png_bytes = gerar_imagem_qr_bytes(conteudo)
    return Response(content=png_bytes, media_type="image/png")


@router.post(
    "/lojas/{loja_id}/patrimonio/etiquetas/pdf",
    summary="Gerar folha A4 em PDF com etiquetas QR Code em lote",
)
def rota_etiquetas_pdf(
    loja_id: str,
    payload: EtiquetasPdfRequest,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    loja = db.query(Loja).filter(Loja.id == loja_id_int).first()
    nome_loja = loja.nome_loja if loja else f"Loja {loja_id_int}"

    itens = listar_bens_para_etiquetas(db, loja_id_int, payload.bem_ids)
    pdf_bytes = gerar_pdf_etiquetas_qr(itens, nome_loja=nome_loja, url_base_qr=payload.url_base_qr)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="etiquetas_patrimonio_loja_{loja_id_int}.pdf"'},
    )


# ==============================================================================
# INVENTÁRIO E SINCRONIZAÇÃO OFFLINE-FIRST
# ==============================================================================
@router.post(
    "/lojas/{loja_id}/patrimonio/inventarios",
    response_model=InventarioResumoResponse,
    status_code=201,
    summary="Iniciar campanha de inventário",
)
def rota_criar_inventario(
    loja_id: str,
    payload: InventarioCreate,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return criar_inventario(db, loja_id_int, payload)


@router.post(
    "/lojas/{loja_id}/patrimonio/inventarios/{inventario_id}/conferir",
    response_model=InventarioResumoResponse,
    summary="Registrar conferência individual no inventário",
)
def rota_conferir_item(
    loja_id: str,
    inventario_id: int,
    payload: ConferenciaItemInput,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return conferir_itens_inventario(db, loja_id_int, inventario_id, [payload])


@router.post(
    "/lojas/{loja_id}/patrimonio/inventarios/{inventario_id}/sincronizar",
    response_model=InventarioResumoResponse,
    summary="Sincronizar lote de conferências realizadas offline",
)
def rota_sincronizar_offline(
    loja_id: str,
    inventario_id: int,
    payload: SincronizarOfflineRequest,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return conferir_itens_inventario(db, loja_id_int, inventario_id, payload.conferencias)


@router.post(
    "/lojas/{loja_id}/patrimonio/inventarios/{inventario_id}/concluir",
    response_model=InventarioResumoResponse,
    summary="Concluir campanha de inventário",
)
def rota_concluir_inventario(
    loja_id: str,
    inventario_id: int,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return concluir_inventario(db, loja_id_int, inventario_id)


# ==============================================================================
# RELATÓRIOS COMPLETOS / PARCIAIS (PDF E CSV)
# ==============================================================================
@router.get(
    "/lojas/{loja_id}/patrimonio/relatorios/pdf",
    summary="Gerar relatório completo ou parcial de patrimônio em PDF",
)
def rota_relatorio_pdf(
    loja_id: str,
    local_id: Optional[int] = Query(None),
    incluir_sublocais: bool = Query(True),
    status: Optional[StatusBemEnum] = Query(None),
    estado_conservacao: Optional[EstadoConservacaoEnum] = Query(None),
    categoria: Optional[str] = Query(None),
    modelo_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    loja = db.query(Loja).filter(Loja.id == loja_id_int).first()
    nome_loja = loja.nome_loja if loja else f"Loja {loja_id_int}"

    bens, titulo, filtros_texto = consultar_bens_para_relatorio(
        db=db,
        loja_id=loja_id_int,
        local_id=local_id,
        incluir_sublocais=incluir_sublocais,
        status=status,
        estado_conservacao=estado_conservacao,
        categoria=categoria,
        modelo_id=modelo_id,
    )
    pdf_bytes = gerar_relatorio_patrimonio_pdf(
        nome_loja=nome_loja,
        titulo_relatorio=titulo,
        filtros_aplicados=filtros_texto,
        bens=bens,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="relatorio_patrimonio_loja_{loja_id_int}.pdf"'},
    )


@router.get(
    "/lojas/{loja_id}/patrimonio/relatorios/csv",
    summary="Gerar relatório completo ou parcial de patrimônio em CSV",
)
def rota_relatorio_csv(
    loja_id: str,
    local_id: Optional[int] = Query(None),
    incluir_sublocais: bool = Query(True),
    status: Optional[StatusBemEnum] = Query(None),
    estado_conservacao: Optional[EstadoConservacaoEnum] = Query(None),
    categoria: Optional[str] = Query(None),
    modelo_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    bens, _, _ = consultar_bens_para_relatorio(
        db=db,
        loja_id=loja_id_int,
        local_id=local_id,
        incluir_sublocais=incluir_sublocais,
        status=status,
        estado_conservacao=estado_conservacao,
        categoria=categoria,
        modelo_id=modelo_id,
    )
    csv_bytes = gerar_relatorio_patrimonio_csv(bens)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="relatorio_patrimonio_loja_{loja_id_int}.csv"'},
    )


# ==============================================================================
# IMPORTAÇÃO CSV CONFORME MODELO DO SISTEMA
# ==============================================================================
@router.get(
    "/lojas/{loja_id}/patrimonio/importacao/modelo-csv",
    summary="Baixar arquivo modelo .csv para importação de patrimônio",
)
def rota_baixar_modelo_csv(
    loja_id: str,
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    resolver_loja_id_ou_404(db, loja_id)
    modelo_bytes = gerar_modelo_importacao_csv()
    return Response(
        content=modelo_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="modelo_importacao_patrimonio.csv"'},
    )


@router.post(
    "/lojas/{loja_id}/patrimonio/importacao/csv",
    response_model=ImportacaoCsvResponse,
    summary="Importar bens patrimoniais a partir de arquivo .csv",
)
async def rota_importar_csv(
    loja_id: str,
    arquivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    _auth=Depends(exigir_gestao_patrimonio_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return await importar_bens_csv(db, loja_id_int, arquivo)

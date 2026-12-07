# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""
Rotas da API para Confecção, Revisão, Aprovação Digital e Download de Balaústres.
"""
import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from core.constants import CARGO_ID_ORADOR, CARGO_ID_VENERAVEL_MESTRE
from core.dependencies import (
    get_db,
    get_usuario_e_obreiro,
    exigir_membro_ou_diretoria_da_loja,
    exigir_secretaria_ou_vm_da_loja,
    exigir_orador_ou_vm_da_loja,
    exigir_vm_da_loja,
    UsuarioEsigma,
)
from core.resolver_loja import resolver_loja_id_ou_404
from models.models import Obreiro
from schemas.balaustre_schema import (
    BalaustreAcaoAprovacaoPayload,
    BalaustreCreate,
    BalaustrePrePreenchimentoResponse,
    BalaustreResponse,
    BalaustreResumo,
    BalaustreUpdate,
)
from services.balaustre_service import (
    aprovar_orador,
    aprovar_vm_e_publicar,
    atualizar_balaustre,
    criar_balaustre,
    devolver_para_correcao,
    listar_balaustres_loja,
    obter_balaustre_detalhe,
    obter_pre_preenchimento,
    submeter_para_orador,
)

router = APIRouter(prefix="/lojas/{loja_id}/balaustres", tags=["Balaústres (Atas Maçônicas)"])


@router.get(
    "",
    response_model=List[BalaustreResumo],
    summary="Listar Balaústres da Loja",
)
def listar_balaustres(
    loja_id: str,
    db: Session = Depends(get_db),
    _autorizacao=Depends(exigir_membro_ou_diretoria_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return listar_balaustres_loja(db, loja_id=loja_id_int)


@router.get(
    "/sessoes/{sessao_id}/pre-preenchimento",
    response_model=BalaustrePrePreenchimentoResponse,
    summary="Pré-preencher Formulário de Balaústre a partir da Sessão",
)
def pre_preencher_balaustre(
    loja_id: str,
    sessao_id: int,
    db: Session = Depends(get_db),
    _autorizacao=Depends(exigir_secretaria_ou_vm_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return obter_pre_preenchimento(db, loja_id=loja_id_int, sessao_id=sessao_id)


@router.post(
    "",
    response_model=BalaustreResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar Rascunho de Balaústre",
)
def criar_novo_balaustre(
    loja_id: str,
    payload: BalaustreCreate,
    contexto: tuple[UsuarioEsigma, Optional[Obreiro]] = Depends(get_usuario_e_obreiro),
    db: Session = Depends(get_db),
    _autorizacao=Depends(exigir_secretaria_ou_vm_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    _, obreiro = contexto
    return criar_balaustre(db, loja_id=loja_id_int, payload=payload, obreiro=obreiro)


@router.get(
    "/{balaustre_id}",
    response_model=BalaustreResponse,
    summary="Obter Detalhes do Balaústre",
)
def detalhar_balaustre(
    loja_id: str,
    balaustre_id: int,
    db: Session = Depends(get_db),
    _autorizacao=Depends(exigir_membro_ou_diretoria_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return obter_balaustre_detalhe(db, loja_id=loja_id_int, balaustre_id=balaustre_id)


@router.put(
    "/{balaustre_id}",
    response_model=BalaustreResponse,
    summary="Atualizar Rascunho de Balaústre",
)
def editar_balaustre(
    loja_id: str,
    balaustre_id: int,
    payload: BalaustreUpdate,
    db: Session = Depends(get_db),
    _autorizacao=Depends(exigir_secretaria_ou_vm_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    return atualizar_balaustre(db, loja_id=loja_id_int, balaustre_id=balaustre_id, payload=payload)


@router.post(
    "/{balaustre_id}/submeter",
    response_model=BalaustreResponse,
    summary="Secretário assina e submete Balaústre ao Orador",
)
def submeter_balaustre(
    loja_id: str,
    balaustre_id: int,
    payload: BalaustreAcaoAprovacaoPayload = BalaustreAcaoAprovacaoPayload(),
    contexto: tuple[UsuarioEsigma, Optional[Obreiro]] = Depends(get_usuario_e_obreiro),
    db: Session = Depends(get_db),
    _autorizacao=Depends(exigir_secretaria_ou_vm_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    _, obreiro = contexto
    return submeter_para_orador(db, loja_id=loja_id_int, balaustre_id=balaustre_id, obreiro=obreiro, observacao=payload.observacao)


@router.post(
    "/{balaustre_id}/aprovar-orador",
    response_model=BalaustreResponse,
    summary="Orador aprova e assina Balaústre, enviando ao Venerável Mestre",
)
def aprovar_pelo_orador(
    loja_id: str,
    balaustre_id: int,
    payload: BalaustreAcaoAprovacaoPayload = BalaustreAcaoAprovacaoPayload(),
    contexto: tuple[UsuarioEsigma, Optional[Obreiro]] = Depends(get_usuario_e_obreiro),
    db: Session = Depends(get_db),
    _autorizacao=Depends(exigir_orador_ou_vm_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    _, obreiro = contexto
    return aprovar_orador(db, loja_id=loja_id_int, balaustre_id=balaustre_id, obreiro=obreiro, observacao=payload.observacao)


@router.post(
    "/{balaustre_id}/devolver-orador",
    response_model=BalaustreResponse,
    summary="Orador devolve Balaústre para correção do Secretário",
)
def devolver_pelo_orador(
    loja_id: str,
    balaustre_id: int,
    payload: BalaustreAcaoAprovacaoPayload,
    contexto: tuple[UsuarioEsigma, Optional[Obreiro]] = Depends(get_usuario_e_obreiro),
    db: Session = Depends(get_db),
    _autorizacao=Depends(exigir_orador_ou_vm_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    _, obreiro = contexto
    return devolver_para_correcao(
        db,
        loja_id=loja_id_int,
        balaustre_id=balaustre_id,
        obreiro=obreiro,
        papel="ORADOR",
        cargo_id=CARGO_ID_ORADOR,
        ordem_etapa=2,
        observacao=payload.observacao,
    )


@router.post(
    "/{balaustre_id}/aprovar-vm",
    response_model=BalaustreResponse,
    summary="Venerável Mestre homologa, assina e publica o Balaústre no Lojas",
)
def aprovar_pelo_vm(
    loja_id: str,
    balaustre_id: int,
    payload: BalaustreAcaoAprovacaoPayload = BalaustreAcaoAprovacaoPayload(),
    contexto: tuple[UsuarioEsigma, Optional[Obreiro]] = Depends(get_usuario_e_obreiro),
    db: Session = Depends(get_db),
    _autorizacao=Depends(exigir_vm_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    _, obreiro = contexto
    return aprovar_vm_e_publicar(db, loja_id=loja_id_int, balaustre_id=balaustre_id, obreiro=obreiro, observacao=payload.observacao)


@router.post(
    "/{balaustre_id}/devolver-vm",
    response_model=BalaustreResponse,
    summary="Venerável Mestre devolve Balaústre para correção do Secretário",
)
def devolver_pelo_vm(
    loja_id: str,
    balaustre_id: int,
    payload: BalaustreAcaoAprovacaoPayload,
    contexto: tuple[UsuarioEsigma, Optional[Obreiro]] = Depends(get_usuario_e_obreiro),
    db: Session = Depends(get_db),
    _autorizacao=Depends(exigir_vm_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    _, obreiro = contexto
    return devolver_para_correcao(
        db,
        loja_id=loja_id_int,
        balaustre_id=balaustre_id,
        obreiro=obreiro,
        papel="VENERAVEL_MESTRE",
        cargo_id=CARGO_ID_VENERAVEL_MESTRE,
        ordem_etapa=3,
        observacao=payload.observacao,
    )


@router.get(
    "/{balaustre_id}/arquivo",
    summary="Download do arquivo PDF ou DOCX gerado do Balaústre",
)
def baixar_arquivo_balaustre(
    loja_id: str,
    balaustre_id: int,
    formato: str = Query("pdf", pattern="^(pdf|docx)$"),
    db: Session = Depends(get_db),
    _autorizacao=Depends(exigir_membro_ou_diretoria_da_loja),
):
    loja_id_int = resolver_loja_id_ou_404(db, loja_id)
    detalhe = obter_balaustre_detalhe(db, loja_id=loja_id_int, balaustre_id=balaustre_id)
    caminho = detalhe.caminho_pdf if formato == "pdf" else detalhe.caminho_docx
    if not caminho or not os.path.exists(caminho):
        raise HTTPException(status_code=404, detail=f"Arquivo {formato.upper()} ainda não gerado.")

    media_type = (
        "application/pdf"
        if formato == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(path=caminho, media_type=media_type, filename=os.path.basename(caminho))

# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""Serviços de negócio do módulo de Controle de Patrimônio."""
import csv
import io
import os
import uuid
from datetime import date, datetime, timezone
from typing import Dict, List, Optional

from fastapi import HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from models.patrimonio_models import (
    EstadoConservacaoEnum,
    PatBemPatrimonial,
    PatInventario,
    PatItemInventario,
    PatLocalFisico,
    PatModeloBem,
    PatMovimentacaoBem,
    StatusBemEnum,
    StatusInventarioEnum,
)
from schemas.patrimonio_schema import (
    BemDetalheResponse,
    BemPatrimonialCreate,
    CadastroLoteRequest,
    CadastroLoteResponse,
    ConferenciaItemInput,
    GrupoModeloResumo,
    ImportacaoCsvErro,
    ImportacaoCsvResponse,
    InventarioCreate,
    InventarioResumoResponse,
    LocalArvoreNode,
    LocalFisicoCreate,
    LocalFisicoUpdate,
    ModeloBemCreate,
    ModeloBemUpdate,
    MovimentarBemRequest,
)

EXTENSOES_IMAGEM_PERMITIDAS = {".jpg", ".jpeg", ".png", ".webp"}
TAMANHO_MAXIMO_FOTO_BYTES = 5 * 1024 * 1024  # 5 MB
DIRETORIO_BASE_ARMAZENAMENTO = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "armazenamento", "patrimonio")
)


# ==============================================================================
# LOCAIS FÍSICOS (CASCATA)
# ==============================================================================
def criar_local(db: Session, loja_id: int, payload: LocalFisicoCreate) -> PatLocalFisico:
    if payload.pai_id is not None:
        pai = (
            db.query(PatLocalFisico)
            .filter(PatLocalFisico.id == payload.pai_id, PatLocalFisico.loja_id == loja_id)
            .first()
        )
        if not pai:
            raise HTTPException(status_code=404, detail="Local pai não encontrado nesta Loja.")

    local = PatLocalFisico(
        loja_id=loja_id,
        pai_id=payload.pai_id,
        nome=payload.nome.strip(),
        tipo=payload.tipo.strip(),
        descricao=payload.descricao,
    )
    db.add(local)
    db.commit()
    db.refresh(local)
    return local


def atualizar_local(db: Session, loja_id: int, local_id: int, payload: LocalFisicoUpdate) -> PatLocalFisico:
    local = (
        db.query(PatLocalFisico)
        .filter(PatLocalFisico.id == local_id, PatLocalFisico.loja_id == loja_id)
        .first()
    )
    if not local:
        raise HTTPException(status_code=404, detail="Local físico não encontrado.")

    dados = payload.model_dump(exclude_unset=True)
    if "pai_id" in dados and dados["pai_id"] == local_id:
        raise HTTPException(status_code=400, detail="Um local não pode ser pai de si mesmo.")
    for campo, valor in dados.items():
        setattr(local, campo, valor)

    db.commit()
    db.refresh(local)
    return local


def listar_arvore_locais_com_contagem(db: Session, loja_id: int) -> List[LocalArvoreNode]:
    """Retorna a árvore hierárquica de locais com contagem direta e acumulada de bens ativos."""
    locais = (
        db.query(PatLocalFisico)
        .filter(PatLocalFisico.loja_id == loja_id, PatLocalFisico.ativo.is_(True))
        .order_by(PatLocalFisico.nome.asc())
        .all()
    )

    contagens_raw = (
        db.query(PatBemPatrimonial.local_atual_id, func.count(PatBemPatrimonial.id))
        .filter(
            PatBemPatrimonial.loja_id == loja_id,
            PatBemPatrimonial.status != StatusBemEnum.BAIXADO,
        )
        .group_by(PatBemPatrimonial.local_atual_id)
        .all()
    )
    contagem_por_local: Dict[Optional[int], int] = {loc_id: total for loc_id, total in contagens_raw}

    nos: Dict[int, LocalArvoreNode] = {}
    for loc in locais:
        nos[loc.id] = LocalArvoreNode(
            id=loc.id,
            pai_id=loc.pai_id,
            nome=loc.nome,
            tipo=loc.tipo,
            total_bens_diretos=contagem_por_local.get(loc.id, 0),
            total_bens_acumulado=contagem_por_local.get(loc.id, 0),
            sublocais=[],
        )

    raizes: List[LocalArvoreNode] = []
    for no in nos.values():
        if no.pai_id and no.pai_id in nos:
            nos[no.pai_id].sublocais.append(no)
        else:
            raizes.append(no)

    def _calcular_acumulado(no: LocalArvoreNode) -> int:
        soma = no.total_bens_diretos
        for filho in no.sublocais:
            soma += _calcular_acumulado(filho)
        no.total_bens_acumulado = soma
        return soma

    for raiz in raizes:
        _calcular_acumulado(raiz)

    return raizes


# ==============================================================================
# MODELOS DE BENS (CATÁLOGO - 1 FOTO COMPARTILHADA)
# ==============================================================================
def criar_modelo(db: Session, loja_id: int, payload: ModeloBemCreate) -> PatModeloBem:
    modelo = PatModeloBem(
        loja_id=loja_id,
        nome=payload.nome.strip(),
        categoria=payload.categoria.strip(),
        fabricante_modelo=payload.fabricante_modelo,
        descricao=payload.descricao,
        valor_referencia=payload.valor_referencia,
        especificacoes_json=payload.especificacoes_json,
    )
    db.add(modelo)
    db.commit()
    db.refresh(modelo)
    return modelo


def listar_modelos(db: Session, loja_id: int, busca: Optional[str] = None) -> List[PatModeloBem]:
    query = db.query(PatModeloBem).filter(
        PatModeloBem.loja_id == loja_id,
        PatModeloBem.ativo.is_(True),
    )
    if busca:
        termo = f"%{busca.strip()}%"
        query = query.filter(PatModeloBem.nome.ilike(termo))
    return query.order_by(PatModeloBem.nome.asc()).all()


def atualizar_modelo(db: Session, loja_id: int, modelo_id: int, payload: ModeloBemUpdate) -> PatModeloBem:
    modelo = (
        db.query(PatModeloBem)
        .filter(PatModeloBem.id == modelo_id, PatModeloBem.loja_id == loja_id)
        .first()
    )
    if not modelo:
        raise HTTPException(status_code=404, detail="Modelo de bem não encontrado.")
    for campo, valor in payload.model_dump(exclude_unset=True).items():
        setattr(modelo, campo, valor)
    db.commit()
    db.refresh(modelo)
    return modelo


async def salvar_foto_modelo(
    db: Session,
    loja_id: int,
    modelo_id: int,
    arquivo: UploadFile,
) -> PatModeloBem:
    """Salva a foto única de referência do modelo em diretório isolado por loja_id."""
    modelo = (
        db.query(PatModeloBem)
        .filter(PatModeloBem.id == modelo_id, PatModeloBem.loja_id == loja_id)
        .first()
    )
    if not modelo:
        raise HTTPException(status_code=404, detail="Modelo de bem não encontrado.")

    nome_original = arquivo.filename or ""
    ext = os.path.splitext(nome_original)[1].lower()
    if ext not in EXTENSOES_IMAGEM_PERMITIDAS:
        raise HTTPException(
            status_code=400,
            detail="Formato de imagem inválido. Utilize JPG, JPEG, PNG ou WEBP.",
        )

    conteudo = await arquivo.read()
    if len(conteudo) > TAMANHO_MAXIMO_FOTO_BYTES:
        raise HTTPException(status_code=400, detail="Imagem excede o limite máximo de 5 MB.")

    pasta_loja = os.path.join(DIRETORIO_BASE_ARMAZENAMENTO, f"loja_{loja_id}", "modelos")
    os.makedirs(pasta_loja, exist_ok=True)

    nome_arquivo_seguro = f"modelo_{modelo_id}_{uuid.uuid4().hex[:10]}{ext}"
    caminho_relativo = os.path.join(f"loja_{loja_id}", "modelos", nome_arquivo_seguro)
    caminho_absoluto = os.path.join(DIRETORIO_BASE_ARMAZENAMENTO, caminho_relativo)

    with open(caminho_absoluto, "wb") as f:
        f.write(conteudo)

    modelo.foto_referencia_caminho = caminho_relativo
    db.commit()
    db.refresh(modelo)
    return modelo


def obter_caminho_absoluto_foto_modelo(db: Session, loja_id: int, modelo_id: int) -> str:
    modelo = (
        db.query(PatModeloBem)
        .filter(PatModeloBem.id == modelo_id, PatModeloBem.loja_id == loja_id)
        .first()
    )
    if not modelo or not modelo.foto_referencia_caminho:
        raise HTTPException(status_code=404, detail="Foto de referência não encontrada.")

    caminho_absoluto = os.path.abspath(
        os.path.join(DIRETORIO_BASE_ARMAZENAMENTO, modelo.foto_referencia_caminho)
    )
    if not caminho_absoluto.startswith(DIRETORIO_BASE_ARMAZENAMENTO) or not os.path.isfile(caminho_absoluto):
        raise HTTPException(status_code=404, detail="Arquivo de imagem não encontrado no servidor.")
    return caminho_absoluto


# ==============================================================================
# BENS PATRIMONIAIS (INDIVIDUAL, LOTE E VISÃO EM CASCATA)
# ==============================================================================
def _validar_modelo_e_local(
    db: Session, loja_id: int, modelo_id: int, local_id: Optional[int]
) -> None:
    modelo = (
        db.query(PatModeloBem)
        .filter(PatModeloBem.id == modelo_id, PatModeloBem.loja_id == loja_id)
        .first()
    )
    if not modelo:
        raise HTTPException(status_code=404, detail="Modelo de bem não encontrado nesta Loja.")

    if local_id is not None:
        local = (
            db.query(PatLocalFisico)
            .filter(PatLocalFisico.id == local_id, PatLocalFisico.loja_id == loja_id)
            .first()
        )
        if not local:
            raise HTTPException(status_code=404, detail="Local físico não encontrado nesta Loja.")


def cadastrar_bem_individual(db: Session, loja_id: int, payload: BemPatrimonialCreate) -> PatBemPatrimonial:
    _validar_modelo_e_local(db, loja_id, payload.modelo_id, payload.local_atual_id)

    existente = (
        db.query(PatBemPatrimonial)
        .filter(
            PatBemPatrimonial.loja_id == loja_id,
            PatBemPatrimonial.codigo_tombamento == payload.codigo_tombamento.strip(),
        )
        .first()
    )
    if existente:
        raise HTTPException(status_code=409, detail="Código de tombamento já cadastrado nesta Loja.")

    bem = PatBemPatrimonial(
        loja_id=loja_id,
        modelo_id=payload.modelo_id,
        local_atual_id=payload.local_atual_id,
        codigo_tombamento=payload.codigo_tombamento.strip(),
        codigo_qr=str(uuid.uuid4()),
        responsavel_obreiro_id=payload.responsavel_obreiro_id,
        responsavel_nome=payload.responsavel_nome,
        estado_conservacao=payload.estado_conservacao,
        status=payload.status,
        data_aquisicao=payload.data_aquisicao,
        valor_aquisicao=payload.valor_aquisicao,
        numero_nota_fiscal=payload.numero_nota_fiscal,
        observacoes=payload.observacoes,
    )
    db.add(bem)
    db.commit()
    db.refresh(bem)
    return bem


def cadastrar_bens_em_lote(
    db: Session,
    loja_id: int,
    payload: CadastroLoteRequest,
) -> CadastroLoteResponse:
    """Gera N unidades físicas (ex: 100 cadeiras) vinculadas ao mesmo modelo e foto."""
    _validar_modelo_e_local(db, loja_id, payload.modelo_id, payload.local_atual_id)

    prefixo = payload.prefixo_tombamento.strip().upper()
    codigos_gerados = [
        f"{prefixo}-{str(payload.numero_inicial + i).zfill(payload.digitos_sequencia)}"
        for i in range(payload.quantidade)
    ]

    conflito = (
        db.query(PatBemPatrimonial.codigo_tombamento)
        .filter(
            PatBemPatrimonial.loja_id == loja_id,
            PatBemPatrimonial.codigo_tombamento.in_(codigos_gerados),
        )
        .first()
    )
    if conflito:
        raise HTTPException(
            status_code=409,
            detail=f"Conflito de tombamento: o código '{conflito[0]}' já existe nesta Loja.",
        )

    bens_criados: List[PatBemPatrimonial] = []
    for codigo in codigos_gerados:
        bem = PatBemPatrimonial(
            loja_id=loja_id,
            modelo_id=payload.modelo_id,
            local_atual_id=payload.local_atual_id,
            codigo_tombamento=codigo,
            codigo_qr=str(uuid.uuid4()),
            responsavel_obreiro_id=payload.responsavel_obreiro_id,
            responsavel_nome=payload.responsavel_nome,
            estado_conservacao=payload.estado_conservacao,
            status=StatusBemEnum.ATIVO,
            data_aquisicao=payload.data_aquisicao,
            valor_aquisicao=payload.valor_aquisicao,
            numero_nota_fiscal=payload.numero_nota_fiscal,
            observacoes=payload.observacoes,
        )
        db.add(bem)
        bens_criados.append(bem)

    db.commit()
    for bem in bens_criados:
        db.refresh(bem)

    return CadastroLoteResponse(
        quantidade_criada=len(bens_criados),
        modelo_id=payload.modelo_id,
        primeiro_tombamento=codigos_gerados[0],
        ultimo_tombamento=codigos_gerados[-1],
        bens=bens_criados,
    )


def obter_resumo_local_em_cascata(
    db: Session,
    loja_id: int,
    local_id: Optional[int],
) -> List[GrupoModeloResumo]:
    """
    Nível 2 da cascata: retorna os bens de um local agrupados por modelo,
    evitando sobrecarregar a interface com 100 linhas repetidas.
    """
    query = (
        db.query(PatBemPatrimonial)
        .options(joinedload(PatBemPatrimonial.modelo))
        .filter(
            PatBemPatrimonial.loja_id == loja_id,
            PatBemPatrimonial.status != StatusBemEnum.BAIXADO,
        )
    )
    if local_id is not None:
        query = query.filter(PatBemPatrimonial.local_atual_id == local_id)

    bens = query.order_by(PatBemPatrimonial.codigo_tombamento.asc()).all()
    grupos: Dict[int, dict] = {}

    for bem in bens:
        m = bem.modelo
        if m.id not in grupos:
            grupos[m.id] = {
                "modelo_id": m.id,
                "modelo_nome": m.nome,
                "categoria": m.categoria,
                "possui_foto": bool(m.foto_referencia_caminho),
                "quantidade_total": 0,
                "quantidade_ativos": 0,
                "quantidade_manutencao": 0,
                "primeiro": bem.codigo_tombamento,
                "ultimo": bem.codigo_tombamento,
            }
        g = grupos[m.id]
        g["quantidade_total"] += 1
        if bem.status == StatusBemEnum.ATIVO:
            g["quantidade_ativos"] += 1
        elif bem.status == StatusBemEnum.EM_MANUTENCAO:
            g["quantidade_manutencao"] += 1
        g["ultimo"] = bem.codigo_tombamento

    return [
        GrupoModeloResumo(
            modelo_id=g["modelo_id"],
            modelo_nome=g["modelo_nome"],
            categoria=g["categoria"],
            possui_foto=g["possui_foto"],
            quantidade_total=g["quantidade_total"],
            quantidade_ativos=g["quantidade_ativos"],
            quantidade_manutencao=g["quantidade_manutencao"],
            tombamento_exemplo_inicial=g["primeiro"],
            tombamento_exemplo_final=g["ultimo"],
        )
        for g in grupos.values()
    ]


def listar_bens_do_modelo_no_local(
    db: Session,
    loja_id: int,
    modelo_id: int,
    local_id: Optional[int] = None,
) -> List[PatBemPatrimonial]:
    """Expansão sob demanda (Nível 3 da cascata): lista unidades de um modelo."""
    query = db.query(PatBemPatrimonial).filter(
        PatBemPatrimonial.loja_id == loja_id,
        PatBemPatrimonial.modelo_id == modelo_id,
    )
    if local_id is not None:
        query = query.filter(PatBemPatrimonial.local_atual_id == local_id)
    return query.order_by(PatBemPatrimonial.codigo_tombamento.asc()).all()


def _montar_detalhe_bem(bem: PatBemPatrimonial) -> BemDetalheResponse:
    return BemDetalheResponse(
        id=bem.id,
        loja_id=bem.loja_id,
        modelo_id=bem.modelo_id,
        modelo_nome=bem.modelo.nome if bem.modelo else "",
        modelo_categoria=bem.modelo.categoria if bem.modelo else "",
        foto_efetiva_disponivel=bool(
            bem.foto_especifica_caminho or (bem.modelo and bem.modelo.foto_referencia_caminho)
        ),
        local_atual_id=bem.local_atual_id,
        local_atual_nome=bem.local_atual.nome if bem.local_atual else None,
        codigo_tombamento=bem.codigo_tombamento,
        codigo_qr=bem.codigo_qr,
        responsavel_obreiro_id=bem.responsavel_obreiro_id,
        responsavel_nome=bem.responsavel_nome,
        estado_conservacao=bem.estado_conservacao,
        status=bem.status,
        data_aquisicao=bem.data_aquisicao,
        valor_aquisicao=bem.valor_aquisicao,
        numero_nota_fiscal=bem.numero_nota_fiscal,
        observacoes=bem.observacoes,
        movimentacoes=bem.movimentacoes,
    )


def obter_bem_por_id(db: Session, loja_id: int, bem_id: int) -> BemDetalheResponse:
    bem = (
        db.query(PatBemPatrimonial)
        .options(
            joinedload(PatBemPatrimonial.modelo),
            joinedload(PatBemPatrimonial.local_atual),
            joinedload(PatBemPatrimonial.movimentacoes),
        )
        .filter(PatBemPatrimonial.id == bem_id, PatBemPatrimonial.loja_id == loja_id)
        .first()
    )
    if not bem:
        raise HTTPException(status_code=404, detail="Bem patrimonial não encontrado.")
    return _montar_detalhe_bem(bem)


def obter_bem_por_qr(db: Session, loja_id: int, codigo_qr: str) -> BemDetalheResponse:
    bem = (
        db.query(PatBemPatrimonial)
        .options(
            joinedload(PatBemPatrimonial.modelo),
            joinedload(PatBemPatrimonial.local_atual),
            joinedload(PatBemPatrimonial.movimentacoes),
        )
        .filter(PatBemPatrimonial.codigo_qr == codigo_qr, PatBemPatrimonial.loja_id == loja_id)
        .first()
    )
    if not bem:
        raise HTTPException(status_code=404, detail="QR Code não encontrado nesta Loja.")
    return _montar_detalhe_bem(bem)


def movimentar_bem(
    db: Session,
    loja_id: int,
    bem_id: int,
    payload: MovimentarBemRequest,
    usuario_id_esigma: Optional[str] = None,
) -> BemDetalheResponse:
    bem = (
        db.query(PatBemPatrimonial)
        .filter(PatBemPatrimonial.id == bem_id, PatBemPatrimonial.loja_id == loja_id)
        .first()
    )
    if not bem:
        raise HTTPException(status_code=404, detail="Bem patrimonial não encontrado.")

    if payload.local_destino_id is not None:
        destino = (
            db.query(PatLocalFisico)
            .filter(PatLocalFisico.id == payload.local_destino_id, PatLocalFisico.loja_id == loja_id)
            .first()
        )
        if not destino:
            raise HTTPException(status_code=404, detail="Local de destino não encontrado.")

    mov = PatMovimentacaoBem(
        loja_id=loja_id,
        bem_id=bem.id,
        local_origem_id=bem.local_atual_id,
        local_destino_id=payload.local_destino_id if payload.local_destino_id is not None else bem.local_atual_id,
        responsavel_anterior_nome=bem.responsavel_nome,
        responsavel_novo_nome=payload.responsavel_nome if payload.responsavel_nome is not None else bem.responsavel_nome,
        usuario_id_esigma=usuario_id_esigma,
        motivo=payload.motivo,
        observacao=payload.observacao,
    )
    db.add(mov)

    if payload.local_destino_id is not None:
        bem.local_atual_id = payload.local_destino_id
    if payload.responsavel_obreiro_id is not None:
        bem.responsavel_obreiro_id = payload.responsavel_obreiro_id
    if payload.responsavel_nome is not None:
        bem.responsavel_nome = payload.responsavel_nome
    if payload.estado_conservacao is not None:
        bem.estado_conservacao = payload.estado_conservacao
    if payload.status is not None:
        bem.status = payload.status

    db.commit()
    return obter_bem_por_id(db, loja_id, bem_id)


def listar_bens_para_etiquetas(db: Session, loja_id: int, bem_ids: List[int]) -> List[dict]:
    bens = (
        db.query(PatBemPatrimonial)
        .options(joinedload(PatBemPatrimonial.modelo))
        .filter(PatBemPatrimonial.loja_id == loja_id, PatBemPatrimonial.id.in_(bem_ids))
        .order_by(PatBemPatrimonial.codigo_tombamento.asc())
        .all()
    )
    if not bens:
        raise HTTPException(status_code=404, detail="Nenhum bem encontrado para impressão de etiquetas.")

    return [
        {
            "codigo_qr": b.codigo_qr,
            "codigo_tombamento": b.codigo_tombamento,
            "modelo_nome": b.modelo.nome if b.modelo else "",
        }
        for b in bens
    ]


# ==============================================================================
# INVENTÁRIO / CONFERÊNCIA (ONLINE E OFFLINE-FIRST)
# ==============================================================================
def _montar_resumo_inventario(inv: PatInventario) -> InventarioResumoResponse:
    total = len(inv.itens)
    conferidos = sum(1 for i in inv.itens if i.conferido)
    divergencias = sum(1 for i in inv.itens if i.divergencia)
    return InventarioResumoResponse(
        id=inv.id,
        loja_id=inv.loja_id,
        local_id=inv.local_id,
        titulo=inv.titulo,
        status=inv.status,
        responsavel_nome=inv.responsavel_nome,
        data_inicio=inv.data_inicio,
        data_fim=inv.data_fim,
        total_itens=total,
        total_conferidos=conferidos,
        total_divergencias=divergencias,
    )


def criar_inventario(db: Session, loja_id: int, payload: InventarioCreate) -> InventarioResumoResponse:
    query_bens = db.query(PatBemPatrimonial).filter(
        PatBemPatrimonial.loja_id == loja_id,
        PatBemPatrimonial.status != StatusBemEnum.BAIXADO,
    )
    if payload.local_id is not None:
        query_bens = query_bens.filter(PatBemPatrimonial.local_atual_id == payload.local_id)

    bens_esperados = query_bens.all()

    inv = PatInventario(
        loja_id=loja_id,
        local_id=payload.local_id,
        titulo=payload.titulo.strip(),
        status=StatusInventarioEnum.EM_ANDAMENTO,
        responsavel_nome=payload.responsavel_nome,
    )
    db.add(inv)
    db.flush()

    for bem in bens_esperados:
        db.add(
            PatItemInventario(
                loja_id=loja_id,
                inventario_id=inv.id,
                bem_id=bem.id,
                local_esperado_id=bem.local_atual_id,
                conferido=False,
                divergencia=False,
            )
        )

    db.commit()
    db.refresh(inv)
    return _montar_resumo_inventario(inv)


def conferir_itens_inventario(
    db: Session,
    loja_id: int,
    inventario_id: int,
    conferencias: List[ConferenciaItemInput],
) -> InventarioResumoResponse:
    """Processa conferência individual ou sincronização em lote vinda do app offline."""
    inv = (
        db.query(PatInventario)
        .options(joinedload(PatInventario.itens))
        .filter(PatInventario.id == inventario_id, PatInventario.loja_id == loja_id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=404, detail="Inventário não encontrado.")
    if inv.status in (StatusInventarioEnum.CONCLUIDO, StatusInventarioEnum.CANCELADO):
        raise HTTPException(status_code=400, detail="Inventário já encerrado.")

    agora = datetime.now(timezone.utc)
    itens_por_bem = {item.bem_id: item for item in inv.itens}

    for conf in conferencias:
        bem = None
        if conf.codigo_qr:
            bem = (
                db.query(PatBemPatrimonial)
                .filter(PatBemPatrimonial.loja_id == loja_id, PatBemPatrimonial.codigo_qr == conf.codigo_qr)
                .first()
            )
        elif conf.bem_id:
            bem = (
                db.query(PatBemPatrimonial)
                .filter(PatBemPatrimonial.loja_id == loja_id, PatBemPatrimonial.id == conf.bem_id)
                .first()
            )

        if not bem:
            continue

        item_inv = itens_por_bem.get(bem.id)
        local_encontrado = conf.local_encontrado_id if conf.local_encontrado_id is not None else inv.local_id

        if item_inv:
            item_inv.conferido = True
            item_inv.conferido_em = agora
            item_inv.metodo_conferencia = conf.metodo_conferencia
            item_inv.local_encontrado_id = local_encontrado
            item_inv.divergencia = (
                local_encontrado is not None
                and item_inv.local_esperado_id is not None
                and local_encontrado != item_inv.local_esperado_id
            )
            if conf.observacao:
                item_inv.observacao = conf.observacao
        else:
            # Item encontrado no local mas que não pertencia ao escopo esperado -> divergência
            novo_item = PatItemInventario(
                loja_id=loja_id,
                inventario_id=inv.id,
                bem_id=bem.id,
                local_esperado_id=bem.local_atual_id,
                local_encontrado_id=local_encontrado,
                conferido=True,
                conferido_em=agora,
                metodo_conferencia=conf.metodo_conferencia,
                divergencia=True,
                observacao=conf.observacao or "Item encontrado fora do local esperado",
            )
            db.add(novo_item)
            itens_por_bem[bem.id] = novo_item

    db.commit()
    db.refresh(inv)
    return _montar_resumo_inventario(inv)


def concluir_inventario(db: Session, loja_id: int, inventario_id: int) -> InventarioResumoResponse:
    inv = (
        db.query(PatInventario)
        .options(joinedload(PatInventario.itens))
        .filter(PatInventario.id == inventario_id, PatInventario.loja_id == loja_id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=404, detail="Inventário não encontrado.")

    inv.status = StatusInventarioEnum.CONCLUIDO
    inv.data_fim = datetime.now(timezone.utc)
    db.commit()
    db.refresh(inv)
    return _montar_resumo_inventario(inv)


# ==============================================================================
# RELATÓRIOS (COMPLETO E PARCIAL) E IMPORTAÇÃO CSV
# ==============================================================================
def _coletar_ids_sublocais(db: Session, loja_id: int, local_raiz_id: int) -> List[int]:
    todos = (
        db.query(PatLocalFisico.id, PatLocalFisico.pai_id)
        .filter(PatLocalFisico.loja_id == loja_id)
        .all()
    )
    filhos_por_pai: Dict[Optional[int], List[int]] = {}
    for loc_id, pai_id in todos:
        filhos_por_pai.setdefault(pai_id, []).append(loc_id)

    resultado: List[int] = []
    fila = [local_raiz_id]
    while fila:
        atual = fila.pop(0)
        resultado.append(atual)
        fila.extend(filhos_por_pai.get(atual, []))
    return resultado


def consultar_bens_para_relatorio(
    db: Session,
    loja_id: int,
    local_id: Optional[int] = None,
    incluir_sublocais: bool = True,
    status: Optional[StatusBemEnum] = None,
    estado_conservacao: Optional[EstadoConservacaoEnum] = None,
    categoria: Optional[str] = None,
    modelo_id: Optional[int] = None,
) -> tuple[List[PatBemPatrimonial], str, str]:
    """
    Consulta bens para relatório completo (sem filtros) ou parcial (com filtros).
    Retorna `(bens, titulo_relatorio, filtros_aplicados_texto)`.
    """
    query = (
        db.query(PatBemPatrimonial)
        .options(
            joinedload(PatBemPatrimonial.modelo),
            joinedload(PatBemPatrimonial.local_atual),
        )
        .filter(PatBemPatrimonial.loja_id == loja_id)
    )

    filtros_desc: List[str] = []

    if local_id is not None:
        local = (
            db.query(PatLocalFisico)
            .filter(PatLocalFisico.id == local_id, PatLocalFisico.loja_id == loja_id)
            .first()
        )
        if not local:
            raise HTTPException(status_code=404, detail="Local físico não encontrado.")
        if incluir_sublocais:
            ids_locais = _coletar_ids_sublocais(db, loja_id, local_id)
            query = query.filter(PatBemPatrimonial.local_atual_id.in_(ids_locais))
            filtros_desc.append(f"Local: {local.nome} (e sublocais)")
        else:
            query = query.filter(PatBemPatrimonial.local_atual_id == local_id)
            filtros_desc.append(f"Local: {local.nome}")

    if status is not None:
        query = query.filter(PatBemPatrimonial.status == status)
        filtros_desc.append(f"Status: {status.value}")

    if estado_conservacao is not None:
        query = query.filter(PatBemPatrimonial.estado_conservacao == estado_conservacao)
        filtros_desc.append(f"Conservação: {estado_conservacao.value}")

    if modelo_id is not None:
        query = query.filter(PatBemPatrimonial.modelo_id == modelo_id)
        filtros_desc.append(f"Modelo #{modelo_id}")

    if categoria:
        query = query.join(PatModeloBem).filter(PatModeloBem.categoria.ilike(f"%{categoria.strip()}%"))
        filtros_desc.append(f"Categoria: {categoria.strip()}")

    bens = query.order_by(PatBemPatrimonial.codigo_tombamento.asc()).all()
    eh_completo = len(filtros_desc) == 0
    titulo = "Relatório Completo de Patrimônio" if eh_completo else "Relatório Parcial de Patrimônio"
    filtros_texto = "Todos os bens da Loja" if eh_completo else " | ".join(filtros_desc)
    return bens, titulo, filtros_texto


def _parse_enum_seguro(enum_cls, valor: str, padrao):
    texto = (valor or "").strip().lower()
    if not texto:
        return padrao
    for item in enum_cls:
        if item.value.lower() == texto or item.name.lower() == texto:
            return item
    return padrao


async def importar_bens_csv(
    db: Session,
    loja_id: int,
    arquivo: UploadFile,
) -> ImportacaoCsvResponse:
    """Importa bens patrimoniais a partir de arquivo .csv conforme modelo oficial."""
    conteudo_bytes = await arquivo.read()
    if not conteudo_bytes:
        raise HTTPException(status_code=400, detail="Arquivo CSV vazio.")

    try:
        texto = conteudo_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = conteudo_bytes.decode("latin-1")

    primeira_linha = texto.splitlines()[0] if texto.splitlines() else ""
    delimitador = ";" if ";" in primeira_linha else ","

    leitor = csv.DictReader(io.StringIO(texto), delimiter=delimitador)
    if not leitor.fieldnames:
        raise HTTPException(status_code=400, detail="Cabeçalho CSV inválido.")

    # Normaliza nomes das colunas para minúsculas sem espaços
    leitor.fieldnames = [c.strip().lower() for c in leitor.fieldnames]
    if "codigo_tombamento" not in leitor.fieldnames or "modelo_nome" not in leitor.fieldnames:
        raise HTTPException(
            status_code=400,
            detail="CSV fora do padrão. Colunas obrigatórias: 'codigo_tombamento' e 'modelo_nome'.",
        )

    # Caches em memória por Loja
    modelos_cache: Dict[str, PatModeloBem] = {
        m.nome.strip().lower(): m
        for m in db.query(PatModeloBem).filter(PatModeloBem.loja_id == loja_id).all()
    }
    locais_cache: Dict[str, PatLocalFisico] = {
        l.nome.strip().lower(): l
        for l in db.query(PatLocalFisico).filter(PatLocalFisico.loja_id == loja_id).all()
    }
    tombamentos_existentes = {
        row[0]
        for row in db.query(PatBemPatrimonial.codigo_tombamento)
        .filter(PatBemPatrimonial.loja_id == loja_id)
        .all()
    }

    total_linhas = 0
    importados = 0
    ignorados_duplicados = 0
    modelos_criados = 0
    locais_criados = 0
    erros: List[ImportacaoCsvErro] = []

    for idx, linha in enumerate(leitor, start=2):
        total_linhas += 1
        tombamento = (linha.get("codigo_tombamento") or "").strip()
        modelo_nome = (linha.get("modelo_nome") or "").strip()

        if not tombamento or not modelo_nome:
            erros.append(
                ImportacaoCsvErro(
                    linha=idx,
                    motivo="Campos obrigatórios 'codigo_tombamento' ou 'modelo_nome' vazios.",
                )
            )
            continue

        if tombamento in tombamentos_existentes:
            ignorados_duplicados += 1
            continue

        # Resolve ou cria Modelo
        chave_modelo = modelo_nome.lower()
        modelo = modelos_cache.get(chave_modelo)
        if not modelo:
            categoria = (linha.get("categoria") or "Geral").strip() or "Geral"
            modelo = PatModeloBem(
                loja_id=loja_id,
                nome=modelo_nome,
                categoria=categoria,
            )
            db.add(modelo)
            db.flush()
            modelos_cache[chave_modelo] = modelo
            modelos_criados += 1

        # Resolve ou cria Local (se informado)
        local_id = None
        local_nome = (linha.get("local_nome") or "").strip()
        if local_nome:
            chave_local = local_nome.lower()
            local = locais_cache.get(chave_local)
            if not local:
                local = PatLocalFisico(
                    loja_id=loja_id,
                    nome=local_nome,
                    tipo="Sala",
                )
                db.add(local)
                db.flush()
                locais_cache[chave_local] = local
                locais_criados += 1
            local_id = local.id

        # Parse de valor e data opcionais
        valor_aquisicao = None
        valor_raw = (linha.get("valor_aquisicao") or "").strip().replace(",", ".")
        if valor_raw:
            try:
                valor_aquisicao = float(valor_raw)
            except ValueError:
                erros.append(ImportacaoCsvErro(linha=idx, motivo=f"Valor inválido: '{valor_raw}'"))
                continue

        data_aquisicao = None
        data_raw = (linha.get("data_aquisicao") or "").strip()
        if data_raw:
            try:
                data_aquisicao = date.fromisoformat(data_raw)
            except ValueError:
                erros.append(
                    ImportacaoCsvErro(
                        linha=idx,
                        motivo=f"Data inválida (use AAAA-MM-DD): '{data_raw}'",
                    )
                )
                continue

        bem = PatBemPatrimonial(
            loja_id=loja_id,
            modelo_id=modelo.id,
            local_atual_id=local_id,
            codigo_tombamento=tombamento,
            codigo_qr=str(uuid.uuid4()),
            responsavel_nome=(linha.get("responsavel_nome") or "").strip() or None,
            estado_conservacao=_parse_enum_seguro(
                EstadoConservacaoEnum,
                linha.get("estado_conservacao") or "",
                EstadoConservacaoEnum.BOM,
            ),
            status=_parse_enum_seguro(
                StatusBemEnum,
                linha.get("status") or "",
                StatusBemEnum.ATIVO,
            ),
            valor_aquisicao=valor_aquisicao,
            data_aquisicao=data_aquisicao,
            numero_nota_fiscal=(linha.get("numero_nota_fiscal") or "").strip() or None,
            observacoes=(linha.get("observacoes") or "").strip() or None,
        )
        db.add(bem)
        tombamentos_existentes.add(tombamento)
        importados += 1

    db.commit()

    return ImportacaoCsvResponse(
        total_linhas=total_linhas,
        importados=importados,
        ignorados_duplicados=ignorados_duplicados,
        modelos_criados=modelos_criados,
        locais_criados=locais_criados,
        erros=erros,
    )

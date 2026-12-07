# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""
Serviço de Confecção Determinística, Aprovação Digital e Publicação de Balaústres.
Gera documentos .docx fiéis ao modelo oficial via `docxtpl`, converte para PDF
(LibreOffice Headless quando disponível, com fallback em ReportLab + QR Code)
e gerencia a cadeia de assinaturas (Secretário -> Orador -> Venerável Mestre).
"""
import hashlib
import io
import os
import shutil
import subprocess
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Tuple

import docx
import qrcode
from docxtpl import DocxTemplate
from fastapi import HTTPException
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session, joinedload

from core.constants import (
    CARGO_ID_CHANCELER,
    CARGO_ID_ORADOR,
    CARGO_ID_PRIMEIRO_VIGILANTE,
    CARGO_ID_SECRETARIO,
    CARGO_ID_SEGUNDO_VIGILANTE,
    CARGO_ID_TESOUREIRO,
    CARGO_ID_VENERAVEL_MESTRE,
)
from models.balaustre_models import (
    AssinaturaBalaustre,
    Balaustre,
    StatusBalaustreEnum,
)
from models.models import Documento, Loja, Mandato, Obreiro, SessaoMaconica
from schemas.balaustre_schema import (
    AssinaturaBalaustreResponse,
    BalaustreCreate,
    BalaustreDadosFormulario,
    BalaustrePrePreenchimentoResponse,
    BalaustreResponse,
    BalaustreResumo,
    BalaustreUpdate,
)

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEMPLATE_PADRAO_PATH = os.path.join(BASE_DIR, "armazenamento", "templates", "balaustre_padrao.docx")
ARMAZENAMENTO_PRIVADO_DIR = os.path.join(BASE_DIR, "armazenamento", "private", "lojas")


def _formatar_data_br(valor: Optional[date]) -> str:
    if not valor:
        return ""
    return valor.strftime("%d/%m/%Y")


def _formatar_hora(valor) -> str:
    if not valor:
        return ""
    if hasattr(valor, "strftime"):
        return valor.strftime("%H:%M")
    return str(valor)[:5]


def _formatar_endereco_loja(loja: Loja) -> str:
    partes = [loja.logradouro, f"nº {loja.numero}" if loja.numero else None, loja.bairro]
    return ", ".join([p for p in partes if p]) or "Templo da Oficina"


def _formatar_oriente_loja(loja: Loja) -> str:
    if loja.cidade and loja.estado:
        return f"{loja.cidade}/{loja.estado}"
    return loja.cidade or "Oriente da Oficina"


def _formatar_valor_monetario(valor: Optional[str]) -> str:
    texto = (valor or "").strip()
    if not texto:
        return "R$ 0,00"
    if texto.startswith("R$"):
        return texto
    return f"R$ {texto}"


def _resolver_oficiais_sessao(db: Session, loja_id: int, sessao: SessaoMaconica) -> Dict[str, str]:
    """Resolve as 7 principais dignidades/oficiais priorizando `cargos_temporarios` sobre `Mandato` ativo."""
    hoje = sessao.data_sessao or date.today()
    mandatos = (
        db.query(Mandato)
        .options(joinedload(Mandato.obreiro))
        .filter(
            Mandato.loja_id == loja_id,
            Mandato.data_inicio <= hoje,
        )
        .filter((Mandato.data_fim.is_(None)) | (Mandato.data_fim >= hoje))
        .all()
    )
    por_cargo: Dict[int, str] = {}
    for m in mandatos:
        if m.obreiro and m.cargo_id not in por_cargo:
            por_cargo[m.cargo_id] = m.obreiro.nome_completo

    temp = sessao.cargos_temporarios or {}

    def _pegar(chaves_temp: List[str], cargo_id: int) -> str:
        for k in chaves_temp:
            if temp.get(k):
                return str(temp[k])
        return por_cargo.get(cargo_id, "A preencher")

    return {
        "veneravel": _pegar(["Venerável Mestre", "Veneravel", "veneravel"], CARGO_ID_VENERAVEL_MESTRE),
        "primeiro_vigilante": _pegar(["1º Vigilante", "Primeiro Vigilante", "primeiro_vigilante"], CARGO_ID_PRIMEIRO_VIGILANTE),
        "segundo_vigilante": _pegar(["2º Vigilante", "Segundo Vigilante", "segundo_vigilante"], CARGO_ID_SEGUNDO_VIGILANTE),
        "orador": _pegar(["Orador", "orador"], CARGO_ID_ORADOR),
        "secretario": _pegar(["Secretário", "Secretario", "secretario"], CARGO_ID_SECRETARIO),
        "tesoureiro": _pegar(["Tesoureiro", "tesoureiro"], CARGO_ID_TESOUREIRO),
        "chanceler": _pegar(["Chanceler", "chanceler"], CARGO_ID_CHANCELER),
    }


def _obter_loja_e_sessao(db: Session, loja_id: int, sessao_id: int) -> Tuple[Loja, SessaoMaconica]:
    loja = (
        db.query(Loja)
        .options(joinedload(Loja.potencia), joinedload(Loja.obediencia))
        .filter(Loja.id == loja_id)
        .first()
    )
    if not loja:
        raise HTTPException(status_code=404, detail="Loja não encontrada.")

    sessao = (
        db.query(SessaoMaconica)
        .filter(SessaoMaconica.id == sessao_id, SessaoMaconica.loja_id == loja_id)
        .first()
    )
    if not sessao:
        raise HTTPException(status_code=404, detail="Sessão maçônica não encontrada nesta Loja.")
    return loja, sessao


def obter_pre_preenchimento(db: Session, loja_id: int, sessao_id: int) -> BalaustrePrePreenchimentoResponse:
    """Monta os dados iniciais do formulário de Balaústre a partir do `lojas_db`."""
    loja, sessao = _obter_loja_e_sessao(db, loja_id, sessao_id)
    oficiais = _resolver_oficiais_sessao(db, loja_id, sessao)

    sessao_anterior = (
        db.query(SessaoMaconica)
        .filter(
            SessaoMaconica.loja_id == loja_id,
            SessaoMaconica.id != sessao_id,
            SessaoMaconica.data_sessao <= sessao.data_sessao,
            SessaoMaconica.status.in_(["REALIZADA", "ENCERRADA"]),
        )
        .order_by(SessaoMaconica.data_sessao.desc(), SessaoMaconica.id.desc())
        .first()
    )

    tipo_val = sessao.tipo.value if hasattr(sessao.tipo, "value") else (sessao.tipo or "Ordinária")
    subtipo_val = sessao.subtipo.value if hasattr(sessao.subtipo, "value") else (sessao.subtipo or "")
    classe = f"{tipo_val} ({subtipo_val})".strip() if subtipo_val and subtipo_val != "Regular" else str(tipo_val)
    num_sessao = f"{sessao.numero_sessao}ª" if sessao.numero_sessao else "___ª"

    dados = BalaustreDadosFormulario(
        numero_sessao=num_sessao,
        classe_sessao=classe,
        hora_inicio=_formatar_hora(sessao.hora_inicio) or "20:00",
        dia_sessao=_formatar_data_br(sessao.data_sessao),
        veneravel=oficiais["veneravel"],
        primeiro_vigilante=oficiais["primeiro_vigilante"],
        segundo_vigilante=oficiais["segundo_vigilante"],
        orador=oficiais["orador"],
        secretario=oficiais["secretario"],
        tesoureiro=oficiais["tesoureiro"],
        chanceler=oficiais["chanceler"],
        data_sessao_anterior=_formatar_data_br(sessao_anterior.data_sessao) if sessao_anterior else "data anterior",
        emendas_tipo="sem",
        emendas_texto="",
        expediente_recebido=sessao.expedientes_recebidos or "Nada constou",
        expediente_expedido=sessao.expedientes_enviados or "Nada constou",
        saco_proposta="Nada constou",
        ordem_dia=sessao.pauta or "Nada constou",
        tempo_instrucao="Não houve",
        tronco_beneficencia="R$ 0,00",
        palavra="Nada constou",
        encerramento=_formatar_hora(sessao.hora_fim) or "22:00",
        data_assinatura=_formatar_data_br(sessao.data_sessao),
    )

    nome_completo = f"{loja.titulo_loja or 'ARLS'} {loja.nome_loja}".strip()
    filiacao = loja.filiacao_formatada.replace("\n", ", ") if loja.filiacao_formatada else "Grande Oriente"

    return BalaustrePrePreenchimentoResponse(
        sessao_id=sessao.id,
        numero_ata=sessao.numero_sessao,
        dados_formulario=dados,
        nome_loja=loja.nome_loja,
        numero_loja=str(loja.numero_loja or ""),
        filiacao_formatada=filiacao,
        endereco_templo=_formatar_endereco_loja(loja),
        oriente=_formatar_oriente_loja(loja),
    )


def _montar_contexto_template(loja: Loja, dados: BalaustreDadosFormulario) -> Dict[str, str]:
    """Constrói o dicionário determinístico exato para os marcadores do `.docx`."""
    def _fallback(val: Optional[str], padrao: str = "Nada constou") -> str:
        texto = (val or "").strip()
        return texto if texto else padrao

    if dados.emendas_tipo == "com" and (dados.emendas_texto or "").strip():
        emendas_str = f"com as seguintes emendas: {dados.emendas_texto.strip()} e sem mais"
    elif dados.emendas_tipo == "com":
        emendas_str = "com"
    else:
        emendas_str = "sem"

    classe = _fallback(dados.classe_sessao, "Ordinária")
    filiacao = loja.filiacao_formatada.replace("\n", ", ") if loja.filiacao_formatada else "Grande Oriente"
    nome_completo = f"{loja.titulo_loja or 'ARLS'} {loja.nome_loja}".strip()

    return {
        "NomeLoja": loja.nome_loja.upper(),
        "NomeLojaCompleto": nome_completo,
        "NumeroLoja": str(loja.numero_loja or ""),
        "FiliacaoFormatada": filiacao,
        "EnderecoTemplo": _formatar_endereco_loja(loja),
        "Oriente": _formatar_oriente_loja(loja),
        "NUMEROSESSAO": _fallback(dados.numero_sessao, "___ª"),
        "CLASSESESSAO": classe.upper(),
        "ClasseSessao": classe,
        "HoraInicioSessao": _fallback(dados.hora_inicio, "20:00"),
        "DiaSessao": _fallback(dados.dia_sessao, _formatar_data_br(date.today())),
        "Veneravel": _fallback(dados.veneravel, "A preencher"),
        "PrimeiroVigilante": _fallback(dados.primeiro_vigilante, "A preencher"),
        "SegundoVigilante": _fallback(dados.segundo_vigilante, "A preencher"),
        "Orador": _fallback(dados.orador, "A preencher"),
        "Secretario": _fallback(dados.secretario, "A preencher"),
        "Tesoureiro": _fallback(dados.tesoureiro, "A preencher"),
        "Chanceler": _fallback(dados.chanceler, "A preencher"),
        "DataSessaoAnterior": _fallback(dados.data_sessao_anterior, "data anterior"),
        "EmendasBalaustreAnterior": emendas_str,
        "ExpedienteRecebido": _fallback(dados.expediente_recebido),
        "ExpedienteExpedido": _fallback(dados.expediente_expedido),
        "SacoProposta": _fallback(dados.saco_proposta),
        "OrdemDia": _fallback(dados.ordem_dia),
        "TempoInstrucao": _fallback(dados.tempo_instrucao, "Não houve"),
        "TroncoBeneficiencia": _formatar_valor_monetario(dados.tronco_beneficencia),
        "Palavra": _fallback(dados.palavra),
        "Encerramento": _fallback(dados.encerramento, "22:00"),
        "DataAssinatura": _fallback(dados.data_assinatura, _formatar_data_br(date.today())),
    }


def _extrair_texto_docx(caminho_docx: str) -> str:
    doc = docx.Document(caminho_docx)
    linhas = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    return "\n\n".join(linhas)


def _gerar_pdf_via_libreoffice(caminho_docx: str, pasta_saida: str) -> Optional[str]:
    soffice = shutil.which("soffice")
    if not soffice:
        return None
    try:
        subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", pasta_saida, caminho_docx],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
        nome_pdf = os.path.splitext(os.path.basename(caminho_docx))[0] + ".pdf"
        caminho_pdf = os.path.join(pasta_saida, nome_pdf)
        return caminho_pdf if os.path.exists(caminho_pdf) else None
    except Exception:
        return None


def _gerar_pdf_fallback_reportlab(
    caminho_docx: str,
    caminho_pdf: str,
    loja: Loja,
    status_balaustre: str,
    assinaturas: List[AssinaturaBalaustre],
    hash_conteudo: str,
) -> None:
    """Gera PDF A4 oficial via ReportLab preservando o texto renderizado, assinaturas e QR Code."""
    texto = _extrair_texto_docx(caminho_docx)
    c = canvas.Canvas(caminho_pdf, pagesize=A4)
    largura, altura = A4
    margem_x = 20 * mm
    largura_util = largura - 2 * margem_x
    y = altura - 22 * mm

    # Marca d'água para documentos ainda não publicados
    if status_balaustre != StatusBalaustreEnum.PUBLICADO.value:
        c.saveState()
        c.setFillColorRGB(0.88, 0.88, 0.88)
        c.setFont("Helvetica-Bold", 46)
        c.translate(largura / 2, altura / 2)
        c.rotate(35)
        c.drawCentredString(0, 0, "RASCUNHO / EM REVISÃO")
        c.restoreState()

    c.setFillColorRGB(0.1, 0.1, 0.1)
    for idx, paragrafo in enumerate(texto.split("\n\n")):
        if idx < 3:
            c.setFont("Helvetica-Bold", 11)
        else:
            c.setFont("Helvetica", 10)

        palavras = paragrafo.split()
        linha_atual = ""
        for palavra in palavras:
            teste = f"{linha_atual} {palavra}".strip()
            fonte = "Helvetica-Bold" if idx < 3 else "Helvetica"
            tam = 11 if idx < 3 else 10
            if c.stringWidth(teste, fonte, tam) <= largura_util:
                linha_atual = teste
            else:
                if idx < 3:
                    c.drawCentredString(largura / 2, y, linha_atual)
                else:
                    c.drawString(margem_x, y, linha_atual)
                y -= 5.5 * mm
                linha_atual = palavra
                if y < 50 * mm:
                    c.showPage()
                    y = altura - 22 * mm
                    c.setFont(fonte, tam)
        if linha_atual:
            if idx < 3:
                c.drawCentredString(largura / 2, y, linha_atual)
            else:
                c.drawString(margem_x, y, linha_atual)
            y -= 7 * mm

    # Bloco de Assinaturas Digitais
    y = max(y - 12 * mm, 45 * mm)
    c.setFont("Helvetica-Bold", 9)
    col_w = largura_util / 3
    papeis = [
        ("SECRETARIO", "SECRETÁRIO"),
        ("ORADOR", "ORADOR"),
        ("VENERAVEL_MESTRE", "VENERÁVEL MESTRE"),
    ]
    assinaturas_por_papel = {a.papel: a for a in assinaturas if a.acao == "APROVADO"}

    for i, (chave, rotulo) in enumerate(papeis):
        cx = margem_x + col_w * i + col_w / 2
        c.line(cx - 24 * mm, y, cx + 24 * mm, y)
        c.setFont("Helvetica-Bold", 8)
        c.drawCentredString(cx, y - 4 * mm, rotulo)
        ass = assinaturas_por_papel.get(chave)
        if ass and ass.obreiro:
            c.setFont("Helvetica", 7)
            c.drawCentredString(cx, y - 8 * mm, ass.obreiro.nome_completo[:28])
            if ass.assinado_em:
                c.drawCentredString(cx, y - 11.5 * mm, ass.assinado_em.strftime("%d/%m/%Y %H:%M"))

    # QR Code de Verificação
    qr = qrcode.QRCode(box_size=2, border=1)
    qr.add_data(f"SIGMA-BALAUSTRE:{loja.id}:{hash_conteudo}")
    qr.make(fit=True)
    img_qr = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img_qr.save(buf, format="PNG")
    buf.seek(0)
    c.drawImage(ImageReader(buf), largura - 35 * mm, 12 * mm, width=18 * mm, height=18 * mm)
    c.setFont("Helvetica", 7)
    c.drawString(margem_x, 15 * mm, f"Autenticidade SHA-256: {hash_conteudo}")
    c.save()


def _gerar_arquivos_balaustre(
    db: Session,
    loja: Loja,
    balaustre: Balaustre,
    dados: BalaustreDadosFormulario,
) -> Tuple[str, str, str, str]:
    """Renderiza DOCX via `docxtpl` e PDF, retornando (docx_path, pdf_path, sha256, texto)."""
    if not os.path.exists(TEMPLATE_PADRAO_PATH):
        raise HTTPException(
            status_code=500,
            detail="Template padrão de Balaústre não encontrado no servidor.",
        )

    pasta_loja = os.path.join(ARMAZENAMENTO_PRIVADO_DIR, str(loja.id), "balaustres")
    os.makedirs(pasta_loja, exist_ok=True)

    nome_base = f"balaustre_sessao_{balaustre.sessao_id}_v{balaustre.versao}"
    caminho_docx = os.path.join(pasta_loja, f"{nome_base}.docx")
    caminho_pdf = os.path.join(pasta_loja, f"{nome_base}.pdf")

    tpl = DocxTemplate(TEMPLATE_PADRAO_PATH)
    config_doc = loja.configuracoes_documento or {}
    logo_custom = config_doc.get("logo_path")
    if logo_custom and os.path.exists(logo_custom):
        try:
            tpl.replace_pic("image1.png", logo_custom)
        except Exception:
            pass

    contexto = _montar_contexto_template(loja, dados)
    tpl.render(contexto)
    tpl.save(caminho_docx)

    texto_renderizado = _extrair_texto_docx(caminho_docx)
    hash_conteudo = hashlib.sha256(texto_renderizado.encode("utf-8")).hexdigest()

    pdf_libre = _gerar_pdf_via_libreoffice(caminho_docx, pasta_loja)
    if pdf_libre and pdf_libre != caminho_pdf:
        shutil.move(pdf_libre, caminho_pdf)
    elif not pdf_libre:
        _gerar_pdf_fallback_reportlab(
            caminho_docx=caminho_docx,
            caminho_pdf=caminho_pdf,
            loja=loja,
            status_balaustre=balaustre.status,
            assinaturas=balaustre.assinaturas,
            hash_conteudo=hash_conteudo,
        )

    with open(caminho_pdf, "rb") as f:
        hash_pdf = hashlib.sha256(f.read()).hexdigest()

    return caminho_docx, caminho_pdf, hash_pdf, texto_renderizado


def _montar_resposta(balaustre: Balaustre) -> BalaustreResponse:
    dados_dict = balaustre.dados_formulario or {}
    dados = BalaustreDadosFormulario(**dados_dict)
    texto = None
    if balaustre.caminho_docx and os.path.exists(balaustre.caminho_docx):
        try:
            texto = _extrair_texto_docx(balaustre.caminho_docx)
        except Exception:
            texto = None

    assinaturas_resp = [
        AssinaturaBalaustreResponse(
            id=a.id,
            obreiro_id=a.obreiro_id,
            obreiro_nome=a.obreiro.nome_completo if a.obreiro else None,
            cargo_id=a.cargo_id,
            papel=a.papel,
            ordem_etapa=a.ordem_etapa,
            acao=a.acao,
            hash_conteudo=a.hash_conteudo,
            observacao=a.observacao,
            assinado_em=a.assinado_em,
        )
        for a in (balaustre.assinaturas or [])
    ]

    return BalaustreResponse(
        id=balaustre.id,
        loja_id=balaustre.loja_id,
        sessao_id=balaustre.sessao_id,
        sessao_titulo=balaustre.sessao.titulo if balaustre.sessao else None,
        sessao_data=_formatar_data_br(balaustre.sessao.data_sessao) if balaustre.sessao else None,
        numero_ata=balaustre.numero_ata,
        status=balaustre.status,
        versao=balaustre.versao,
        documento_id=balaustre.documento_id,
        criado_em=balaustre.criado_em,
        publicado_em=balaustre.publicado_em,
        dados_formulario=dados,
        caminho_docx=balaustre.caminho_docx,
        caminho_pdf=balaustre.caminho_pdf,
        hash_documento=balaustre.hash_documento,
        observacao_devolucao=balaustre.observacao_devolucao,
        texto_renderizado=texto,
        assinaturas=assinaturas_resp,
    )


def listar_balaustres_loja(db: Session, loja_id: int) -> List[BalaustreResumo]:
    itens = (
        db.query(Balaustre)
        .options(joinedload(Balaustre.sessao))
        .filter(Balaustre.loja_id == loja_id)
        .order_by(Balaustre.id.desc())
        .all()
    )
    return [
        BalaustreResumo(
            id=b.id,
            loja_id=b.loja_id,
            sessao_id=b.sessao_id,
            sessao_titulo=b.sessao.titulo if b.sessao else None,
            sessao_data=_formatar_data_br(b.sessao.data_sessao) if b.sessao else None,
            numero_ata=b.numero_ata,
            status=b.status,
            versao=b.versao,
            documento_id=b.documento_id,
            criado_em=b.criado_em,
            publicado_em=b.publicado_em,
        )
        for b in itens
    ]


def obter_balaustre_detalhe(db: Session, loja_id: int, balaustre_id: int) -> BalaustreResponse:
    balaustre = (
        db.query(Balaustre)
        .options(
            joinedload(Balaustre.sessao),
            joinedload(Balaustre.assinaturas).joinedload(AssinaturaBalaustre.obreiro),
        )
        .filter(Balaustre.id == balaustre_id, Balaustre.loja_id == loja_id)
        .first()
    )
    if not balaustre:
        raise HTTPException(status_code=404, detail="Balaústre não encontrado nesta Loja.")
    return _montar_resposta(balaustre)


def criar_balaustre(
    db: Session,
    loja_id: int,
    payload: BalaustreCreate,
    obreiro: Optional[Obreiro],
) -> BalaustreResponse:
    loja, sessao = _obter_loja_e_sessao(db, loja_id, payload.sessao_id)
    existente = db.query(Balaustre).filter(Balaustre.sessao_id == sessao.id).first()
    if existente:
        raise HTTPException(status_code=409, detail="Já existe um Balaústre vinculado a esta sessão.")

    balaustre = Balaustre(
        loja_id=loja_id,
        sessao_id=sessao.id,
        numero_ata=payload.numero_ata or sessao.numero_sessao,
        status=StatusBalaustreEnum.RASCUNHO.value,
        dados_formulario=payload.dados_formulario.model_dump(),
        criado_por_obreiro_id=obreiro.id if obreiro else None,
        versao=1,
    )
    db.add(balaustre)
    db.flush()

    docx_p, pdf_p, hash_pdf, _ = _gerar_arquivos_balaustre(db, loja, balaustre, payload.dados_formulario)
    balaustre.caminho_docx = docx_p
    balaustre.caminho_pdf = pdf_p
    balaustre.hash_documento = hash_pdf
    db.commit()
    db.refresh(balaustre)
    return obter_balaustre_detalhe(db, loja_id, balaustre.id)


def atualizar_balaustre(
    db: Session,
    loja_id: int,
    balaustre_id: int,
    payload: BalaustreUpdate,
) -> BalaustreResponse:
    balaustre = (
        db.query(Balaustre)
        .filter(Balaustre.id == balaustre_id, Balaustre.loja_id == loja_id)
        .first()
    )
    if not balaustre:
        raise HTTPException(status_code=404, detail="Balaústre não encontrado.")

    if balaustre.status not in (StatusBalaustreEnum.RASCUNHO.value, StatusBalaustreEnum.EM_CORRECAO.value):
        raise HTTPException(
            status_code=400,
            detail=f"Edição bloqueada: o Balaústre está no estágio '{balaustre.status}'.",
        )

    loja, _ = _obter_loja_e_sessao(db, loja_id, balaustre.sessao_id)
    if payload.numero_ata is not None:
        balaustre.numero_ata = payload.numero_ata
    balaustre.dados_formulario = payload.dados_formulario.model_dump()
    balaustre.versao += 1

    docx_p, pdf_p, hash_pdf, _ = _gerar_arquivos_balaustre(db, loja, balaustre, payload.dados_formulario)
    balaustre.caminho_docx = docx_p
    balaustre.caminho_pdf = pdf_p
    balaustre.hash_documento = hash_pdf
    db.commit()
    return obter_balaustre_detalhe(db, loja_id, balaustre.id)


def _registrar_assinatura(
    db: Session,
    balaustre: Balaustre,
    obreiro: Optional[Obreiro],
    cargo_id: int,
    papel: str,
    ordem_etapa: int,
    acao: str,
    observacao: Optional[str],
) -> None:
    if not obreiro:
        raise HTTPException(status_code=400, detail="Usuário autenticado não possui vínculo de Obreiro para assinar.")

    existente = (
        db.query(AssinaturaBalaustre)
        .filter(
            AssinaturaBalaustre.balaustre_id == balaustre.id,
            AssinaturaBalaustre.papel == papel,
            AssinaturaBalaustre.acao == acao,
        )
        .first()
    )
    if existente:
        db.delete(existente)
        db.flush()

    assinatura = AssinaturaBalaustre(
        balaustre_id=balaustre.id,
        obreiro_id=obreiro.id,
        cargo_id=cargo_id,
        papel=papel,
        ordem_etapa=ordem_etapa,
        acao=acao,
        hash_conteudo=balaustre.hash_documento or "",
        observacao=observacao,
    )
    db.add(assinatura)


def submeter_para_orador(
    db: Session,
    loja_id: int,
    balaustre_id: int,
    obreiro: Optional[Obreiro],
    observacao: Optional[str] = None,
) -> BalaustreResponse:
    balaustre = db.query(Balaustre).filter(Balaustre.id == balaustre_id, Balaustre.loja_id == loja_id).first()
    if not balaustre:
        raise HTTPException(status_code=404, detail="Balaústre não encontrado.")
    if balaustre.status not in (StatusBalaustreEnum.RASCUNHO.value, StatusBalaustreEnum.EM_CORRECAO.value):
        raise HTTPException(status_code=400, detail="Somente rascunhos ou atas em correção podem ser submetidos ao Orador.")

    # Limpa assinaturas de ciclos anteriores ao iniciar nova rodada
    db.query(AssinaturaBalaustre).filter(AssinaturaBalaustre.balaustre_id == balaustre.id).delete()
    balaustre.observacao_devolucao = None
    _registrar_assinatura(db, balaustre, obreiro, CARGO_ID_SECRETARIO, "SECRETARIO", 1, "APROVADO", observacao)
    balaustre.status = StatusBalaustreEnum.AGUARDANDO_ORADOR.value
    db.commit()
    return obter_balaustre_detalhe(db, loja_id, balaustre.id)


def aprovar_orador(
    db: Session,
    loja_id: int,
    balaustre_id: int,
    obreiro: Optional[Obreiro],
    observacao: Optional[str] = None,
) -> BalaustreResponse:
    balaustre = db.query(Balaustre).filter(Balaustre.id == balaustre_id, Balaustre.loja_id == loja_id).first()
    if not balaustre:
        raise HTTPException(status_code=404, detail="Balaústre não encontrado.")
    if balaustre.status != StatusBalaustreEnum.AGUARDANDO_ORADOR.value:
        raise HTTPException(status_code=400, detail="Este Balaústre não está aguardando parecer do Orador.")

    _registrar_assinatura(db, balaustre, obreiro, CARGO_ID_ORADOR, "ORADOR", 2, "APROVADO", observacao)
    balaustre.status = StatusBalaustreEnum.AGUARDANDO_VM.value
    db.commit()
    return obter_balaustre_detalhe(db, loja_id, balaustre.id)


def aprovar_vm_e_publicar(
    db: Session,
    loja_id: int,
    balaustre_id: int,
    obreiro: Optional[Obreiro],
    observacao: Optional[str] = None,
) -> BalaustreResponse:
    balaustre = (
        db.query(Balaustre)
        .options(joinedload(Balaustre.assinaturas).joinedload(AssinaturaBalaustre.obreiro))
        .filter(Balaustre.id == balaustre_id, Balaustre.loja_id == loja_id)
        .first()
    )
    if not balaustre:
        raise HTTPException(status_code=404, detail="Balaústre não encontrado.")
    if balaustre.status != StatusBalaustreEnum.AGUARDANDO_VM.value:
        raise HTTPException(status_code=400, detail="Este Balaústre não está aguardando homologação do Venerável Mestre.")

    loja, sessao = _obter_loja_e_sessao(db, loja_id, balaustre.sessao_id)
    _registrar_assinatura(db, balaustre, obreiro, CARGO_ID_VENERAVEL_MESTRE, "VENERAVEL_MESTRE", 3, "APROVADO", observacao)
    balaustre.status = StatusBalaustreEnum.PUBLICADO.value
    balaustre.publicado_em = datetime.now(timezone.utc)
    db.flush()
    db.refresh(balaustre)

    dados = BalaustreDadosFormulario(**(balaustre.dados_formulario or {}))
    docx_p, pdf_p, hash_pdf, _ = _gerar_arquivos_balaustre(db, loja, balaustre, dados)
    balaustre.caminho_docx = docx_p
    balaustre.caminho_pdf = pdf_p
    balaustre.hash_documento = hash_pdf

    tamanho = os.path.getsize(pdf_p) if os.path.exists(pdf_p) else None
    doc = Documento(
        titulo=f"Balaústre - {sessao.titulo} ({_formatar_data_br(sessao.data_sessao)})",
        tipo_documento="BALAUSTRE",
        caminho_arquivo=pdf_p,
        nome_arquivo=os.path.basename(pdf_p),
        tipo_arquivo="pdf",
        tamanho_bytes=tamanho,
        descricao=f"Ata oficial aprovada em cadeia (Secretário, Orador e Venerável Mestre). SHA-256: {hash_pdf}",
        visibilidade="LOCAL",
        ativo=True,
        loja_id=loja_id,
        enviado_por_obreiro_id=obreiro.id if obreiro else balaustre.criado_por_obreiro_id,
        sessao_id=sessao.id,
    )
    db.add(doc)
    db.flush()
    balaustre.documento_id = doc.id
    db.commit()
    return obter_balaustre_detalhe(db, loja_id, balaustre.id)


def devolver_para_correcao(
    db: Session,
    loja_id: int,
    balaustre_id: int,
    obreiro: Optional[Obreiro],
    papel: str,
    cargo_id: int,
    ordem_etapa: int,
    observacao: Optional[str],
) -> BalaustreResponse:
    if not (observacao or "").strip():
        raise HTTPException(status_code=400, detail="Informe o motivo da devolução para correção.")

    balaustre = db.query(Balaustre).filter(Balaustre.id == balaustre_id, Balaustre.loja_id == loja_id).first()
    if not balaustre:
        raise HTTPException(status_code=404, detail="Balaústre não encontrado.")

    _registrar_assinatura(db, balaustre, obreiro, cargo_id, papel, ordem_etapa, "DEVOLVIDO", observacao.strip())
    balaustre.status = StatusBalaustreEnum.EM_CORRECAO.value
    balaustre.observacao_devolucao = observacao.strip()
    db.commit()
    return obter_balaustre_detalhe(db, loja_id, balaustre.id)

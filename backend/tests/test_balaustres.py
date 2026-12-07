# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""
Testes automatizados do Módulo de Balaústres (Atas Maçônicas):
- Pré-preenchimento automático a partir de Loja, Mandatos e SessaoMaconica
- Renderização determinística DOCX/PDF via docxtpl
- Fluxo de aprovação digital em cadeia (Secretário -> Orador -> Venerável Mestre)
- Devolução para correção e bloqueio de edição durante revisão
- Publicação automática em `documentos` (tipo_documento='BALAUSTRE')
"""
from datetime import date, time
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app
from core.dependencies import get_usuario_e_obreiro, get_usuario_e_obreiro_opcional, UsuarioEsigma
from core.auth_esigma import obter_usuario_esigma
from core.service_auth import exigir_chave_de_servico
from models.models import (
    Documento,
    Loja,
    Mandato,
    Obediencia,
    Obreiro,
    SessaoMaconica,
    TipoObedienciaEnum,
    TipoSessaoEnum,
)

SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
test_engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def override_usuario_vm():
    usuario = UsuarioEsigma(
        email="vm@teste.lojas",
        user_id="user-123",
        role="super_admin",
        organizacao_id="1",
        cim="0292936",
        cpf="11122233344",
        modulos_ativos=["lojas", "corevm"],
    )
    obreiro = Obreiro(
        id=1,
        nome_completo="José Antonio Lisboa",
        cim="0292936",
        cpf="11122233344",
        email="vm@teste.lojas",
        hash_senha="hash",
        status="Ativo",
    )
    return usuario, obreiro


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_usuario_e_obreiro] = override_usuario_vm
    app.dependency_overrides[get_usuario_e_obreiro_opcional] = override_usuario_vm
    app.dependency_overrides[obter_usuario_esigma] = lambda: override_usuario_vm()[0]
    app.dependency_overrides[exigir_chave_de_servico] = lambda: True

    db = TestingSessionLocal()
    potencia = Obediencia(
        id=1,
        nome="Grande Oriente do Brasil",
        sigla="GOB",
        tipo=TipoObedienciaEnum.FEDERAL,
        nome_contato_tecnico="Admin GOB",
        email_contato_tecnico="admin@gob.org.br",
    )
    obediencia = Obediencia(
        id=2,
        nome="Grande Oriente do Estado de Goiás",
        sigla="GOEG",
        tipo=TipoObedienciaEnum.ESTADUAL,
        nome_contato_tecnico="Admin GOEG",
        email_contato_tecnico="admin@goeg.org.br",
    )
    db.add_all([potencia, obediencia])

    loja = Loja(
        id=1,
        nome_loja="João Pedro Junqueira",
        titulo_loja="ARLS",
        codigo_loja="loja-2181",
        numero_loja="2181",
        potencia_id=1,
        obediencia_id=2,
        logradouro="Avenida 9",
        numero="Área A-2",
        bairro="Conjunto Mirage",
        cidade="Anápolis",
        estado="GO",
        nome_contato_tecnico="Admin",
        email_contato_tecnico="admin@teste.lojas",
    )
    db.add(loja)

    obreiro_vm = Obreiro(
        id=1,
        nome_completo="José Antonio Lisboa",
        cim="0292936",
        cpf="11122233344",
        email="vm@teste.lojas",
        hash_senha="hash",
        status="Ativo",
    )
    obreiro_sec = Obreiro(
        id=2,
        nome_completo="Carlos Eduardo Secretário",
        cim="0111222",
        cpf="22233344455",
        email="sec@teste.lojas",
        hash_senha="hash",
        status="Ativo",
    )
    db.add_all([obreiro_vm, obreiro_sec])

    db.add_all([
        Mandato(loja_id=1, obreiro_id=1, cargo_id=1, data_inicio=date(2025, 1, 1)),
        Mandato(loja_id=1, obreiro_id=2, cargo_id=5, data_inicio=date(2025, 1, 1)),
    ])

    sessao_ant = SessaoMaconica(
        id=1,
        loja_id=1,
        titulo="Sessão Anterior",
        numero_sessao=144,
        data_sessao=date(2026, 11, 23),
        hora_inicio=time(20, 0),
        hora_fim=time(22, 0),
        tipo=TipoSessaoEnum.ORDINARIA,
        status="ENCERRADA",
    )
    sessao_atual = SessaoMaconica(
        id=2,
        loja_id=1,
        titulo="Sessão Ordinária de Dezembro",
        numero_sessao=145,
        data_sessao=date(2026, 12, 7),
        hora_inicio=time(20, 0),
        hora_fim=time(22, 15),
        tipo=TipoSessaoEnum.ORDINARIA,
        status="REALIZADA",
        pauta="Leitura de prancha da Secretaria Geral",
        expedientes_recebidos="Prancha 042/2026",
        expedientes_enviados="Ofício 019/2026",
        cargos_temporarios={"Orador": "Irmão Orador Ad Hoc"},
    )
    db.add_all([sessao_ant, sessao_atual])
    db.commit()
    db.close()

    yield
    Base.metadata.drop_all(bind=test_engine)


client = TestClient(app)


def test_fluxo_completo_balaustre_e_aprovacao():
    # 1. Pré-preenchimento automático a partir da Sessão
    res_pre = client.get("/api/v1/lojas/1/balaustres/sessoes/2/pre-preenchimento")
    assert res_pre.status_code == 200
    pre = res_pre.json()
    assert pre["nome_loja"] == "João Pedro Junqueira"
    assert pre["dados_formulario"]["veneravel"] == "José Antonio Lisboa"
    assert pre["dados_formulario"]["secretario"] == "Carlos Eduardo Secretário"
    assert pre["dados_formulario"]["orador"] == "Irmão Orador Ad Hoc"
    assert pre["dados_formulario"]["data_sessao_anterior"] == "23/11/2026"

    # 2. Criar rascunho de Balaústre
    dados = pre["dados_formulario"]
    dados["tronco_beneficencia"] = "180,00"
    dados["saco_proposta"] = "Uma proposta de sindicância"
    dados["tempo_instrucao"] = "Simbologia do Grau de Aprendiz"
    dados["palavra"] = "Fraterna acolhida aos visitantes"

    res_create = client.post(
        "/api/v1/lojas/1/balaustres",
        json={"sessao_id": 2, "numero_ata": 145, "dados_formulario": dados},
    )
    assert res_create.status_code == 201
    bal = res_create.json()
    bal_id = bal["id"]
    assert bal["status"] == "RASCUNHO"
    assert "{{" not in (bal["texto_renderizado"] or "")
    assert "R$ 180,00" in bal["texto_renderizado"]
    assert "Anápolis/GO" in bal["texto_renderizado"]
    assert os.path.exists(bal["caminho_docx"])
    assert os.path.exists(bal["caminho_pdf"])

    # 3. Secretário submete para o Orador
    res_sub = client.post(f"/api/v1/lojas/1/balaustres/{bal_id}/submeter", json={"observacao": "Lavrado conforme sessão"})
    assert res_sub.status_code == 200
    assert res_sub.json()["status"] == "AGUARDANDO_ORADOR"

    # Bloqueio de edição durante revisão
    res_edit_bloq = client.put(
        f"/api/v1/lojas/1/balaustres/{bal_id}",
        json={"numero_ata": 145, "dados_formulario": dados},
    )
    assert res_edit_bloq.status_code == 400

    # 4. Orador devolve para correção
    res_dev = client.post(
        f"/api/v1/lojas/1/balaustres/{bal_id}/devolver-orador",
        json={"observacao": "Corrigir horário de encerramento para 22:20"},
    )
    assert res_dev.status_code == 200
    assert res_dev.json()["status"] == "EM_CORRECAO"

    # Secretário corrige e reenvia
    dados["encerramento"] = "22:20"
    res_upd = client.put(
        f"/api/v1/lojas/1/balaustres/{bal_id}",
        json={"numero_ata": 145, "dados_formulario": dados},
    )
    assert res_upd.status_code == 200
    assert res_upd.json()["versao"] == 2
    assert "22:20" in res_upd.json()["texto_renderizado"]

    assert client.post(f"/api/v1/lojas/1/balaustres/{bal_id}/submeter", json={}).status_code == 200

    # 5. Orador aprova e envia para o VM
    res_orador = client.post(f"/api/v1/lojas/1/balaustres/{bal_id}/aprovar-orador", json={"observacao": "Conforme"})
    assert res_orador.status_code == 200
    assert res_orador.json()["status"] == "AGUARDANDO_VM"

    # 6. VM homologa e publica oficialmente no Lojas
    res_vm = client.post(f"/api/v1/lojas/1/balaustres/{bal_id}/aprovar-vm", json={"observacao": "Aprovado"})
    assert res_vm.status_code == 200
    pub = res_vm.json()
    assert pub["status"] == "PUBLICADO"
    assert pub["documento_id"] is not None
    assert len(pub["assinaturas"]) == 3

    # Verifica se o documento oficial foi criado na tabela `documentos`
    db = TestingSessionLocal()
    doc = db.query(Documento).filter(Documento.id == pub["documento_id"]).first()
    assert doc is not None
    assert doc.tipo_documento == "BALAUSTRE"
    assert doc.sessao_id == 2
    db.close()

    # Download de PDF e DOCX
    assert client.get(f"/api/v1/lojas/1/balaustres/{bal_id}/arquivo?formato=pdf").status_code == 200
    assert client.get(f"/api/v1/lojas/1/balaustres/{bal_id}/arquivo?formato=docx").status_code == 200

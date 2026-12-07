# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""
Testes automatizados do módulo de Controle de Patrimônio:
- Hierarquia em cascata (Locais -> Resumo agrupado por modelo -> Unidades sob demanda)
- Catálogo com foto única compartilhada
- Cadastro em lote (100 cadeiras a partir de 1 modelo)
- Consulta por QR Code e movimentação com histórico
- Geração de PNG e PDF de etiquetas QR Code
- Campanha de inventário e sincronização offline em lote
"""
import io
import os
import shutil
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.auth_esigma import UsuarioEsigma
from core.constants import (
    CARGO_ID_ARQUITETO,
    CARGO_ID_SECRETARIO,
    CARGO_ID_TESOUREIRO,
    CARGO_ID_VENERAVEL_MESTRE,
)
from core.dependencies import (
    get_db,
    get_usuario_e_obreiro,
    get_usuario_e_obreiro_opcional,
)
from database import Base
from main import app
from models.models import Cargo, Loja, Mandato, Obediencia, Obreiro, TipoObedienciaEnum, TipoPapelEnum
from services.patrimonio_service import DIRETORIO_BASE_ARMAZENAMENTO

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


def _usuario_admin_teste() -> UsuarioEsigma:
    return UsuarioEsigma(
        email="admin@patrimonio.test",
        user_id="usr-pat-01",
        role="super_admin",
        organizacao_id=2181,
        modulos_ativos=["lojas", "patrimonio"],
        cim="0000001",
        cpf="00000000000",
    )


def override_usuario():
    return _usuario_admin_teste(), None


@pytest.fixture(autouse=True)
def preparar_banco_e_overrides():
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_usuario_e_obreiro] = override_usuario
    app.dependency_overrides[get_usuario_e_obreiro_opcional] = override_usuario

    db = TestingSessionLocal()
    obediencia = Obediencia(
        id=1,
        nome="Grande Oriente Teste",
        sigla="GOT",
        tipo=TipoObedienciaEnum.FEDERAL,
        nome_contato_tecnico="Contato Teste",
        email_contato_tecnico="contato@got.test",
    )
    loja = Loja(
        id=2181,
        nome_loja="Loja Teste Patrimônio",
        codigo_loja="2181",
        numero_loja="2181",
        potencia_id=1,
        nome_contato_tecnico="Contato Loja",
        email_contato_tecnico="loja@teste.test",
    )
    db.add(obediencia)
    db.add(loja)
    db.commit()
    db.close()

    yield

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    pasta_teste = os.path.join(DIRETORIO_BASE_ARMAZENAMENTO, "loja_2181")
    if os.path.exists(pasta_teste):
        shutil.rmtree(pasta_teste, ignore_errors=True)


client = TestClient(app)


def test_fluxo_completo_100_cadeiras_cascata_qr_pdf_e_inventario():
    # 1. Criar hierarquia em cascata: Prédio -> Sala
    res_predio = client.post(
        "/api/v1/lojas/2181/patrimonio/locais",
        json={"nome": "Templo Principal", "tipo": "Prédio"},
    )
    assert res_predio.status_code == 201
    predio_id = res_predio.json()["id"]

    res_sala_a = client.post(
        "/api/v1/lojas/2181/patrimonio/locais",
        json={"nome": "Salão de Banquetes", "tipo": "Sala", "pai_id": predio_id},
    )
    assert res_sala_a.status_code == 201
    sala_a_id = res_sala_a.json()["id"]

    res_sala_b = client.post(
        "/api/v1/lojas/2181/patrimonio/locais",
        json={"nome": "Depósito Anexo", "tipo": "Depósito", "pai_id": predio_id},
    )
    assert res_sala_b.status_code == 201
    sala_b_id = res_sala_b.json()["id"]

    # 2. Criar 1 modelo no catálogo e enviar 1 foto única
    res_modelo = client.post(
        "/api/v1/lojas/2181/patrimonio/modelos",
        json={
            "nome": "Cadeira Estofada Azul",
            "categoria": "Mobiliário",
            "fabricante_modelo": "FlexForm X10",
            "valor_referencia": 350.0,
        },
    )
    assert res_modelo.status_code == 201
    modelo_id = res_modelo.json()["id"]

    # Simula upload de 1 imagem PNG mínima válida
    imagem_fake = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
    res_foto = client.post(
        f"/api/v1/lojas/2181/patrimonio/modelos/{modelo_id}/foto",
        files={"arquivo": ("cadeira.png", imagem_fake, "image/png")},
    )
    assert res_foto.status_code == 200
    assert res_foto.json()["foto_referencia_caminho"] is not None

    # 3. Cadastro em lote: multiplicar por 100 unidades
    res_lote = client.post(
        "/api/v1/lojas/2181/patrimonio/bens/lote",
        json={
            "modelo_id": modelo_id,
            "local_atual_id": sala_a_id,
            "quantidade": 100,
            "prefixo_tombamento": "CAD",
            "numero_inicial": 1,
            "digitos_sequencia": 4,
            "responsavel_nome": "Ir. Tesoureiro",
        },
    )
    assert res_lote.status_code == 201
    lote = res_lote.json()
    assert lote["quantidade_criada"] == 100
    assert lote["primeiro_tombamento"] == "CAD-0001"
    assert lote["ultimo_tombamento"] == "CAD-0100"

    primeiro_bem = lote["bens"][0]
    segundo_bem = lote["bens"][1]
    assert primeiro_bem["codigo_qr"] != segundo_bem["codigo_qr"]

    # 4. Visão em cascata: árvore de locais com contadores acumulados
    res_arvore = client.get("/api/v1/lojas/2181/patrimonio/locais/arvore")
    assert res_arvore.status_code == 200
    arvore = res_arvore.json()
    assert len(arvore) == 1
    assert arvore[0]["total_bens_acumulado"] == 100

    # Visão em cascata: resumo agrupado (1 linha de grupo para 100 cadeiras)
    res_resumo = client.get(f"/api/v1/lojas/2181/patrimonio/cascata/resumo?local_id={sala_a_id}")
    assert res_resumo.status_code == 200
    resumo = res_resumo.json()
    assert len(resumo) == 1
    assert resumo[0]["quantidade_total"] == 100
    assert resumo[0]["possui_foto"] is True

    # 5. Leitura por QR Code e movimentação para Depósito
    res_qr = client.get(f"/api/v1/lojas/2181/patrimonio/qr/{primeiro_bem['codigo_qr']}")
    assert res_qr.status_code == 200
    assert res_qr.json()["codigo_tombamento"] == "CAD-0001"
    assert res_qr.json()["foto_efetiva_disponivel"] is True

    res_mov = client.post(
        f"/api/v1/lojas/2181/patrimonio/bens/{primeiro_bem['id']}/movimentar",
        json={
            "local_destino_id": sala_b_id,
            "motivo": "Reserva para manutenção",
        },
    )
    assert res_mov.status_code == 200
    assert res_mov.json()["local_atual_id"] == sala_b_id
    assert len(res_mov.json()["movimentacoes"]) == 1

    # 6. Geração de PNG e PDF de etiquetas QR Code
    res_png = client.get(f"/api/v1/lojas/2181/patrimonio/bens/{primeiro_bem['id']}/qrcode.png")
    assert res_png.status_code == 200
    assert res_png.headers["content-type"] == "image/png"

    res_pdf = client.post(
        "/api/v1/lojas/2181/patrimonio/etiquetas/pdf",
        json={"bem_ids": [b["id"] for b in lote["bens"][:30]]},
    )
    assert res_pdf.status_code == 200
    assert res_pdf.headers["content-type"] == "application/pdf"
    assert res_pdf.content.startswith(b"%PDF-")

    # 7. Campanha de inventário + sincronização offline
    res_inv = client.post(
        "/api/v1/lojas/2181/patrimonio/inventarios",
        json={"titulo": "Inventário Anual Salão", "local_id": sala_a_id},
    )
    assert res_inv.status_code == 201
    inv_id = res_inv.json()["id"]
    assert res_inv.json()["total_itens"] == 99  # 1 cadeira foi movida para sala_b

    # Sincroniza offline: 2 itens da sala_a + 1 item da sala_b encontrado por engano na sala_a
    res_sync = client.post(
        f"/api/v1/lojas/2181/patrimonio/inventarios/{inv_id}/sincronizar",
        json={
            "conferencias": [
                {"codigo_qr": segundo_bem["codigo_qr"], "local_encontrado_id": sala_a_id},
                {"codigo_qr": lote["bens"][2]["codigo_qr"], "local_encontrado_id": sala_a_id},
                {"codigo_qr": primeiro_bem["codigo_qr"], "local_encontrado_id": sala_a_id},
            ]
        },
    )
    assert res_sync.status_code == 200
    dados_sync = res_sync.json()
    assert dados_sync["total_conferidos"] == 3
    assert dados_sync["total_divergencias"] == 1

    res_concluir = client.post(f"/api/v1/lojas/2181/patrimonio/inventarios/{inv_id}/concluir")
    assert res_concluir.status_code == 200
    assert res_concluir.json()["status"] == "Concluído"

    # 8. Relatórios Completo e Parcial (PDF e CSV)
    res_rel_pdf = client.get("/api/v1/lojas/2181/patrimonio/relatorios/pdf")
    assert res_rel_pdf.status_code == 200
    assert res_rel_pdf.headers["content-type"] == "application/pdf"
    assert res_rel_pdf.content.startswith(b"%PDF-")

    res_rel_parcial_csv = client.get(
        f"/api/v1/lojas/2181/patrimonio/relatorios/csv?local_id={sala_b_id}&incluir_sublocais=false"
    )
    assert res_rel_parcial_csv.status_code == 200
    csv_texto = res_rel_parcial_csv.content.decode("utf-8-sig")
    assert "CAD-0001" in csv_texto
    assert "CAD-0002" not in csv_texto

    # 9. Download de Modelo CSV e Importação em Lote
    res_modelo_csv = client.get("/api/v1/lojas/2181/patrimonio/importacao/modelo-csv")
    assert res_modelo_csv.status_code == 200
    assert "codigo_tombamento;modelo_nome" in res_modelo_csv.content.decode("utf-8-sig")

    csv_import = (
        "codigo_tombamento;modelo_nome;categoria;local_nome;estado_conservacao;status;responsavel_nome;valor_aquisicao\n"
        "CAD-0001;Cadeira Estofada Azul;Mobiliário;Salão de Banquetes;Bom;Ativo;Ir. Arquiteto;350.00\n"
        "MESA-0001;Mesa Diretora;Mobiliário;Templo Principal;Novo;Ativo;Ir. Secretário;1800.00\n"
        "MESA-0002;Mesa Diretora;Mobiliário;Templo Principal;Novo;Ativo;Ir. Secretário;1800.00\n"
    ).encode("utf-8")

    res_import = client.post(
        "/api/v1/lojas/2181/patrimonio/importacao/csv",
        files={"arquivo": ("importacao.csv", io.BytesIO(csv_import), "text/csv")},
    )
    assert res_import.status_code == 200
    dados_imp = res_import.json()
    assert dados_imp["total_linhas"] == 3
    assert dados_imp["importados"] == 2
    assert dados_imp["ignorados_duplicados"] == 1
    assert dados_imp["modelos_criados"] == 1


def test_rbac_restrito_vm_arquiteto_secretario():
    """Garante que apenas VM, Arquiteto e Secretário (além de SuperAdmin/Webmaster) acessem o módulo."""
    db = TestingSessionLocal()
    for cid, nome in [
        (CARGO_ID_VENERAVEL_MESTRE, "Venerável Mestre"),
        (CARGO_ID_SECRETARIO, "Secretário"),
        (CARGO_ID_TESOUREIRO, "Tesoureiro"),
        (CARGO_ID_ARQUITETO, "Arquiteto"),
    ]:
        db.add(Cargo(id=cid, nome=nome, tipo_cargo=TipoPapelEnum.LOJA, nivel=1))

    obreiro_arquiteto = Obreiro(
        id=10,
        nome_completo="Ir. Arquiteto",
        cim="1000001",
        cpf="11111111111",
        email="arquiteto@teste.lojas",
        hash_senha="hash_teste_apenas_unit",
    )
    obreiro_tesoureiro = Obreiro(
        id=11,
        nome_completo="Ir. Tesoureiro",
        cim="1000002",
        cpf="22222222222",
        email="tesoureiro@teste.lojas",
        hash_senha="hash_teste_apenas_unit",
    )
    db.add_all([obreiro_arquiteto, obreiro_tesoureiro])
    db.flush()

    hoje = date.today()
    db.add(
        Mandato(
            obreiro_id=10,
            loja_id=2181,
            cargo_id=CARGO_ID_ARQUITETO,
            data_inicio=hoje - timedelta(days=10),
            data_fim=hoje + timedelta(days=100),
        )
    )
    db.add(
        Mandato(
            obreiro_id=11,
            loja_id=2181,
            cargo_id=CARGO_ID_TESOUREIRO,
            data_inicio=hoje - timedelta(days=10),
            data_fim=hoje + timedelta(days=100),
        )
    )
    db.commit()

    def _mock_user(email: str, obreiro_obj: Obreiro):
        return lambda: (
            UsuarioEsigma(
                email=email,
                user_id=f"u-{obreiro_obj.id}",
                role="member",
                organizacao_id=2181,
                modulos_ativos=["lojas"],
                cim=obreiro_obj.cim,
                cpf=obreiro_obj.cpf,
            ),
            obreiro_obj,
        )

    # Tesoureiro (não autorizado no Patrimônio) -> 403 e permissao=False
    app.dependency_overrides[get_usuario_e_obreiro] = _mock_user("tesoureiro@teste.lojas", obreiro_tesoureiro)
    res_perm_negado = client.get("/api/v1/lojas/2181/patrimonio/permissao")
    assert res_perm_negado.status_code == 200
    assert res_perm_negado.json()["pode_acessar"] is False
    res_negado = client.get("/api/v1/lojas/2181/patrimonio/locais/arvore")
    assert res_negado.status_code == 403

    # Arquiteto (autorizado) -> 200 e permissao=True
    app.dependency_overrides[get_usuario_e_obreiro] = _mock_user("arquiteto@teste.lojas", obreiro_arquiteto)
    res_perm_ok = client.get("/api/v1/lojas/2181/patrimonio/permissao")
    assert res_perm_ok.status_code == 200
    assert res_perm_ok.json()["pode_acessar"] is True
    res_ok = client.get("/api/v1/lojas/2181/patrimonio/locais/arvore")
    assert res_ok.status_code == 200

    db.close()

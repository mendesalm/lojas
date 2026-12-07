# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""Serviço de relatórios (completo/parcial em PDF e CSV) e modelo CSV de importação."""
import csv
import io
from datetime import datetime
from typing import Iterable, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from models.patrimonio_models import PatBemPatrimonial


COLUNAS_IMPORTACAO_CSV = [
    "codigo_tombamento",
    "modelo_nome",
    "categoria",
    "local_nome",
    "estado_conservacao",
    "status",
    "responsavel_nome",
    "valor_aquisicao",
    "data_aquisicao",
    "numero_nota_fiscal",
    "observacoes",
]


def gerar_modelo_importacao_csv() -> bytes:
    """Gera o arquivo modelo .csv (UTF-8 BOM, separador ';') para importação em lote."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(COLUNAS_IMPORTACAO_CSV)
    writer.writerow([
        "CAD-0001",
        "Cadeira Estofada Azul",
        "Mobiliário",
        "Salão de Banquetes",
        "Novo",
        "Ativo",
        "Ir. Arquiteto",
        "350.00",
        "2026-01-15",
        "NF-12345",
        "Lote inicial",
    ])
    writer.writerow([
        "PROJ-0001",
        "Projetor Epson X49",
        "Eletrônicos",
        "Templo Principal",
        "Bom",
        "Ativo",
        "Ir. Secretário",
        "4200.00",
        "2025-11-10",
        "NF-9876",
        "Instalado no teto",
    ])
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def gerar_relatorio_patrimonio_csv(bens: Iterable[PatBemPatrimonial]) -> bytes:
    """Exporta relatório completo ou parcial dos bens em CSV (UTF-8 BOM)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow([
        "Tombamento",
        "Modelo",
        "Categoria",
        "Local Atual",
        "Estado de Conservação",
        "Status",
        "Responsável",
        "Valor Aquisição (R$)",
        "Data Aquisição",
        "Nota Fiscal",
        "Código QR",
    ])

    for b in bens:
        writer.writerow([
            b.codigo_tombamento,
            b.modelo.nome if b.modelo else "",
            b.modelo.categoria if b.modelo else "",
            b.local_atual.nome if b.local_atual else "Sem local",
            b.estado_conservacao.value if b.estado_conservacao else "",
            b.status.value if b.status else "",
            b.responsavel_nome or "",
            f"{b.valor_aquisicao:.2f}" if b.valor_aquisicao is not None else "",
            b.data_aquisicao.isoformat() if b.data_aquisicao else "",
            b.numero_nota_fiscal or "",
            b.codigo_qr,
        ])

    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def gerar_relatorio_patrimonio_pdf(
    nome_loja: str,
    titulo_relatorio: str,
    filtros_aplicados: str,
    bens: List[PatBemPatrimonial],
) -> bytes:
    """Gera relatório completo ou parcial de patrimônio em PDF (A4 Paisagem)."""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=landscape(A4))
    largura, altura = landscape(A4)

    margem_x = 12 * mm
    margem_inferior = 15 * mm

    total_itens = len(bens)
    valor_total = sum((b.valor_aquisicao or 0.0) for b in bens)
    em_manutencao = sum(1 for b in bens if b.status and b.status.value == "Em Manutenção")

    def desenhar_cabecalho(pagina: int):
        pdf.setFillColor(colors.HexColor("#1A233A"))
        pdf.rect(0, altura - 22 * mm, largura, 22 * mm, fill=1, stroke=0)
        pdf.setFillColor(colors.white)
        pdf.setFont("Helvetica-Bold", 13)
        pdf.drawString(margem_x, altura - 10 * mm, f"{nome_loja} — {titulo_relatorio}")
        pdf.setFont("Helvetica", 8.5)
        emitido_em = datetime.now().strftime("%d/%m/%Y %H:%M")
        pdf.drawString(
            margem_x,
            altura - 17 * mm,
            f"Filtros: {filtros_aplicados}  |  Emitido em: {emitido_em}  |  Página {pagina}",
        )

        # Barra de resumo
        pdf.setFillColor(colors.HexColor("#F4F6F9"))
        pdf.rect(margem_x, altura - 32 * mm, largura - 2 * margem_x, 8 * mm, fill=1, stroke=0)
        pdf.setFillColor(colors.black)
        pdf.setFont("Helvetica-Bold", 8.5)
        pdf.drawString(
            margem_x + 3 * mm,
            altura - 29.5 * mm,
            f"Total de Bens: {total_itens}   |   Em Manutenção: {em_manutencao}   |   Valor Total Estimado: R$ {valor_total:,.2f}",
        )

        # Cabeçalho da tabela
        y_tab = altura - 39 * mm
        pdf.setFillColor(colors.HexColor("#E2E8F0"))
        pdf.rect(margem_x, y_tab, largura - 2 * margem_x, 6.5 * mm, fill=1, stroke=0)
        pdf.setFillColor(colors.black)
        pdf.setFont("Helvetica-Bold", 8)
        colunas_x = [
            (margem_x + 2 * mm, "Tombamento"),
            (margem_x + 32 * mm, "Modelo / Item"),
            (margem_x + 98 * mm, "Categoria"),
            (margem_x + 132 * mm, "Local Atual"),
            (margem_x + 180 * mm, "Conservação"),
            (margem_x + 208 * mm, "Status"),
            (margem_x + 236 * mm, "Valor (R$)"),
        ]
        for cx, label in colunas_x:
            pdf.drawString(cx, y_tab + 2 * mm, label)
        return y_tab - 5.5 * mm

    pagina = 1
    y = desenhar_cabecalho(pagina)
    pdf.setFont("Helvetica", 7.8)

    if not bens:
        pdf.drawString(margem_x + 2 * mm, y, "Nenhum bem patrimonial encontrado para os filtros informados.")
    else:
        for idx, b in enumerate(bens):
            if y < margem_inferior:
                pdf.showPage()
                pagina += 1
                y = desenhar_cabecalho(pagina)
                pdf.setFont("Helvetica", 7.8)

            if idx % 2 == 1:
                pdf.setFillColor(colors.HexColor("#FAFAFA"))
                pdf.rect(margem_x, y - 1.5 * mm, largura - 2 * margem_x, 5.2 * mm, fill=1, stroke=0)

            pdf.setFillColor(colors.black)
            modelo_nome = (b.modelo.nome if b.modelo else "")[:36]
            categoria = (b.modelo.categoria if b.modelo else "")[:18]
            local_nome = (b.local_atual.nome if b.local_atual else "Sem local")[:25]
            conservacao = b.estado_conservacao.value if b.estado_conservacao else ""
            status = b.status.value if b.status else ""
            valor_str = f"{b.valor_aquisicao:,.2f}" if b.valor_aquisicao is not None else "-"

            pdf.drawString(margem_x + 2 * mm, y, str(b.codigo_tombamento)[:16])
            pdf.drawString(margem_x + 32 * mm, y, modelo_nome)
            pdf.drawString(margem_x + 98 * mm, y, categoria)
            pdf.drawString(margem_x + 132 * mm, y, local_nome)
            pdf.drawString(margem_x + 180 * mm, y, conservacao[:14])
            pdf.drawString(margem_x + 208 * mm, y, status[:15])
            pdf.drawString(margem_x + 236 * mm, y, valor_str)

            y -= 5.2 * mm

    pdf.save()
    return buffer.getvalue()

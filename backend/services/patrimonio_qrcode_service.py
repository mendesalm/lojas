# EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
"""Serviço de geração de QR Codes individuais e folhas de etiquetas em PDF."""
import io
from typing import Iterable, Optional

import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


def gerar_imagem_qr_bytes(conteudo: str, tamanho_box: int = 8) -> bytes:
    """Gera a imagem PNG em memória de um QR Code."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=tamanho_box,
        border=2,
    )
    qr.add_data(conteudo)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def gerar_pdf_etiquetas_qr(
    itens: Iterable[dict],
    nome_loja: str,
    url_base_qr: Optional[str] = None,
) -> bytes:
    """
    Gera um PDF A4 com etiquetas patrimoniais (grade 3x8 = 24 etiquetas por página).
    Cada item deve conter: `codigo_qr`, `codigo_tombamento`, `modelo_nome`.
    """
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    largura_pagina, altura_pagina = A4

    colunas = 3
    linhas = 8
    margem_x = 10 * mm
    margem_y = 12 * mm
    espaco_x = 4 * mm
    espaco_y = 3 * mm

    largura_etiqueta = (largura_pagina - 2 * margem_x - (colunas - 1) * espaco_x) / colunas
    altura_etiqueta = (altura_pagina - 2 * margem_y - (linhas - 1) * espaco_y) / linhas
    tamanho_qr = min(altura_etiqueta - 6 * mm, 24 * mm)

    nome_loja_curto = (nome_loja or "Patrimônio")[:28]

    for idx, item in enumerate(itens):
        pos_na_pagina = idx % (colunas * linhas)
        if idx > 0 and pos_na_pagina == 0:
            pdf.showPage()

        col = pos_na_pagina % colunas
        lin = pos_na_pagina // colunas

        x = margem_x + col * (largura_etiqueta + espaco_x)
        y = altura_pagina - margem_y - (lin + 1) * altura_etiqueta - lin * espaco_y

        # Borda discreta de corte
        pdf.setStrokeColorRGB(0.82, 0.82, 0.82)
        pdf.setLineWidth(0.5)
        pdf.roundRect(x, y, largura_etiqueta, altura_etiqueta, 2 * mm, stroke=1, fill=0)

        conteudo_qr = (
            f"{url_base_qr.rstrip('/')}/{item['codigo_qr']}"
            if url_base_qr
            else item["codigo_qr"]
        )
        qr_bytes = gerar_imagem_qr_bytes(conteudo_qr, tamanho_box=6)
        qr_reader = ImageReader(io.BytesIO(qr_bytes))

        qr_x = x + 2.5 * mm
        qr_y = y + (altura_etiqueta - tamanho_qr) / 2
        pdf.drawImage(qr_reader, qr_x, qr_y, width=tamanho_qr, height=tamanho_qr)

        texto_x = qr_x + tamanho_qr + 2.5 * mm
        largura_texto = x + largura_etiqueta - texto_x - 2 * mm

        # Nome da Loja
        pdf.setFillColorRGB(0.35, 0.35, 0.35)
        pdf.setFont("Helvetica", 6.5)
        pdf.drawString(texto_x, y + altura_etiqueta - 6 * mm, nome_loja_curto)

        # Tombamento em destaque
        pdf.setFillColorRGB(0, 0, 0)
        pdf.setFont("Helvetica-Bold", 9.5)
        tombamento = str(item["codigo_tombamento"])[:18]
        pdf.drawString(texto_x, y + altura_etiqueta - 12 * mm, tombamento)

        # Nome do modelo (até 2 linhas curtas)
        pdf.setFont("Helvetica", 7)
        modelo = str(item.get("modelo_nome") or "")
        linha1 = modelo[:22]
        linha2 = modelo[22:44] if len(modelo) > 22 else ""
        if largura_texto > 0:
            pdf.drawString(texto_x, y + altura_etiqueta - 18 * mm, linha1)
            if linha2:
                pdf.drawString(texto_x, y + altura_etiqueta - 22 * mm, linha2)

    pdf.save()
    return buffer.getvalue()

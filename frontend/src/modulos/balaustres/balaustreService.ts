// EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
import { clienteHttp } from '@/compartilhado/contextos/AuthContext';

export interface BalaustreDadosFormulario {
  numero_sessao?: string;
  classe_sessao?: string;
  hora_inicio?: string;
  dia_sessao?: string;
  veneravel?: string;
  primeiro_vigilante?: string;
  segundo_vigilante?: string;
  orador?: string;
  secretario?: string;
  tesoureiro?: string;
  chanceler?: string;
  data_sessao_anterior?: string;
  emendas_tipo: 'sem' | 'com';
  emendas_texto?: string;
  expediente_recebido?: string;
  expediente_expedido?: string;
  saco_proposta?: string;
  ordem_dia?: string;
  tempo_instrucao?: string;
  tronco_beneficencia?: string;
  palavra?: string;
  encerramento?: string;
  data_assinatura?: string;
}

export interface AssinaturaBalaustre {
  id: number;
  obreiro_id: number;
  obreiro_nome?: string;
  cargo_id: number;
  papel: string;
  ordem_etapa: number;
  acao: string;
  hash_conteudo: string;
  observacao?: string;
  assinado_em?: string;
}

export interface BalaustreResumo {
  id: number;
  loja_id: number;
  sessao_id: number;
  sessao_titulo?: string;
  sessao_data?: string;
  numero_ata?: number;
  status: 'RASCUNHO' | 'AGUARDANDO_ORADOR' | 'AGUARDANDO_VM' | 'EM_CORRECAO' | 'PUBLICADO';
  versao: number;
  documento_id?: number;
  criado_em?: string;
  publicado_em?: string;
}

export interface BalaustreDetalhe extends BalaustreResumo {
  dados_formulario: BalaustreDadosFormulario;
  hash_documento?: string;
  observacao_devolucao?: string;
  texto_renderizado?: string;
  assinaturas: AssinaturaBalaustre[];
}

export interface BalaustrePrePreenchimento {
  sessao_id: number;
  numero_ata?: number;
  dados_formulario: BalaustreDadosFormulario;
  nome_loja: string;
  numero_loja?: string;
  filiacao_formatada: string;
  endereco_templo: string;
  oriente: string;
}

export const balaustreService = {
  async listar(lojaId: number): Promise<BalaustreResumo[]> {
    const res = await clienteHttp.get(`/lojas/${lojaId}/balaustres`);
    return res.data;
  },

  async prePreencher(lojaId: number, sessaoId: number): Promise<BalaustrePrePreenchimento> {
    const res = await clienteHttp.get(`/lojas/${lojaId}/balaustres/sessoes/${sessaoId}/pre-preenchimento`);
    return res.data;
  },

  async detalhar(lojaId: number, balaustreId: number): Promise<BalaustreDetalhe> {
    const res = await clienteHttp.get(`/lojas/${lojaId}/balaustres/${balaustreId}`);
    return res.data;
  },

  async criar(lojaId: number, sessaoId: number, numeroAta: number | undefined, dados: BalaustreDadosFormulario): Promise<BalaustreDetalhe> {
    const res = await clienteHttp.post(`/lojas/${lojaId}/balaustres`, {
      sessao_id: sessaoId,
      numero_ata: numeroAta,
      dados_formulario: dados,
    });
    return res.data;
  },

  async atualizar(lojaId: number, balaustreId: number, numeroAta: number | undefined, dados: BalaustreDadosFormulario): Promise<BalaustreDetalhe> {
    const res = await clienteHttp.put(`/lojas/${lojaId}/balaustres/${balaustreId}`, {
      numero_ata: numeroAta,
      dados_formulario: dados,
    });
    return res.data;
  },

  async submeter(lojaId: number, balaustreId: number, observacao?: string): Promise<BalaustreDetalhe> {
    const res = await clienteHttp.post(`/lojas/${lojaId}/balaustres/${balaustreId}/submeter`, { observacao });
    return res.data;
  },

  async aprovarOrador(lojaId: number, balaustreId: number, observacao?: string): Promise<BalaustreDetalhe> {
    const res = await clienteHttp.post(`/lojas/${lojaId}/balaustres/${balaustreId}/aprovar-orador`, { observacao });
    return res.data;
  },

  async devolverOrador(lojaId: number, balaustreId: number, observacao: string): Promise<BalaustreDetalhe> {
    const res = await clienteHttp.post(`/lojas/${lojaId}/balaustres/${balaustreId}/devolver-orador`, { observacao });
    return res.data;
  },

  async aprovarVm(lojaId: number, balaustreId: number, observacao?: string): Promise<BalaustreDetalhe> {
    const res = await clienteHttp.post(`/lojas/${lojaId}/balaustres/${balaustreId}/aprovar-vm`, { observacao });
    return res.data;
  },

  async devolverVm(lojaId: number, balaustreId: number, observacao: string): Promise<BalaustreDetalhe> {
    const res = await clienteHttp.post(`/lojas/${lojaId}/balaustres/${balaustreId}/devolver-vm`, { observacao });
    return res.data;
  },

  async baixarArquivo(lojaId: number, balaustreId: number, formato: 'pdf' | 'docx'): Promise<void> {
    const res = await clienteHttp.get(`/lojas/${lojaId}/balaustres/${balaustreId}/arquivo?formato=${formato}`, {
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `balaustre_${balaustreId}.${formato}`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};

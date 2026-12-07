// EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
import { clienteHttp } from '@/compartilhado/contextos/AuthContext';

export type EstadoConservacao = 'Novo' | 'Bom' | 'Regular' | 'Avariado' | 'Inservível';
export type StatusBem = 'Ativo' | 'Em Manutenção' | 'Baixado';

export interface LocalArvoreNode {
  id: number;
  pai_id: number | null;
  nome: string;
  tipo: string;
  total_bens_diretos: number;
  total_bens_acumulado: number;
  sublocais: LocalArvoreNode[];
}

export interface ModeloBem {
  id: number;
  loja_id: number;
  nome: string;
  categoria: string;
  fabricante_modelo?: string | null;
  descricao?: string | null;
  foto_referencia_caminho?: string | null;
  valor_referencia?: number | null;
  ativo: boolean;
}

export interface GrupoModeloResumo {
  modelo_id: number;
  modelo_nome: string;
  categoria: string;
  possui_foto: boolean;
  quantidade_total: number;
  quantidade_ativos: number;
  quantidade_manutencao: number;
  tombamento_exemplo_inicial: string;
  tombamento_exemplo_final: string;
}

export interface BemResumo {
  id: number;
  modelo_id: number;
  local_atual_id: number | null;
  codigo_tombamento: string;
  codigo_qr: string;
  responsavel_nome?: string | null;
  estado_conservacao: EstadoConservacao;
  status: StatusBem;
}

export interface MovimentacaoBem {
  id: number;
  local_origem_id?: number | null;
  local_destino_id?: number | null;
  responsavel_anterior_nome?: string | null;
  responsavel_novo_nome?: string | null;
  motivo?: string | null;
  observacao?: string | null;
  criado_em?: string | null;
}

export interface BemDetalhe extends BemResumo {
  loja_id: number;
  modelo_nome: string;
  modelo_categoria: string;
  foto_efetiva_disponivel: boolean;
  local_atual_nome?: string | null;
  data_aquisicao?: string | null;
  valor_aquisicao?: number | null;
  numero_nota_fiscal?: string | null;
  observacoes?: string | null;
  movimentacoes: MovimentacaoBem[];
}

export interface InventarioResumo {
  id: number;
  loja_id: number;
  local_id?: number | null;
  titulo: string;
  status: string;
  total_itens: number;
  total_conferidos: number;
  total_divergencias: number;
}

export interface ImportacaoCsvResponse {
  total_linhas: number;
  importados: number;
  ignorados_duplicados: number;
  modelos_criados: number;
  locais_criados: number;
  erros: Array<{ linha: number; motivo: string }>;
}

export interface FiltrosRelatorio {
  local_id?: number | null;
  incluir_sublocais?: boolean;
  status?: StatusBem | '';
  estado_conservacao?: EstadoConservacao | '';
  categoria?: string;
}

export interface CadastroLotePayload {
  modelo_id: number;
  local_atual_id?: number | null;
  quantidade: number;
  prefixo_tombamento: string;
  numero_inicial: number;
  digitos_sequencia: number;
  responsavel_nome?: string;
  estado_conservacao: EstadoConservacao;
  valor_aquisicao?: number;
  numero_nota_fiscal?: string;
}

export const patrimonioService = {
  async verificarPermissao(lojaId: number): Promise<boolean> {
    try {
      const res = await clienteHttp.get(`/lojas/${lojaId}/patrimonio/permissao`);
      return Boolean(res.data?.pode_acessar);
    } catch {
      return false;
    }
  },

  async listarArvoreLocais(lojaId: number): Promise<LocalArvoreNode[]> {
    const res = await clienteHttp.get(`/lojas/${lojaId}/patrimonio/locais/arvore`);
    return res.data;
  },

  async criarLocal(lojaId: number, dados: { nome: string; tipo: string; pai_id?: number | null }) {
    const res = await clienteHttp.post(`/lojas/${lojaId}/patrimonio/locais`, dados);
    return res.data;
  },

  async listarModelos(lojaId: number): Promise<ModeloBem[]> {
    const res = await clienteHttp.get(`/lojas/${lojaId}/patrimonio/modelos`);
    return res.data;
  },

  async criarModelo(
    lojaId: number,
    dados: { nome: string; categoria: string; fabricante_modelo?: string; valor_referencia?: number }
  ): Promise<ModeloBem> {
    const res = await clienteHttp.post(`/lojas/${lojaId}/patrimonio/modelos`, dados);
    return res.data;
  },

  async enviarFotoModelo(lojaId: number, modeloId: number, arquivo: File): Promise<ModeloBem> {
    const formData = new FormData();
    formData.append('arquivo', arquivo);
    const res = await clienteHttp.post(`/lojas/${lojaId}/patrimonio/modelos/${modeloId}/foto`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
  },

  async obterFotoModeloBlobUrl(lojaId: number, modeloId: number): Promise<string | null> {
    try {
      const res = await clienteHttp.get(`/lojas/${lojaId}/patrimonio/modelos/${modeloId}/foto`, {
        responseType: 'blob',
      });
      return URL.createObjectURL(res.data);
    } catch {
      return null;
    }
  },

  async cadastrarEmLote(lojaId: number, payload: CadastroLotePayload) {
    const res = await clienteHttp.post(`/lojas/${lojaId}/patrimonio/bens/lote`, payload);
    return res.data;
  },

  async obterResumoCascata(lojaId: number, localId?: number | null): Promise<GrupoModeloResumo[]> {
    const params = localId ? { local_id: localId } : {};
    const res = await clienteHttp.get(`/lojas/${lojaId}/patrimonio/cascata/resumo`, { params });
    return res.data;
  },

  async listarUnidadesModelo(
    lojaId: number,
    modeloId: number,
    localId?: number | null
  ): Promise<BemResumo[]> {
    const params: Record<string, number> = { modelo_id: modeloId };
    if (localId) params.local_id = localId;
    const res = await clienteHttp.get(`/lojas/${lojaId}/patrimonio/cascata/unidades`, { params });
    return res.data;
  },

  async obterBemPorId(lojaId: number, bemId: number): Promise<BemDetalhe> {
    const res = await clienteHttp.get(`/lojas/${lojaId}/patrimonio/bens/${bemId}`);
    return res.data;
  },

  async obterBemPorQr(lojaId: number, codigoQr: string): Promise<BemDetalhe> {
    const codigoLimpo = codigoQr.includes('/') ? codigoQr.split('/').pop() || codigoQr : codigoQr;
    const res = await clienteHttp.get(`/lojas/${lojaId}/patrimonio/qr/${encodeURIComponent(codigoLimpo)}`);
    return res.data;
  },

  async movimentarBem(
    lojaId: number,
    bemId: number,
    dados: {
      local_destino_id?: number | null;
      responsavel_nome?: string;
      estado_conservacao?: EstadoConservacao;
      status?: StatusBem;
      motivo: string;
    }
  ): Promise<BemDetalhe> {
    const res = await clienteHttp.post(`/lojas/${lojaId}/patrimonio/bens/${bemId}/movimentar`, dados);
    return res.data;
  },

  async baixarEtiquetasPdf(lojaId: number, bemIds: number[]): Promise<void> {
    const res = await clienteHttp.post(
      `/lojas/${lojaId}/patrimonio/etiquetas/pdf`,
      { bem_ids: bemIds },
      { responseType: 'blob' }
    );
    const url = URL.createObjectURL(res.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = `etiquetas_patrimonio_loja_${lojaId}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },

  async criarInventario(lojaId: number, titulo: string, localId?: number | null): Promise<InventarioResumo> {
    const res = await clienteHttp.post(`/lojas/${lojaId}/patrimonio/inventarios`, {
      titulo,
      local_id: localId || null,
    });
    return res.data;
  },

  async sincronizarInventario(
    lojaId: number,
    inventarioId: number,
    conferencias: Array<{ codigo_qr: string; local_encontrado_id?: number | null }>
  ): Promise<InventarioResumo> {
    const res = await clienteHttp.post(`/lojas/${lojaId}/patrimonio/inventarios/${inventarioId}/sincronizar`, {
      conferencias,
    });
    return res.data;
  },

  async baixarRelatorio(
    lojaId: number,
    formato: 'pdf' | 'csv',
    filtros: FiltrosRelatorio = {}
  ): Promise<void> {
    const params: Record<string, string | number | boolean> = {};
    if (filtros.local_id) params.local_id = filtros.local_id;
    if (filtros.incluir_sublocais !== undefined) params.incluir_sublocais = filtros.incluir_sublocais;
    if (filtros.status) params.status = filtros.status;
    if (filtros.estado_conservacao) params.estado_conservacao = filtros.estado_conservacao;
    if (filtros.categoria?.trim()) params.categoria = filtros.categoria.trim();

    const res = await clienteHttp.get(`/lojas/${lojaId}/patrimonio/relatorios/${formato}`, {
      params,
      responseType: 'blob',
    });
    const url = URL.createObjectURL(res.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = `relatorio_patrimonio_loja_${lojaId}.${formato}`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },

  async baixarModeloCsv(lojaId: number): Promise<void> {
    const res = await clienteHttp.get(`/lojas/${lojaId}/patrimonio/importacao/modelo-csv`, {
      responseType: 'blob',
    });
    const url = URL.createObjectURL(res.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'modelo_importacao_patrimonio.csv';
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },

  async importarCsv(lojaId: number, arquivo: File): Promise<ImportacaoCsvResponse> {
    const formData = new FormData();
    formData.append('arquivo', arquivo);
    const res = await clienteHttp.post(`/lojas/${lojaId}/patrimonio/importacao/csv`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
  },
};

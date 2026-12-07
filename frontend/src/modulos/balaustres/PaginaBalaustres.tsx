// EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
import React, { useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  FormControl,
  Grid,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Step,
  StepLabel,
  Stepper,
  TextField,
  Typography,
} from '@mui/material';
import DescriptionIcon from '@mui/icons-material/Description';
import DownloadIcon from '@mui/icons-material/Download';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import UndoIcon from '@mui/icons-material/Undo';
import SendIcon from '@mui/icons-material/Send';
import SaveIcon from '@mui/icons-material/Save';
import { useSnackbar } from 'notistack';
import { clienteHttp, useAuth } from '@/compartilhado/contextos/AuthContext';
import {
  balaustreService,
  type BalaustreDadosFormulario,
  type BalaustreDetalhe,
  type BalaustreResumo,
} from './balaustreService';

interface SessaoItem {
  id: number;
  titulo: string;
  numero_sessao?: number;
  data_sessao: string;
  status: string;
}

const STATUS_COR: Record<string, 'default' | 'warning' | 'info' | 'error' | 'success'> = {
  RASCUNHO: 'default',
  AGUARDANDO_ORADOR: 'warning',
  AGUARDANDO_VM: 'info',
  EM_CORRECAO: 'error',
  PUBLICADO: 'success',
};

const STATUS_ROTULO: Record<string, string> = {
  RASCUNHO: 'Rascunho',
  AGUARDANDO_ORADOR: 'Aguardando Orador',
  AGUARDANDO_VM: 'Aguardando Venerável Mestre',
  EM_CORRECAO: 'Devolvido para Correção',
  PUBLICADO: 'Publicado Oficialmente',
};

export const PaginaBalaustres: React.FC = () => {
  const { lojaAtivaId } = useAuth();
  const { enqueueSnackbar } = useSnackbar();

  const [lista, setLista] = useState<BalaustreResumo[]>([]);
  const [sessoes, setSessoes] = useState<SessaoItem[]>([]);
  const [selecionado, setSelecionado] = useState<BalaustreDetalhe | null>(null);
  const [sessaoNovaId, setSessaoNovaId] = useState<number | ''>('');
  const [form, setForm] = useState<BalaustreDadosFormulario>({ emendas_tipo: 'sem' });
  const [carregando, setCarregando] = useState(false);

  const [modalDevolucao, setModalDevolucao] = useState<'orador' | 'vm' | null>(null);
  const [motivoDevolucao, setMotivoDevolucao] = useState('');

  const carregarTudo = async () => {
    if (!lojaAtivaId) return;
    setCarregando(true);
    try {
      const [balRes, sesRes] = await Promise.all([
        balaustreService.listar(Number(lojaAtivaId)),
        clienteHttp.get(`/lojas/${lojaAtivaId}/sessoes`),
      ]);
      setLista(balRes);
      setSessoes(sesRes.data || []);
    } catch (err) {
      console.error(err);
      enqueueSnackbar('Erro ao carregar balaústres e sessões.', { variant: 'error' });
    } finally {
      setCarregando(false);
    }
  };

  useEffect(() => {
    carregarTudo();
  }, [lojaAtivaId]);

  const abrirBalaustre = async (id: number) => {
    if (!lojaAtivaId) return;
    try {
      const det = await balaustreService.detalhar(Number(lojaAtivaId), id);
      setSelecionado(det);
      setForm(det.dados_formulario);
      setSessaoNovaId('');
    } catch {
      enqueueSnackbar('Não foi possível abrir o balaústre.', { variant: 'error' });
    }
  };

  const iniciarDeSessao = async (sessaoId: number) => {
    if (!lojaAtivaId) return;
    const jaExiste = lista.find((b) => b.sessao_id === sessaoId);
    if (jaExiste) {
      await abrirBalaustre(jaExiste.id);
      return;
    }
    try {
      const pre = await balaustreService.prePreencher(Number(lojaAtivaId), sessaoId);
      setSelecionado(null);
      setSessaoNovaId(sessaoId);
      setForm(pre.dados_formulario);
      enqueueSnackbar('Dados da sessão carregados automaticamente.', { variant: 'info' });
    } catch {
      enqueueSnackbar('Erro ao pré-preencher dados da sessão.', { variant: 'error' });
    }
  };

  const salvarRascunho = async () => {
    if (!lojaAtivaId) return;
    try {
      let salvo: BalaustreDetalhe;
      if (selecionado) {
        salvo = await balaustreService.atualizar(Number(lojaAtivaId), selecionado.id, selecionado.numero_ata, form);
      } else if (sessaoNovaId) {
        salvo = await balaustreService.criar(Number(lojaAtivaId), Number(sessaoNovaId), undefined, form);
        setSessaoNovaId('');
      } else {
        return;
      }
      setSelecionado(salvo);
      enqueueSnackbar('Balaústre salvo e documento gerado com sucesso!', { variant: 'success' });
      await carregarTudo();
    } catch (err: any) {
      enqueueSnackbar(err?.response?.data?.detail || 'Erro ao salvar balaústre.', { variant: 'error' });
    }
  };

  const executarAcao = async (acao: 'submeter' | 'aprovar_orador' | 'aprovar_vm') => {
    if (!lojaAtivaId || !selecionado) return;
    try {
      let atualizado: BalaustreDetalhe;
      if (acao === 'submeter') atualizado = await balaustreService.submeter(Number(lojaAtivaId), selecionado.id);
      else if (acao === 'aprovar_orador') atualizado = await balaustreService.aprovarOrador(Number(lojaAtivaId), selecionado.id);
      else atualizado = await balaustreService.aprovarVm(Number(lojaAtivaId), selecionado.id);

      setSelecionado(atualizado);
      setForm(atualizado.dados_formulario);
      enqueueSnackbar('Etapa registrada com sucesso!', { variant: 'success' });
      await carregarTudo();
    } catch (err: any) {
      enqueueSnackbar(err?.response?.data?.detail || 'Sem permissão ou erro na etapa.', { variant: 'error' });
    }
  };

  const confirmarDevolucao = async () => {
    if (!lojaAtivaId || !selecionado || !modalDevolucao) return;
    try {
      const atualizado =
        modalDevolucao === 'orador'
          ? await balaustreService.devolverOrador(Number(lojaAtivaId), selecionado.id, motivoDevolucao)
          : await balaustreService.devolverVm(Number(lojaAtivaId), selecionado.id, motivoDevolucao);
      setSelecionado(atualizado);
      setForm(atualizado.dados_formulario);
      setModalDevolucao(null);
      setMotivoDevolucao('');
      enqueueSnackbar('Balaústre devolvido para correção.', { variant: 'warning' });
      await carregarTudo();
    } catch (err: any) {
      enqueueSnackbar(err?.response?.data?.detail || 'Erro ao devolver balaústre.', { variant: 'error' });
    }
  };

  const editavel = !selecionado || selecionado.status === 'RASCUNHO' || selecionado.status === 'EM_CORRECAO';
  const etapaAtiva =
    !selecionado || selecionado.status === 'RASCUNHO' || selecionado.status === 'EM_CORRECAO'
      ? 0
      : selecionado.status === 'AGUARDANDO_ORADOR'
      ? 1
      : selecionado.status === 'AGUARDANDO_VM'
      ? 2
      : 3;

  return (
    <Box sx={{ p: { xs: 2, md: 3 } }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3, flexWrap: 'wrap', gap: 2 }}>
        <Box>
          <Typography variant="h4" color="primary" sx={{ fontWeight: 700 }}>
            Balaústres (Atas de Sessão)
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Confecção determinística a partir do modelo oficial, com aprovação digital Secretário → Orador → Venerável Mestre.
          </Typography>
        </Box>

        <FormControl size="small" sx={{ minWidth: 280 }}>
          <InputLabel>Iniciar ata de uma Sessão</InputLabel>
          <Select
            label="Iniciar ata de uma Sessão"
            value={sessaoNovaId}
            onChange={(e) => iniciarDeSessao(Number(e.target.value))}
          >
            {sessoes.map((s) => (
              <MenuItem key={s.id} value={s.id}>
                {s.data_sessao} — {s.titulo}
              </MenuItem>
            ))}
          </Select>
        </FormControl>
      </Box>

      <Grid container spacing={3}>
        {/* Coluna Esquerda: Lista de Balaústres */}
        <Grid size={{ xs: 12, md: 4 }}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Atas Registradas
              </Typography>
              {lista.length === 0 && !carregando && (
                <Typography variant="body2" color="text.secondary">
                  Nenhum balaústre confeccionado ainda. Selecione uma sessão acima para começar.
                </Typography>
              )}
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5, mt: 1 }}>
                {lista.map((item) => (
                  <Paper
                    key={item.id}
                    variant="outlined"
                    onClick={() => abrirBalaustre(item.id)}
                    sx={{
                      p: 1.5,
                      cursor: 'pointer',
                      borderColor: selecionado?.id === item.id ? 'primary.main' : 'divider',
                      '&:hover': { bgcolor: 'action.hover' },
                    }}
                  >
                    <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 0.5 }}>
                      <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                        Ata {item.numero_ata ? `nº ${item.numero_ata}` : `#${item.id}`}
                      </Typography>
                      <Chip
                        size="small"
                        label={STATUS_ROTULO[item.status] || item.status}
                        color={STATUS_COR[item.status] || 'default'}
                      />
                    </Box>
                    <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
                      {item.sessao_data} — {item.sessao_titulo}
                    </Typography>
                  </Paper>
                ))}
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Coluna Direita: Editor + Fluxo + Pré-visualização */}
        <Grid size={{ xs: 12, md: 8 }}>
          {!selecionado && !sessaoNovaId ? (
            <Paper sx={{ p: 4, textAlign: 'center' }}>
              <DescriptionIcon sx={{ fontSize: 48, color: 'text.secondary', mb: 1 }} />
              <Typography variant="h6">Selecione uma ata ao lado ou inicie a partir de uma Sessão</Typography>
            </Paper>
          ) : (
            <Card>
              <CardContent>
                {/* Stepper de Aprovação */}
                <Stepper activeStep={etapaAtiva} sx={{ mb: 3 }}>
                  <Step><StepLabel>Secretário</StepLabel></Step>
                  <Step><StepLabel>Orador</StepLabel></Step>
                  <Step><StepLabel>Venerável Mestre</StepLabel></Step>
                </Stepper>

                {selecionado?.observacao_devolucao && (
                  <Alert severity="warning" sx={{ mb: 2 }}>
                    <strong>Devolvido para correção:</strong> {selecionado.observacao_devolucao}
                  </Alert>
                )}

                <Grid container spacing={2}>
                  <Grid size={{ xs: 12, sm: 4 }}>
                    <TextField fullWidth size="small" label="Nº Sessão (ex: 145ª)" disabled={!editavel}
                      value={form.numero_sessao || ''} onChange={(e) => setForm({ ...form, numero_sessao: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 4 }}>
                    <TextField fullWidth size="small" label="Classe da Sessão" disabled={!editavel}
                      value={form.classe_sessao || ''} onChange={(e) => setForm({ ...form, classe_sessao: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 6, sm: 2 }}>
                    <TextField fullWidth size="small" label="Início" disabled={!editavel}
                      value={form.hora_inicio || ''} onChange={(e) => setForm({ ...form, hora_inicio: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 6, sm: 2 }}>
                    <TextField fullWidth size="small" label="Encerramento" disabled={!editavel}
                      value={form.encerramento || ''} onChange={(e) => setForm({ ...form, encerramento: e.target.value })} />
                  </Grid>

                  <Grid size={{ xs: 12, sm: 4 }}>
                    <TextField fullWidth size="small" label="Data da Sessão" disabled={!editavel}
                      value={form.dia_sessao || ''} onChange={(e) => setForm({ ...form, dia_sessao: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 4 }}>
                    <TextField fullWidth size="small" label="Data Sessão Anterior" disabled={!editavel}
                      value={form.data_sessao_anterior || ''} onChange={(e) => setForm({ ...form, data_sessao_anterior: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 4 }}>
                    <FormControl fullWidth size="small" disabled={!editavel}>
                      <InputLabel>Emendas no Balaústre Anterior</InputLabel>
                      <Select label="Emendas no Balaústre Anterior" value={form.emendas_tipo}
                        onChange={(e) => setForm({ ...form, emendas_tipo: e.target.value as 'sem' | 'com' })}>
                        <MenuItem value="sem">Sem emendas</MenuItem>
                        <MenuItem value="com">Com emendas</MenuItem>
                      </Select>
                    </FormControl>
                  </Grid>

                  {form.emendas_tipo === 'com' && (
                    <Grid size={{ xs: 12 }}>
                      <TextField fullWidth size="small" multiline rows={2} label="Descrição das Emendas" disabled={!editavel}
                        value={form.emendas_texto || ''} onChange={(e) => setForm({ ...form, emendas_texto: e.target.value })} />
                    </Grid>
                  )}

                  {/* Luzes e Dignidades */}
                  <Grid size={{ xs: 12, sm: 4 }}>
                    <TextField fullWidth size="small" label="Venerável Mestre" disabled={!editavel}
                      value={form.veneravel || ''} onChange={(e) => setForm({ ...form, veneravel: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 4 }}>
                    <TextField fullWidth size="small" label="1º Vigilante" disabled={!editavel}
                      value={form.primeiro_vigilante || ''} onChange={(e) => setForm({ ...form, primeiro_vigilante: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 4 }}>
                    <TextField fullWidth size="small" label="2º Vigilante" disabled={!editavel}
                      value={form.segundo_vigilante || ''} onChange={(e) => setForm({ ...form, segundo_vigilante: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 3 }}>
                    <TextField fullWidth size="small" label="Orador" disabled={!editavel}
                      value={form.orador || ''} onChange={(e) => setForm({ ...form, orador: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 3 }}>
                    <TextField fullWidth size="small" label="Secretário" disabled={!editavel}
                      value={form.secretario || ''} onChange={(e) => setForm({ ...form, secretario: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 3 }}>
                    <TextField fullWidth size="small" label="Tesoureiro" disabled={!editavel}
                      value={form.tesoureiro || ''} onChange={(e) => setForm({ ...form, tesoureiro: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 3 }}>
                    <TextField fullWidth size="small" label="Chanceler" disabled={!editavel}
                      value={form.chanceler || ''} onChange={(e) => setForm({ ...form, chanceler: e.target.value })} />
                  </Grid>

                  {/* Campos Narrativos */}
                  <Grid size={{ xs: 12, sm: 6 }}>
                    <TextField fullWidth size="small" multiline rows={2} label="Expediente Recebido" disabled={!editavel}
                      value={form.expediente_recebido || ''} onChange={(e) => setForm({ ...form, expediente_recebido: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 6 }}>
                    <TextField fullWidth size="small" multiline rows={2} label="Expediente Expedido" disabled={!editavel}
                      value={form.expediente_expedido || ''} onChange={(e) => setForm({ ...form, expediente_expedido: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12 }}>
                    <TextField fullWidth size="small" multiline rows={2} label="Saco de Propostas e Informações" disabled={!editavel}
                      value={form.saco_proposta || ''} onChange={(e) => setForm({ ...form, saco_proposta: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12 }}>
                    <TextField fullWidth size="small" multiline rows={2} label="Ordem do Dia" disabled={!editavel}
                      value={form.ordem_dia || ''} onChange={(e) => setForm({ ...form, ordem_dia: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 8 }}>
                    <TextField fullWidth size="small" label="Tempo de Instrução" disabled={!editavel}
                      value={form.tempo_instrucao || ''} onChange={(e) => setForm({ ...form, tempo_instrucao: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 4 }}>
                    <TextField fullWidth size="small" label="Tronco de Beneficência" disabled={!editavel}
                      value={form.tronco_beneficencia || ''} onChange={(e) => setForm({ ...form, tronco_beneficencia: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 8 }}>
                    <TextField fullWidth size="small" multiline rows={2} label="Palavra a Bem Geral da Ordem" disabled={!editavel}
                      value={form.palavra || ''} onChange={(e) => setForm({ ...form, palavra: e.target.value })} />
                  </Grid>
                  <Grid size={{ xs: 12, sm: 4 }}>
                    <TextField fullWidth size="small" label="Data da Assinatura" disabled={!editavel}
                      value={form.data_assinatura || ''} onChange={(e) => setForm({ ...form, data_assinatura: e.target.value })} />
                  </Grid>
                </Grid>

                {/* Barra de Ações */}
                <Divider sx={{ my: 2.5 }} />
                <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1.5, justifyContent: 'space-between' }}>
                  <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                    {editavel && (
                      <Button variant="contained" startIcon={<SaveIcon />} onClick={salvarRascunho}>
                        Salvar e Gerar Prévia
                      </Button>
                    )}
                    {selecionado && (selecionado.status === 'RASCUNHO' || selecionado.status === 'EM_CORRECAO') && (
                      <Button variant="outlined" color="warning" startIcon={<SendIcon />} onClick={() => executarAcao('submeter')}>
                        Assinar e Enviar ao Orador
                      </Button>
                    )}
                    {selecionado?.status === 'AGUARDANDO_ORADOR' && (
                      <>
                        <Button variant="contained" color="success" startIcon={<CheckCircleIcon />} onClick={() => executarAcao('aprovar_orador')}>
                          Aprovar (Orador)
                        </Button>
                        <Button variant="outlined" color="error" startIcon={<UndoIcon />} onClick={() => setModalDevolucao('orador')}>
                          Devolver p/ Correção
                        </Button>
                      </>
                    )}
                    {selecionado?.status === 'AGUARDANDO_VM' && (
                      <>
                        <Button variant="contained" color="success" startIcon={<CheckCircleIcon />} onClick={() => executarAcao('aprovar_vm')}>
                          Homologar e Publicar (VM)
                        </Button>
                        <Button variant="outlined" color="error" startIcon={<UndoIcon />} onClick={() => setModalDevolucao('vm')}>
                          Devolver p/ Correção
                        </Button>
                      </>
                    )}
                  </Box>

                  {selecionado && (
                    <Box sx={{ display: 'flex', gap: 1 }}>
                      <Button size="small" variant="outlined" startIcon={<DownloadIcon />}
                        onClick={() => balaustreService.baixarArquivo(Number(lojaAtivaId), selecionado.id, 'pdf')}>
                        PDF
                      </Button>
                      <Button size="small" variant="outlined" startIcon={<DownloadIcon />}
                        onClick={() => balaustreService.baixarArquivo(Number(lojaAtivaId), selecionado.id, 'docx')}>
                        DOCX
                      </Button>
                    </Box>
                  )}
                </Box>

                {/* Pré-visualização do texto renderizado */}
                {selecionado?.texto_renderizado && (
                  <Box sx={{ mt: 3 }}>
                    <Typography variant="subtitle2" gutterBottom>
                      Pré-visualização do Texto Gerado
                    </Typography>
                    <Paper variant="outlined" sx={{ p: 2, whiteSpace: 'pre-wrap', fontFamily: 'serif', fontSize: '0.9rem' }}>
                      {selecionado.texto_renderizado}
                    </Paper>
                  </Box>
                )}
              </CardContent>
            </Card>
          )}
        </Grid>
      </Grid>

      <Dialog open={Boolean(modalDevolucao)} onClose={() => setModalDevolucao(null)} maxWidth="sm" fullWidth>
        <DialogTitle>Devolver Balaústre para Correção</DialogTitle>
        <DialogContent>
          <TextField
            autoFocus
            margin="dense"
            label="Motivo / Ajustes solicitados"
            fullWidth
            multiline
            rows={3}
            value={motivoDevolucao}
            onChange={(e) => setMotivoDevolucao(e.target.value)}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setModalDevolucao(null)}>Cancelar</Button>
          <Button variant="contained" color="error" disabled={!motivoDevolucao.trim()} onClick={confirmarDevolucao}>
            Confirmar Devolução
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

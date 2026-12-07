// EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Box,
  Typography,
  Button,
  Stack,
  Card,
  CardContent,
  Chip,
  Grid,
  List,
  ListItemButton,
  ListItemText,
  Collapse,
  Checkbox,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  MenuItem,
  CircularProgress,
  Alert,
  Divider,
} from '@mui/material';
import {
  Add as AddIcon,
  QrCodeScanner as QrCodeScannerIcon,
  Print as PrintIcon,
  ExpandLess,
  ExpandMore,
  Folder as FolderIcon,
  Inventory2 as InventoryIcon,
  Assessment as AssessmentIcon,
  UploadFile as UploadFileIcon,
} from '@mui/icons-material';
import { useSnackbar } from 'notistack';
import { useAuth } from '@/compartilhado/contextos/AuthContext';
import {
  patrimonioService,
  type LocalArvoreNode,
  type ModeloBem,
  type GrupoModeloResumo,
  type BemResumo,
} from './patrimonioService';
import { ModalCadastroLote, achatarArvoreLocais } from './ModalCadastroLote';
import { DrawerDetalheBem } from './DrawerDetalheBem';
import { ModalLeitorQrMobile } from './ModalLeitorQrMobile';
import { ModalRelatorios, ModalImportarCsv } from './ModalRelatoriosImportacao';

export const PaginaPatrimonio: React.FC = () => {
  const { lojaAtivaId } = useAuth();
  const { enqueueSnackbar } = useSnackbar();

  const [arvoreLocais, setArvoreLocais] = useState<LocalArvoreNode[]>([]);
  const [modelos, setModelos] = useState<ModeloBem[]>([]);
  const [gruposResumo, setGruposResumo] = useState<GrupoModeloResumo[]>([]);
  const [localSelecionadoId, setLocalSelecionadoId] = useState<number | null>(null);
  const [carregando, setCarregando] = useState(false);

  // Expansão sob demanda (Nível 2 -> Nível 3)
  const [modeloExpandidoId, setModeloExpandidoId] = useState<number | null>(null);
  const [unidadesPorModelo, setUnidadesPorModelo] = useState<Record<number, BemResumo[]>>({});
  const [idsSelecionados, setIdsSelecionados] = useState<number[]>([]);

  // Modais e Drawers
  const [acessoNegado, setAcessoNegado] = useState(false);
  const [modalLoteAberto, setModalLoteAberto] = useState(false);
  const [modalQrAberto, setModalQrAberto] = useState(false);
  const [modalRelatoriosAberto, setModalRelatoriosAberto] = useState(false);
  const [modalImportarCsvAberto, setModalImportarCsvAberto] = useState(false);
  const [bemDetalheId, setBemDetalheId] = useState<number | null>(null);
  const [modalLocalAberto, setModalLocalAberto] = useState(false);
  const [novoLocalNome, setNovoLocalNome] = useState('');
  const [novoLocalTipo, setNovoLocalTipo] = useState('Sala');
  const [novoLocalPaiId, setNovoLocalPaiId] = useState<number | ''>('');

  const locaisPlanos = useMemo(() => achatarArvoreLocais(arvoreLocais), [arvoreLocais]);

  const lojaIdNum = lojaAtivaId ? Number(lojaAtivaId) : 0;

  const carregarDados = useCallback(async () => {
    if (!lojaIdNum) return;
    try {
      setCarregando(true);
      setAcessoNegado(false);
      const [arvore, listaModelos, resumo] = await Promise.all([
        patrimonioService.listarArvoreLocais(lojaIdNum),
        patrimonioService.listarModelos(lojaIdNum),
        patrimonioService.obterResumoCascata(lojaIdNum, localSelecionadoId),
      ]);
      setArvoreLocais(arvore);
      setModelos(listaModelos);
      setGruposResumo(resumo);
      setUnidadesPorModelo({});
      setModeloExpandidoId(null);
    } catch (err: any) {
      if (err?.response?.status === 403) {
        setAcessoNegado(true);
      } else {
        enqueueSnackbar('Erro ao carregar dados de patrimônio.', { variant: 'error' });
      }
    } finally {
      setCarregando(false);
    }
  }, [lojaIdNum, localSelecionadoId, enqueueSnackbar]);

  useEffect(() => {
    carregarDados();
  }, [carregarDados]);

  const handleToggleModelo = async (modeloId: number) => {
    if (!lojaIdNum) return;
    if (modeloExpandidoId === modeloId) {
      setModeloExpandidoId(null);
      return;
    }
    setModeloExpandidoId(modeloId);
    if (!unidadesPorModelo[modeloId]) {
      try {
        const unidades = await patrimonioService.listarUnidadesModelo(
          lojaIdNum,
          modeloId,
          localSelecionadoId
        );
        setUnidadesPorModelo((prev) => ({ ...prev, [modeloId]: unidades }));
      } catch {
        enqueueSnackbar('Erro ao expandir unidades do modelo.', { variant: 'error' });
      }
    }
  };

  const handleToggleSelecaoBem = (bemId: number) => {
    setIdsSelecionados((prev) =>
      prev.includes(bemId) ? prev.filter((id) => id !== bemId) : [...prev, bemId]
    );
  };

  const handleCriarLocal = async () => {
    if (!lojaIdNum || !novoLocalNome.trim()) return;
    try {
      await patrimonioService.criarLocal(lojaIdNum, {
        nome: novoLocalNome.trim(),
        tipo: novoLocalTipo,
        pai_id: novoLocalPaiId ? Number(novoLocalPaiId) : null,
      });
      enqueueSnackbar('Local físico criado com sucesso.', { variant: 'success' });
      setNovoLocalNome('');
      setModalLocalAberto(false);
      carregarDados();
    } catch (err: any) {
      enqueueSnackbar(err?.response?.data?.detail || 'Erro ao criar local.', { variant: 'error' });
    }
  };

  const renderNoArvore = (no: LocalArvoreNode, nivel = 0): React.ReactNode => (
    <React.Fragment key={no.id}>
      <ListItemButton
        selected={localSelecionadoId === no.id}
        onClick={() => setLocalSelecionadoId(no.id)}
        sx={{ pl: 2 + nivel * 2, borderRadius: 1, mb: 0.3 }}
      >
        <FolderIcon fontSize="small" sx={{ mr: 1, color: 'text.secondary' }} />
        <ListItemText
          primary={no.nome}
          secondary={no.tipo}
          slotProps={{
            primary: { variant: 'body2', sx: { fontWeight: localSelecionadoId === no.id ? 700 : 500 } },
            secondary: { variant: 'caption' },
          }}
        />
        <Chip size="small" label={no.total_bens_acumulado} />
      </ListItemButton>
      {no.sublocais?.map((filho) => renderNoArvore(filho, nivel + 1))}
    </React.Fragment>
  );

  if (!lojaAtivaId) {
    return (
      <Box sx={{ p: 3 }}>
        <Alert severity="info">Selecione uma Loja para gerenciar o patrimônio.</Alert>
      </Box>
    );
  }

  if (acessoNegado) {
    return (
      <Box sx={{ p: 3 }}>
        <Alert severity="warning">
          <strong>Acesso Restrito:</strong> O módulo de Controle de Patrimônio é exclusivo ao{' '}
          <strong>Venerável Mestre</strong>, <strong>Arquiteto</strong> e <strong>Secretário</strong> da Loja.
        </Alert>
      </Box>
    );
  }

  return (
    <Box sx={{ p: { xs: 2, md: 3 } }}>
      {/* Cabeçalho e Ações Principais */}
      <Stack
        direction={{ xs: 'column', md: 'row' }}
        spacing={2}
        sx={{
          justifyContent: 'space-between',
          alignItems: { xs: 'stretch', md: 'center' },
          mb: 3,
        }}
      >
        <Box>
          <Typography variant="h5" sx={{ fontWeight: 700 }}>
            Controle de Patrimônio
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Visualização em cascata por local e modelo, cadastro fotográfico em lote e QR Code.
          </Typography>
        </Box>

        <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
          <Button
            variant="outlined"
            startIcon={<QrCodeScannerIcon />}
            onClick={() => setModalQrAberto(true)}
          >
            Ler QR / Inventário
          </Button>
          <Button
            variant="outlined"
            startIcon={<AssessmentIcon />}
            onClick={() => setModalRelatoriosAberto(true)}
          >
            Relatórios
          </Button>
          <Button
            variant="outlined"
            startIcon={<UploadFileIcon />}
            onClick={() => setModalImportarCsvAberto(true)}
          >
            Importar CSV
          </Button>
          <Button
            variant="outlined"
            startIcon={<AddIcon />}
            onClick={() => setModalLocalAberto(true)}
          >
            Novo Local
          </Button>
          <Button
            variant="contained"
            startIcon={<AddIcon />}
            onClick={() => setModalLoteAberto(true)}
          >
            Cadastrar Item / Lote
          </Button>
          {idsSelecionados.length > 0 && (
            <Button
              variant="contained"
              color="secondary"
              startIcon={<PrintIcon />}
              onClick={() => patrimonioService.baixarEtiquetasPdf(lojaIdNum, idsSelecionados)}
            >
              Imprimir Etiquetas ({idsSelecionados.length})
            </Button>
          )}
        </Stack>
      </Stack>

      <Grid container spacing={2.5}>
        {/* Nível 1: Hierarquia Espacial (Cascata) */}
        <Grid size={{ xs: 12, md: 4, lg: 3 }}>
          <Card variant="outlined">
            <CardContent sx={{ p: 1.5 }}>
              <Typography variant="overline" color="text.secondary" sx={{ fontWeight: 700, px: 1 }}>
                1. Locais Físicos
              </Typography>
              <List dense sx={{ mt: 0.5 }}>
                <ListItemButton
                  selected={localSelecionadoId === null}
                  onClick={() => setLocalSelecionadoId(null)}
                  sx={{ borderRadius: 1, mb: 0.5 }}
                >
                  <InventoryIcon fontSize="small" sx={{ mr: 1 }} />
                  <ListItemText
                    primary="Todos os Locais"
                    slotProps={{ primary: { variant: 'body2', sx: { fontWeight: 700 } } }}
                  />
                </ListItemButton>
                {arvoreLocais.map((no) => renderNoArvore(no))}
              </List>
            </CardContent>
          </Card>
        </Grid>

        {/* Nível 2 & 3: Agrupamento por Modelo -> Expansão de Unidades */}
        <Grid size={{ xs: 12, md: 8, lg: 9 }}>
          <Card variant="outlined">
            <CardContent>
              <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
                <Typography variant="overline" color="text.secondary" sx={{ fontWeight: 700 }}>
                  2. Itens Agrupados por Modelo
                </Typography>
                {idsSelecionados.length > 0 && (
                  <Button size="small" onClick={() => setIdsSelecionados([])}>
                    Limpar seleção ({idsSelecionados.length})
                  </Button>
                )}
              </Stack>

              {carregando ? (
                <Box sx={{ display: 'flex', justifyContent: 'center', py: 5 }}>
                  <CircularProgress />
                </Box>
              ) : gruposResumo.length === 0 ? (
                <Alert severity="info">
                  Nenhum bem patrimonial cadastrado neste local ainda. Clique em{' '}
                  <strong>Cadastrar Item / Lote</strong> para começar.
                </Alert>
              ) : (
                <Stack spacing={1.5}>
                  {gruposResumo.map((grupo) => {
                    const aberto = modeloExpandidoId === grupo.modelo_id;
                    const unidades = unidadesPorModelo[grupo.modelo_id] || [];

                    return (
                      <Box
                        key={grupo.modelo_id}
                        sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1.5 }}
                      >
                        <ListItemButton onClick={() => handleToggleModelo(grupo.modelo_id)}>
                          <ListItemText
                            primary={
                              <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
                                <Typography sx={{ fontWeight: 700 }}>{grupo.modelo_nome}</Typography>
                                <Chip size="small" label={`${grupo.quantidade_total} unid.`} color="primary" />
                                <Chip size="small" variant="outlined" label={grupo.categoria} />
                              </Stack>
                            }
                            secondary={`Tombamentos: ${grupo.tombamento_exemplo_inicial}${
                              grupo.quantidade_total > 1 ? ` até ${grupo.tombamento_exemplo_final}` : ''
                            }`}
                          />
                          {aberto ? <ExpandLess /> : <ExpandMore />}
                        </ListItemButton>

                        <Collapse in={aberto} timeout="auto" unmountOnExit>
                          <Divider />
                          <Box sx={{ p: 1.5, bgcolor: 'background.default' }}>
                            <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center', mb: 1 }}>
                              <Typography variant="caption" color="text.secondary">
                                Clique em uma unidade para ver detalhes ou marque para imprimir etiquetas PDF:
                              </Typography>
                              {unidades.length > 0 && (
                                <Button
                                  size="small"
                                  onClick={() => {
                                    const todosIds = unidades.map((u) => u.id);
                                    setIdsSelecionados((prev) =>
                                      Array.from(new Set([...prev, ...todosIds]))
                                    );
                                  }}
                                >
                                  Selecionar todos ({unidades.length})
                                </Button>
                              )}
                            </Stack>
                            <List dense disablePadding>
                              {unidades.map((u) => (
                                <ListItemButton
                                  key={u.id}
                                  sx={{ borderRadius: 1 }}
                                  onClick={() => setBemDetalheId(u.id)}
                                >
                                  <Checkbox
                                    size="small"
                                    checked={idsSelecionados.includes(u.id)}
                                    onClick={(e) => e.stopPropagation()}
                                    onChange={() => handleToggleSelecaoBem(u.id)}
                                  />
                                  <ListItemText
                                    primary={u.codigo_tombamento}
                                    secondary={`Estado: ${u.estado_conservacao} • ${u.status}`}
                                  />
                                  <Chip size="small" variant="outlined" label="Abrir" />
                                </ListItemButton>
                              ))}
                            </List>
                          </Box>
                        </Collapse>
                      </Box>
                    );
                  })}
                </Stack>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      {/* Modal: Novo Local Físico */}
      <Dialog open={modalLocalAberto} onClose={() => setModalLocalAberto(false)} maxWidth="xs" fullWidth>
        <DialogTitle>Novo Local Físico</DialogTitle>
        <DialogContent dividers>
          <Stack spacing={2} sx={{ mt: 0.5 }}>
            <TextField
              label="Nome do Local"
              placeholder="Ex: Salão de Banquetes"
              value={novoLocalNome}
              onChange={(e) => setNovoLocalNome(e.target.value)}
              fullWidth
            />
            <TextField
              select
              label="Tipo"
              value={novoLocalTipo}
              onChange={(e) => setNovoLocalTipo(e.target.value)}
              fullWidth
            >
              {['Unidade', 'Prédio', 'Andar', 'Sala', 'Depósito', 'Templo'].map((t) => (
                <MenuItem key={t} value={t}>
                  {t}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              select
              label="Local Pai (opcional)"
              value={novoLocalPaiId}
              onChange={(e) => setNovoLocalPaiId(e.target.value ? Number(e.target.value) : '')}
              fullWidth
            >
              <MenuItem value="">Nível Raiz</MenuItem>
              {locaisPlanos.map((loc) => (
                <MenuItem key={loc.id} value={loc.id}>
                  {loc.rotulo}
                </MenuItem>
              ))}
            </TextField>
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setModalLocalAberto(false)}>Cancelar</Button>
          <Button variant="contained" onClick={handleCriarLocal}>
            Salvar Local
          </Button>
        </DialogActions>
      </Dialog>

      {/* Modais e Drawers do Patrimônio */}
      <ModalCadastroLote
        aberto={modalLoteAberto}
        lojaId={lojaIdNum}
        modelos={modelos}
        locaisPlanos={locaisPlanos}
        localPadraoId={localSelecionadoId}
        onFechar={() => setModalLoteAberto(false)}
        onConcluido={carregarDados}
      />

      <ModalLeitorQrMobile
        aberto={modalQrAberto}
        lojaId={lojaIdNum}
        localAtualId={localSelecionadoId}
        onFechar={() => setModalQrAberto(false)}
        onBemEncontrado={(id) => setBemDetalheId(id)}
        onInventarioSincronizado={carregarDados}
      />

      <DrawerDetalheBem
        bemId={bemDetalheId}
        lojaId={lojaIdNum}
        locaisPlanos={locaisPlanos}
        onFechar={() => setBemDetalheId(null)}
        onAtualizado={carregarDados}
      />

      <ModalRelatorios
        aberto={modalRelatoriosAberto}
        lojaId={lojaIdNum}
        locaisPlanos={locaisPlanos}
        onFechar={() => setModalRelatoriosAberto(false)}
      />

      <ModalImportarCsv
        aberto={modalImportarCsvAberto}
        lojaId={lojaIdNum}
        onFechar={() => setModalImportarCsvAberto(false)}
        onConcluido={carregarDados}
      />
    </Box>
  );
};

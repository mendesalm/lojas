// EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
import React, { useEffect, useState } from 'react';
import {
  Drawer,
  Box,
  Typography,
  IconButton,
  Stack,
  Chip,
  Divider,
  Button,
  TextField,
  MenuItem,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  CircularProgress,
} from '@mui/material';
import {
  Close as CloseIcon,
  ExpandMore as ExpandMoreIcon,
  Print as PrintIcon,
  SwapHoriz as SwapHorizIcon,
  Inventory2 as InventoryIcon,
} from '@mui/icons-material';
import { useSnackbar } from 'notistack';
import {
  patrimonioService,
  type BemDetalhe,
  type EstadoConservacao,
  type StatusBem,
} from './patrimonioService';

interface Props {
  bemId: number | null;
  lojaId: number;
  locaisPlanos: Array<{ id: number; rotulo: string }>;
  onFechar: () => void;
  onAtualizado: () => void;
}

export const DrawerDetalheBem: React.FC<Props> = ({
  bemId,
  lojaId,
  locaisPlanos,
  onFechar,
  onAtualizado,
}) => {
  const { enqueueSnackbar } = useSnackbar();
  const [bem, setBem] = useState<BemDetalhe | null>(null);
  const [fotoUrl, setFotoUrl] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);

  // Formulário rápido de movimentação/estado
  const [novoLocalId, setNovoLocalId] = useState<number | ''>('');
  const [novoEstado, setNovoEstado] = useState<EstadoConservacao>('Bom');
  const [novoStatus, setNovoStatus] = useState<StatusBem>('Ativo');
  const [motivo, setMotivo] = useState('Transferência de local');
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    let urlCriada: string | null = null;
    if (!bemId) {
      setBem(null);
      setFotoUrl(null);
      return;
    }

    const carregar = async () => {
      try {
        setCarregando(true);
        const detalhe = await patrimonioService.obterBemPorId(lojaId, bemId);
        setBem(detalhe);
        setNovoLocalId(detalhe.local_atual_id || '');
        setNovoEstado(detalhe.estado_conservacao);
        setNovoStatus(detalhe.status);

        if (detalhe.foto_efetiva_disponivel) {
          urlCriada = await patrimonioService.obterFotoModeloBlobUrl(lojaId, detalhe.modelo_id);
          setFotoUrl(urlCriada);
        } else {
          setFotoUrl(null);
        }
      } catch {
        enqueueSnackbar('Erro ao carregar detalhes do bem.', { variant: 'error' });
      } finally {
        setCarregando(false);
      }
    };

    carregar();
    return () => {
      if (urlCriada) URL.revokeObjectURL(urlCriada);
    };
  }, [bemId, lojaId]);

  const handleMovimentar = async () => {
    if (!bem) return;
    try {
      setSalvando(true);
      const atualizado = await patrimonioService.movimentarBem(lojaId, bem.id, {
        local_destino_id: novoLocalId ? Number(novoLocalId) : null,
        estado_conservacao: novoEstado,
        status: novoStatus,
        motivo: motivo.trim() || 'Atualização cadastral',
      });
      setBem(atualizado);
      enqueueSnackbar('Bem atualizado com sucesso.', { variant: 'success' });
      onAtualizado();
    } catch (err: any) {
      enqueueSnackbar(err?.response?.data?.detail || 'Erro ao movimentar bem.', { variant: 'error' });
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Drawer anchor="right" open={Boolean(bemId)} onClose={onFechar}>
      <Box sx={{ width: { xs: '100vw', sm: 420 }, p: 3 }}>
        <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
          <Typography variant="h6" sx={{ fontWeight: 700 }}>
            Detalhes do Bem
          </Typography>
          <IconButton onClick={onFechar}>
            <CloseIcon />
          </IconButton>
        </Stack>

        {carregando || !bem ? (
          <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
            <CircularProgress />
          </Box>
        ) : (
          <Stack spacing={2.5}>
            {/* Nível 3: Cartão Essencial */}
            <Box
              sx={{
                display: 'flex',
                gap: 2,
                alignItems: 'center',
                p: 1.5,
                borderRadius: 2,
                border: '1px solid',
                borderColor: 'divider',
              }}
            >
              {fotoUrl ? (
                <Box
                  component="img"
                  src={fotoUrl}
                  alt={bem.modelo_nome}
                  sx={{ width: 84, height: 84, objectFit: 'cover', borderRadius: 1.5 }}
                />
              ) : (
                <Box
                  sx={{
                    width: 84,
                    height: 84,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    bgcolor: 'action.hover',
                    borderRadius: 1.5,
                  }}
                >
                  <InventoryIcon color="disabled" fontSize="large" />
                </Box>
              )}
              <Box sx={{ minWidth: 0, flex: 1 }}>
                <Typography variant="subtitle1" sx={{ fontWeight: 700 }} noWrap>
                  {bem.codigo_tombamento}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {bem.modelo_nome}
                </Typography>
                <Stack direction="row" spacing={1} sx={{ mt: 1, flexWrap: 'wrap' }}>
                  <Chip size="small" label={bem.status} color={bem.status === 'Ativo' ? 'success' : 'warning'} />
                  <Chip size="small" variant="outlined" label={bem.estado_conservacao} />
                </Stack>
              </Box>
            </Box>

            <Button
              variant="outlined"
              startIcon={<PrintIcon />}
              onClick={() => patrimonioService.baixarEtiquetasPdf(lojaId, [bem.id])}
            >
              Baixar Etiqueta QR Code (PDF)
            </Button>

            <Divider />

            {/* Ação Rápida: Movimentação / Conservação */}
            <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
              Ação Rápida (Transferência / Estado)
            </Typography>
            <TextField
              select
              size="small"
              label="Local Atual"
              value={novoLocalId}
              onChange={(e) => setNovoLocalId(e.target.value ? Number(e.target.value) : '')}
              fullWidth
            >
              <MenuItem value="">Sem local definido</MenuItem>
              {locaisPlanos.map((loc) => (
                <MenuItem key={loc.id} value={loc.id}>
                  {loc.rotulo}
                </MenuItem>
              ))}
            </TextField>

            <Stack direction="row" spacing={1.5}>
              <TextField
                select
                size="small"
                label="Conservação"
                value={novoEstado}
                onChange={(e) => setNovoEstado(e.target.value as EstadoConservacao)}
                fullWidth
              >
                {['Novo', 'Bom', 'Regular', 'Avariado', 'Inservível'].map((est) => (
                  <MenuItem key={est} value={est}>
                    {est}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                select
                size="small"
                label="Status"
                value={novoStatus}
                onChange={(e) => setNovoStatus(e.target.value as StatusBem)}
                fullWidth
              >
                {['Ativo', 'Em Manutenção', 'Baixado'].map((st) => (
                  <MenuItem key={st} value={st}>
                    {st}
                  </MenuItem>
                ))}
              </TextField>
            </Stack>

            <TextField
              size="small"
              label="Motivo da alteração"
              value={motivo}
              onChange={(e) => setMotivo(e.target.value)}
              fullWidth
            />

            <Button
              variant="contained"
              startIcon={<SwapHorizIcon />}
              onClick={handleMovimentar}
              disabled={salvando}
            >
              {salvando ? 'Salvando...' : 'Registrar Alteração'}
            </Button>

            {/* Nível 4: Detalhes Sob Demanda (Ocultos por padrão) */}
            <Accordion disableGutters elevation={0} sx={{ border: '1px solid', borderColor: 'divider' }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Typography variant="body2" sx={{ fontWeight: 600 }}>
                  Dados Fiscais & Código QR
                </Typography>
              </AccordionSummary>
              <AccordionDetails>
                <Stack spacing={0.8}>
                  <Typography variant="caption" color="text.secondary">
                    UUID QR: {bem.codigo_qr}
                  </Typography>
                  <Typography variant="body2">
                    Responsável: {bem.responsavel_nome || 'Não informado'}
                  </Typography>
                  <Typography variant="body2">
                    Nota Fiscal: {bem.numero_nota_fiscal || 'Não informada'}
                  </Typography>
                  <Typography variant="body2">
                    Valor: {bem.valor_aquisicao ? `R$ ${bem.valor_aquisicao.toFixed(2)}` : 'Não informado'}
                  </Typography>
                </Stack>
              </AccordionDetails>
            </Accordion>

            <Accordion disableGutters elevation={0} sx={{ border: '1px solid', borderColor: 'divider' }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Typography variant="body2" sx={{ fontWeight: 600 }}>
                  Histórico de Movimentações ({bem.movimentacoes.length})
                </Typography>
              </AccordionSummary>
              <AccordionDetails>
                {bem.movimentacoes.length === 0 ? (
                  <Typography variant="body2" color="text.secondary">
                    Nenhuma movimentação registrada.
                  </Typography>
                ) : (
                  <Stack spacing={1.2}>
                    {bem.movimentacoes.map((m) => (
                      <Box key={m.id} sx={{ pb: 1, borderBottom: '1px dashed', borderColor: 'divider' }}>
                        <Typography variant="body2" sx={{ fontWeight: 600 }}>
                          {m.motivo || 'Movimentação'}
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          {m.criado_em ? new Date(m.criado_em).toLocaleString('pt-BR') : ''}
                        </Typography>
                      </Box>
                    ))}
                  </Stack>
                )}
              </AccordionDetails>
            </Accordion>
          </Stack>
        )}
      </Box>
    </Drawer>
  );
};

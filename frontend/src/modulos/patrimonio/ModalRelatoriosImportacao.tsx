// EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
import React, { useState } from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  TextField,
  MenuItem,
  Stack,
  Typography,
  Alert,
  FormControlLabel,
  Switch,
} from '@mui/material';
import {
  Download as DownloadIcon,
  PictureAsPdf as PdfIcon,
  UploadFile as UploadFileIcon,
} from '@mui/icons-material';
import { useSnackbar } from 'notistack';
import {
  patrimonioService,
  type EstadoConservacao,
  type ImportacaoCsvResponse,
  type StatusBem,
} from './patrimonioService';

interface ModalRelatoriosProps {
  aberto: boolean;
  lojaId: number;
  locaisPlanos: Array<{ id: number; rotulo: string }>;
  onFechar: () => void;
}

export const ModalRelatorios: React.FC<ModalRelatoriosProps> = ({
  aberto,
  lojaId,
  locaisPlanos,
  onFechar,
}) => {
  const { enqueueSnackbar } = useSnackbar();
  const [parcial, setParcial] = useState(false);
  const [localId, setLocalId] = useState<number | ''>('');
  const [incluirSublocais, setIncluirSublocais] = useState(true);
  const [status, setStatus] = useState<StatusBem | ''>('');
  const [estado, setEstado] = useState<EstadoConservacao | ''>('');
  const [categoria, setCategoria] = useState('');
  const [baixando, setBaixando] = useState(false);

  const handleGerar = async (formato: 'pdf' | 'csv') => {
    try {
      setBaixando(true);
      await patrimonioService.baixarRelatorio(
        lojaId,
        formato,
        parcial
          ? {
              local_id: localId ? Number(localId) : null,
              incluir_sublocais: incluirSublocais,
              status,
              estado_conservacao: estado,
              categoria,
            }
          : {}
      );
      enqueueSnackbar(`Relatório ${formato.toUpperCase()} gerado com sucesso.`, { variant: 'success' });
    } catch {
      enqueueSnackbar('Erro ao gerar relatório de patrimônio.', { variant: 'error' });
    } finally {
      setBaixando(false);
    }
  };

  return (
    <Dialog open={aberto} onClose={onFechar} maxWidth="sm" fullWidth>
      <DialogTitle>Relatórios de Patrimônio</DialogTitle>
      <DialogContent dividers>
        <Stack spacing={2} sx={{ mt: 0.5 }}>
          <FormControlLabel
            control={<Switch checked={parcial} onChange={(e) => setParcial(e.target.checked)} />}
            label="Relatório Parcial (aplicar filtros específicos)"
          />

          {!parcial ? (
            <Alert severity="info">
              Será gerado o <strong>Relatório Completo</strong> contendo todos os bens patrimoniais da Loja e o valor total estimado.
            </Alert>
          ) : (
            <Stack spacing={2}>
              <TextField
                select
                size="small"
                label="Filtrar por Local Físico"
                value={localId}
                onChange={(e) => setLocalId(e.target.value ? Number(e.target.value) : '')}
                fullWidth
              >
                <MenuItem value="">Todos os Locais</MenuItem>
                {locaisPlanos.map((loc) => (
                  <MenuItem key={loc.id} value={loc.id}>
                    {loc.rotulo}
                  </MenuItem>
                ))}
              </TextField>

              {localId !== '' && (
                <FormControlLabel
                  control={
                    <Switch
                      checked={incluirSublocais}
                      onChange={(e) => setIncluirSublocais(e.target.checked)}
                    />
                  }
                  label="Incluir sublocais (andares/salas filhas)"
                />
              )}

              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
                <TextField
                  select
                  size="small"
                  label="Status"
                  value={status}
                  onChange={(e) => setStatus(e.target.value as StatusBem | '')}
                  fullWidth
                >
                  <MenuItem value="">Todos</MenuItem>
                  {['Ativo', 'Em Manutenção', 'Baixado'].map((s) => (
                    <MenuItem key={s} value={s}>
                      {s}
                    </MenuItem>
                  ))}
                </TextField>
                <TextField
                  select
                  size="small"
                  label="Conservação"
                  value={estado}
                  onChange={(e) => setEstado(e.target.value as EstadoConservacao | '')}
                  fullWidth
                >
                  <MenuItem value="">Todos</MenuItem>
                  {['Novo', 'Bom', 'Regular', 'Avariado', 'Inservível'].map((c) => (
                    <MenuItem key={c} value={c}>
                      {c}
                    </MenuItem>
                  ))}
                </TextField>
              </Stack>

              <TextField
                size="small"
                label="Categoria (opcional)"
                placeholder="Ex: Mobiliário, Eletrônicos"
                value={categoria}
                onChange={(e) => setCategoria(e.target.value)}
                fullWidth
              />
            </Stack>
          )}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onFechar} disabled={baixando}>
          Fechar
        </Button>
        <Button
          variant="outlined"
          startIcon={<DownloadIcon />}
          onClick={() => handleGerar('csv')}
          disabled={baixando}
        >
          Exportar CSV
        </Button>
        <Button
          variant="contained"
          startIcon={<PdfIcon />}
          onClick={() => handleGerar('pdf')}
          disabled={baixando}
        >
          Gerar PDF
        </Button>
      </DialogActions>
    </Dialog>
  );
};

interface ModalImportarCsvProps {
  aberto: boolean;
  lojaId: number;
  onFechar: () => void;
  onConcluido: () => void;
}

export const ModalImportarCsv: React.FC<ModalImportarCsvProps> = ({
  aberto,
  lojaId,
  onFechar,
  onConcluido,
}) => {
  const { enqueueSnackbar } = useSnackbar();
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [resultado, setResultado] = useState<ImportacaoCsvResponse | null>(null);

  const handleImportar = async () => {
    if (!arquivo) return;
    try {
      setEnviando(true);
      const res = await patrimonioService.importarCsv(lojaId, arquivo);
      setResultado(res);
      enqueueSnackbar(`Importação concluída: ${res.importados} item(ns) importado(s).`, {
        variant: res.erros.length > 0 ? 'warning' : 'success',
      });
      if (res.importados > 0) {
        onConcluido();
      }
    } catch (err: any) {
      enqueueSnackbar(err?.response?.data?.detail || 'Erro ao importar arquivo CSV.', {
        variant: 'error',
      });
    } finally {
      setEnviando(false);
    }
  };

  return (
    <Dialog open={aberto} onClose={onFechar} maxWidth="sm" fullWidth>
      <DialogTitle>Importar Patrimônio via CSV</DialogTitle>
      <DialogContent dividers>
        <Stack spacing={2} sx={{ mt: 0.5 }}>
          <Alert severity="info">
            Baixe o modelo oficial para preencher os bens corretamente. Locais e modelos novos serão criados automaticamente.
          </Alert>

          <Button
            variant="outlined"
            startIcon={<DownloadIcon />}
            onClick={() => patrimonioService.baixarModeloCsv(lojaId)}
          >
            Baixar Modelo CSV (.csv)
          </Button>

          <Button variant="contained" component="label" startIcon={<UploadFileIcon />}>
            {arquivo ? `Arquivo: ${arquivo.name}` : 'Selecionar Arquivo .CSV'}
            <input
              type="file"
              hidden
              accept=".csv,text/csv"
              onChange={(e) => {
                setArquivo(e.target.files?.[0] || null);
                setResultado(null);
              }}
            />
          </Button>

          {resultado && (
            <Alert severity={resultado.erros.length > 0 ? 'warning' : 'success'}>
              <Typography variant="body2">
                Linhas lidas: <strong>{resultado.total_linhas}</strong> | Importados:{' '}
                <strong>{resultado.importados}</strong> | Duplicados ignorados:{' '}
                <strong>{resultado.ignorados_duplicados}</strong> | Novos modelos:{' '}
                <strong>{resultado.modelos_criados}</strong> | Novos locais:{' '}
                <strong>{resultado.locais_criados}</strong>
              </Typography>
              {resultado.erros.slice(0, 5).map((e) => (
                <Typography key={e.linha} variant="caption" sx={{ display: 'block' }}>
                  Linha {e.linha}: {e.motivo}
                </Typography>
              ))}
            </Alert>
          )}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onFechar} disabled={enviando}>
          Fechar
        </Button>
        <Button variant="contained" onClick={handleImportar} disabled={!arquivo || enviando}>
          {enviando ? 'Importando...' : 'Importar CSV'}
        </Button>
      </DialogActions>
    </Dialog>
  );
};

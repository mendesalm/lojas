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
  Box,
  Alert,
  Switch,
  FormControlLabel,
} from '@mui/material';
import { PhotoCamera as PhotoCameraIcon } from '@mui/icons-material';
import { useSnackbar } from 'notistack';
import {
  patrimonioService,
  type ModeloBem,
  type LocalArvoreNode,
  type EstadoConservacao,
} from './patrimonioService';

interface Props {
  aberto: boolean;
  lojaId: number;
  modelos: ModeloBem[];
  locaisPlanos: Array<{ id: number; rotulo: string }>;
  localPadraoId?: number | null;
  onFechar: () => void;
  onConcluido: () => void;
}

export function achatarArvoreLocais(
  nos: LocalArvoreNode[],
  prefixo = ''
): Array<{ id: number; rotulo: string }> {
  const lista: Array<{ id: number; rotulo: string }> = [];
  for (const no of nos) {
    const rotulo = prefixo ? `${prefixo} › ${no.nome}` : no.nome;
    lista.push({ id: no.id, rotulo });
    if (no.sublocais?.length) {
      lista.push(...achatarArvoreLocais(no.sublocais, rotulo));
    }
  }
  return lista;
}

export const ModalCadastroLote: React.FC<Props> = ({
  aberto,
  lojaId,
  modelos,
  locaisPlanos,
  localPadraoId,
  onFechar,
  onConcluido,
}) => {
  const { enqueueSnackbar } = useSnackbar();
  const [criarNovoModelo, setCriarNovoModelo] = useState(modelos.length === 0);
  const [modeloId, setModeloId] = useState<number | ''>(modelos[0]?.id || '');

  // Novo modelo (catálogo + 1 foto única)
  const [nomeModelo, setNomeModelo] = useState('');
  const [categoria, setCategoria] = useState('Mobiliário');
  const [fabricante, setFabricante] = useState('');
  const [arquivoFoto, setArquivoFoto] = useState<File | null>(null);

  // Lote de unidades físicas
  const [localId, setLocalId] = useState<number | ''>(localPadraoId || '');
  const [quantidade, setQuantidade] = useState(1);
  const [prefixo, setPrefixo] = useState('PAT');
  const [numeroInicial, setNumeroInicial] = useState(1);
  const [estado, setEstado] = useState<EstadoConservacao>('Novo');
  const [responsavel, setResponsavel] = useState('');
  const [salvando, setSalvando] = useState(false);

  const previewInicio = `${prefixo.toUpperCase()}-${String(numeroInicial).padStart(5, '0')}`;
  const previewFim = `${prefixo.toUpperCase()}-${String(numeroInicial + Math.max(quantidade, 1) - 1).padStart(5, '0')}`;

  const handleSalvar = async () => {
    try {
      setSalvando(true);
      let idModeloFinal = Number(modeloId);

      if (criarNovoModelo || !idModeloFinal) {
        if (!nomeModelo.trim()) {
          enqueueSnackbar('Informe o nome do modelo do item.', { variant: 'warning' });
          return;
        }
        const novoModelo = await patrimonioService.criarModelo(lojaId, {
          nome: nomeModelo.trim(),
          categoria: categoria.trim() || 'Geral',
          fabricante_modelo: fabricante.trim() || undefined,
        });
        idModeloFinal = novoModelo.id;

        if (arquivoFoto) {
          await patrimonioService.enviarFotoModelo(lojaId, idModeloFinal, arquivoFoto);
        }
      }

      const res = await patrimonioService.cadastrarEmLote(lojaId, {
        modelo_id: idModeloFinal,
        local_atual_id: localId ? Number(localId) : null,
        quantidade: Number(quantidade),
        prefixo_tombamento: prefixo.trim() || 'PAT',
        numero_inicial: Number(numeroInicial),
        digitos_sequencia: 5,
        responsavel_nome: responsavel.trim() || undefined,
        estado_conservacao: estado,
      });

      enqueueSnackbar(
        `${res.quantidade_criada} item(ns) cadastrado(s): ${res.primeiro_tombamento} até ${res.ultimo_tombamento}.`,
        { variant: 'success' }
      );
      onConcluido();
      onFechar();
    } catch (err: any) {
      enqueueSnackbar(err?.response?.data?.detail || 'Erro ao cadastrar patrimônio.', {
        variant: 'error',
      });
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Dialog open={aberto} onClose={onFechar} maxWidth="sm" fullWidth>
      <DialogTitle>Cadastro Fotográfico e Geração em Lote</DialogTitle>
      <DialogContent dividers>
        <Stack spacing={2.2} sx={{ mt: 0.5 }}>
          <FormControlLabel
            control={
              <Switch
                checked={criarNovoModelo}
                onChange={(e) => setCriarNovoModelo(e.target.checked)}
              />
            }
            label="Cadastrar novo modelo no catálogo (com 1 foto compartilhada)"
          />

          {criarNovoModelo ? (
            <Box sx={{ p: 2, borderRadius: 1, border: '1px solid', borderColor: 'divider' }}>
              <Stack spacing={2}>
                <TextField
                  label="Nome do Item / Modelo"
                  placeholder="Ex: Cadeira Estofada Azul"
                  value={nomeModelo}
                  onChange={(e) => setNomeModelo(e.target.value)}
                  fullWidth
                  required
                />
                <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
                  <TextField
                    label="Categoria"
                    value={categoria}
                    onChange={(e) => setCategoria(e.target.value)}
                    fullWidth
                  />
                  <TextField
                    label="Fabricante / Modelo"
                    value={fabricante}
                    onChange={(e) => setFabricante(e.target.value)}
                    fullWidth
                  />
                </Stack>
                <Button
                  variant="outlined"
                  component="label"
                  startIcon={<PhotoCameraIcon />}
                >
                  {arquivoFoto ? `Foto selecionada: ${arquivoFoto.name}` : 'Selecionar Foto de Referência'}
                  <input
                    type="file"
                    hidden
                    accept="image/png,image/jpeg,image/webp"
                    onChange={(e) => setArquivoFoto(e.target.files?.[0] || null)}
                  />
                </Button>
              </Stack>
            </Box>
          ) : (
            <TextField
              select
              label="Modelo do Catálogo"
              value={modeloId}
              onChange={(e) => setModeloId(Number(e.target.value))}
              fullWidth
            >
              {modelos.map((m) => (
                <MenuItem key={m.id} value={m.id}>
                  {m.nome} ({m.categoria})
                </MenuItem>
              ))}
            </TextField>
          )}

          <TextField
            select
            label="Local Físico Inicial"
            value={localId}
            onChange={(e) => setLocalId(e.target.value ? Number(e.target.value) : '')}
            fullWidth
          >
            <MenuItem value="">Sem local definido</MenuItem>
            {locaisPlanos.map((loc) => (
              <MenuItem key={loc.id} value={loc.id}>
                {loc.rotulo}
              </MenuItem>
            ))}
          </TextField>

          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
            <TextField
              label="Quantidade (ex: 100)"
              type="number"
              slotProps={{ htmlInput: { min: 1, max: 2000 } }}
              value={quantidade}
              onChange={(e) => setQuantidade(Math.max(1, Number(e.target.value)))}
              fullWidth
            />
            <TextField
              label="Prefixo Tombamento"
              value={prefixo}
              onChange={(e) => setPrefixo(e.target.value)}
              fullWidth
            />
            <TextField
              label="Nº Inicial"
              type="number"
              slotProps={{ htmlInput: { min: 1 } }}
              value={numeroInicial}
              onChange={(e) => setNumeroInicial(Math.max(1, Number(e.target.value)))}
              fullWidth
            />
          </Stack>

          <Alert severity="info">
            <Typography variant="body2">
              Serão gerados <strong>{quantidade}</strong> QR Code(s) únicos vinculados à mesma foto de catálogo:{' '}
              <strong>{previewInicio}</strong>
              {quantidade > 1 ? ` até ${previewFim}` : ''}.
            </Typography>
          </Alert>

          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
            <TextField
              select
              label="Estado de Conservação"
              value={estado}
              onChange={(e) => setEstado(e.target.value as EstadoConservacao)}
              fullWidth
            >
              {['Novo', 'Bom', 'Regular', 'Avariado', 'Inservível'].map((est) => (
                <MenuItem key={est} value={est}>
                  {est}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              label="Responsável / Custodiante"
              value={responsavel}
              onChange={(e) => setResponsavel(e.target.value)}
              fullWidth
            />
          </Stack>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onFechar} disabled={salvando}>
          Cancelar
        </Button>
        <Button variant="contained" onClick={handleSalvar} disabled={salvando}>
          {salvando ? 'Gerando...' : `Cadastrar ${quantidade} Item(ns)`}
        </Button>
      </DialogActions>
    </Dialog>
  );
};

// EM CONFORMIDADE COM AS REGRAS DE OURO DO E-SIGMA
import React, { useEffect, useRef, useState } from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  TextField,
  Stack,
  Typography,
  Box,
  Alert,
  Chip,
  Divider,
} from '@mui/material';
import {
  QrCodeScanner as QrScannerIcon,
  CloudUpload as SyncIcon,
} from '@mui/icons-material';
import { useSnackbar } from 'notistack';
import { patrimonioService, type InventarioResumo } from './patrimonioService';

interface Props {
  aberto: boolean;
  lojaId: number;
  localAtualId?: number | null;
  onFechar: () => void;
  onBemEncontrado: (bemId: number) => void;
  onInventarioSincronizado: () => void;
}

interface ItemFilaOffline {
  codigo_qr: string;
  local_encontrado_id?: number | null;
  lido_em: string;
}

export const ModalLeitorQrMobile: React.FC<Props> = ({
  aberto,
  lojaId,
  localAtualId,
  onFechar,
  onBemEncontrado,
  onInventarioSincronizado,
}) => {
  const { enqueueSnackbar } = useSnackbar();
  const chaveFila = `patrimonio_fila_offline_${lojaId}`;
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const [codigoManual, setCodigoManual] = useState('');
  const [cameraAtiva, setCameraAtiva] = useState(false);
  const [suportaDetector, setSuportaDetector] = useState(false);
  const [modoInventario, setModoInventario] = useState(false);
  const [inventarioAtivo, setInventarioAtivo] = useState<InventarioResumo | null>(null);
  const [filaOffline, setFilaOffline] = useState<ItemFilaOffline[]>(() => {
    try {
      const salvo = localStorage.getItem(chaveFila);
      return salvo ? JSON.parse(salvo) : [];
    } catch {
      return [];
    }
  });
  const [processando, setProcessando] = useState(false);

  useEffect(() => {
    localStorage.setItem(chaveFila, JSON.stringify(filaOffline));
  }, [filaOffline, chaveFila]);

  const pararCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraAtiva(false);
  };

  useEffect(() => {
    if (!aberto) {
      pararCamera();
      return;
    }
    setSuportaDetector(typeof (window as any).BarcodeDetector !== 'undefined');
    return () => pararCamera();
  }, [aberto]);

  const vibrarFeedback = () => {
    if (navigator.vibrate) navigator.vibrate(80);
  };

  const processarCodigoLido = async (codigoBruto: string) => {
    const codigo = codigoBruto.trim();
    if (!codigo) return;
    vibrarFeedback();

    if (modoInventario) {
      const jaNaFila = filaOffline.some((i) => i.codigo_qr === codigo);
      if (!jaNaFila) {
        setFilaOffline((prev) => [
          ...prev,
          {
            codigo_qr: codigo,
            local_encontrado_id: localAtualId || null,
            lido_em: new Date().toISOString(),
          },
        ]);
        enqueueSnackbar(`QR adicionado à fila de conferência (${codigo.slice(0, 8)}...)`, {
          variant: 'info',
        });
      }
      return;
    }

    try {
      setProcessando(true);
      const bem = await patrimonioService.obterBemPorQr(lojaId, codigo);
      pararCamera();
      onBemEncontrado(bem.id);
      onFechar();
    } catch {
      enqueueSnackbar('QR Code não encontrado nesta Loja.', { variant: 'error' });
    } finally {
      setProcessando(false);
    }
  };

  const iniciarCamera = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment' },
      });
      streamRef.current = stream;
      setCameraAtiva(true);
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }

      const Detector = (window as any).BarcodeDetector;
      if (Detector) {
        const detector = new Detector({ formats: ['qr_code'] });
        let ultimoCodigo = '';
        let ultimoTimestamp = 0;

        const loop = async () => {
          if (!streamRef.current || !videoRef.current) return;
          try {
            const barcodes = await detector.detect(videoRef.current);
            if (barcodes.length > 0) {
              const valor = barcodes[0].rawValue;
              const agora = Date.now();
              if (valor && (valor !== ultimoCodigo || agora - ultimoTimestamp > 2500)) {
                ultimoCodigo = valor;
                ultimoTimestamp = agora;
                await processarCodigoLido(valor);
              }
            }
          } catch {
            // Ignora frame inválido
          }
          if (streamRef.current) {
            requestAnimationFrame(loop);
          }
        };
        requestAnimationFrame(loop);
      }
    } catch {
      enqueueSnackbar('Não foi possível acessar a câmera. Use o campo manual abaixo.', {
        variant: 'warning',
      });
    }
  };

  const handleIniciarInventario = async () => {
    try {
      setProcessando(true);
      const inv = await patrimonioService.criarInventario(
        lojaId,
        `Conferência Mobile (${new Date().toLocaleDateString('pt-BR')})`,
        localAtualId
      );
      setInventarioAtivo(inv);
      setModoInventario(true);
      enqueueSnackbar(`Inventário #${inv.id} iniciado. Bipe os itens em sequência.`, {
        variant: 'success',
      });
    } catch {
      enqueueSnackbar('Erro ao iniciar campanha de inventário.', { variant: 'error' });
    } finally {
      setProcessando(false);
    }
  };

  const handleSincronizarFila = async () => {
    if (filaOffline.length === 0) return;
    try {
      setProcessando(true);
      let invId = inventarioAtivo?.id;
      if (!invId) {
        const inv = await patrimonioService.criarInventario(
          lojaId,
          `Sincronização Offline (${new Date().toLocaleDateString('pt-BR')})`,
          localAtualId
        );
        invId = inv.id;
        setInventarioAtivo(inv);
      }

      const res = await patrimonioService.sincronizarInventario(
        lojaId,
        invId,
        filaOffline.map((i) => ({
          codigo_qr: i.codigo_qr,
          local_encontrado_id: i.local_encontrado_id,
        }))
      );
      setFilaOffline([]);
      enqueueSnackbar(
        `Sincronizado! Conferidos: ${res.total_conferidos} | Divergências: ${res.total_divergencias}`,
        { variant: 'success' }
      );
      onInventarioSincronizado();
    } catch {
      enqueueSnackbar('Sem conexão ou falha ao sincronizar. Os itens permanecem salvos localmente.', {
        variant: 'warning',
      });
    } finally {
      setProcessando(false);
    }
  };

  return (
    <Dialog open={aberto} onClose={onFechar} maxWidth="sm" fullWidth>
      <DialogTitle>Leitor QR Code & Conferência Mobile</DialogTitle>
      <DialogContent dividers>
        <Stack spacing={2}>
          <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap' }}>
            <Button
              variant={cameraAtiva ? 'outlined' : 'contained'}
              startIcon={<QrScannerIcon />}
              onClick={cameraAtiva ? pararCamera : iniciarCamera}
            >
              {cameraAtiva ? 'Parar Câmera' : 'Abrir Câmera QR'}
            </Button>
            <Button
              variant={modoInventario ? 'contained' : 'outlined'}
              color="secondary"
              onClick={() => (modoInventario ? setModoInventario(false) : handleIniciarInventario())}
              disabled={processando}
            >
              {modoInventario ? 'Modo Inventário Ativo' : 'Iniciar Inventário em Lote'}
            </Button>
          </Stack>

          {cameraAtiva && (
            <Box sx={{ position: 'relative', borderRadius: 2, overflow: 'hidden', bgcolor: 'black' }}>
              <video
                ref={videoRef}
                playsInline
                muted
                style={{ width: '100%', maxHeight: 260, objectFit: 'cover', display: 'block' }}
              />
              {!suportaDetector && (
                <Alert severity="warning" sx={{ borderRadius: 0 }}>
                  Este navegador não suporta leitura automática de QR via Web API. Digite o código abaixo.
                </Alert>
              )}
            </Box>
          )}

          <Stack direction="row" spacing={1}>
            <TextField
              size="small"
              label="Código QR (UUID) ou colar leitura"
              value={codigoManual}
              onChange={(e) => setCodigoManual(e.target.value)}
              fullWidth
            />
            <Button
              variant="contained"
              onClick={() => {
                processarCodigoLido(codigoManual);
                setCodigoManual('');
              }}
              disabled={!codigoManual.trim() || processando}
            >
              Ler
            </Button>
          </Stack>

          {(modoInventario || filaOffline.length > 0) && (
            <>
              <Divider />
              <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
                <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                  Fila Offline / Lote
                </Typography>
                <Chip size="small" color="primary" label={`${filaOffline.length} item(ns) lido(s)`} />
              </Stack>

              <Button
                variant="contained"
                color="success"
                startIcon={<SyncIcon />}
                onClick={handleSincronizarFila}
                disabled={filaOffline.length === 0 || processando}
              >
                Sincronizar Conferências ({filaOffline.length})
              </Button>
            </>
          )}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onFechar}>Fechar</Button>
      </DialogActions>
    </Dialog>
  );
};

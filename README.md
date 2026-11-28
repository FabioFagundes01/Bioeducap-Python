# BioEduca

Guia de plantas por QR Code do Projeto BioEduca (UEPG), reescrito em **Python + [Flet](https://flet.dev)**.

- Início: leitura do QR Code da planta (ou digitação do código)
- Plantas: lista paginada, detalhe com fotos (zoom) e informações em seções expansíveis
- Configurações: tema escuro, política de privacidade
- API: `https://lcad.deinfo.uepg.br/bioeduca` (somente HTTPS; variável `BIOEDUCA_API_URL` para trocar)

## Desenvolvimento
```powershell
pip install flet flet-camera flet-permission-handler httpx numpy opencv-python flet-desktop
flet run            # abre o app no desktop (src/main.py)
```
## Publicação
Veja [PLAY_STORE.md](PLAY_STORE.md) (checklist e build do AAB) e [PRIVACY_POLICY.md](PRIVACY_POLICY.md).

`legacy_expo/` contém a versão anterior em React Native/Expo, mantida só como referência.

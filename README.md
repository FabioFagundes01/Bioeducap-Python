# BioEduca

Guia de plantas por QR Code do Projeto BioEduca (UEPG), reescrito em **Python + [Flet](https://flet.dev)**.

- Início: leitura do QR Code da planta (ou digitação do código)
- Plantas: lista com **busca** e **filtros** (origem, bioma, grupo ecológico, família, floração/frutificação), detalhe com fotos (zoom) e informações em seções expansíveis
- **Uso offline**: plantas e fotos ficam salvas no aparelho (Configurações › Uso offline: baixar todas as fotos, "usar apenas dados salvos", apagar dados)
- Configurações: tema escuro, política de privacidade
- API: `https://lcad.deinfo.uepg.br/bioeduca` (somente HTTPS; variável `BIOEDUCA_API_URL` para trocar)

## Desenvolvimento
```powershell
pip install flet flet-camera flet-permission-handler httpx numpy opencv-python flet-desktop pytest pytest-asyncio
flet run            # abre o app no desktop (src/main.py)
```
## Publicação
Veja [PLAY_STORE.md](PLAY_STORE.md) (checklist e build do AAB) e [PRIVACY_POLICY.md](PRIVACY_POLICY.md).

`legacy_expo/` contém a versão anterior em React Native/Expo, mantida só como referência.

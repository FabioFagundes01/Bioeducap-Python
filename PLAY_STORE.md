# Checklist de publicação na Google Play — BioEduca

Estado: ✅ feito no código · 🔲 ação sua na Play Console / máquina

## Requisitos técnicos
| Requisito | Estado |
|---|---|
| Formato **AAB** (APK não é mais aceito para novos apps) | ✅ `flet build aab` |
| **Target API 35+** (36 a partir de ago/2026) | ✅ vem do template Flutter atual do Flet. 🔲 Confirme após o build (ver "Verificar") |
| **64 bits** (arm64-v8a, x86_64) | ✅ build padrão do Flet |
| **Páginas de 16 KB** (Android 15+, obrigatório p/ target 35+) | 🔲 Confirme com `zipalign -c -P 16 4 app.aab`/Play Console "pre-launch"; mantenha Flet atualizado |
| `versionCode` maior que o anterior (Expo usava 3) | ✅ `build_number = 4` |
| Assinatura com **Play App Signing** + upload key | 🔲 gerar keystore (abaixo) |
| Tráfego só **HTTPS** | ✅ app recusa URL `http://` |
| Permissões mínimas (só `CAMERA`, sem áudio/localização/storage) | ✅ `pyproject.toml` |
| Permissão pedida **em contexto** (ao tocar em Escanear) + alternativa sem câmera | ✅ |
| `android.hardware.camera` não obrigatório | ✅ |

## Política e declarações (Play Console › Conteúdo do app)
1. 🔲 **Política de privacidade (URL pública)**: publique `PRIVACY_POLICY.md` (ex.: GitHub Pages do repositório), preencha o e-mail de contato nele e ajuste `PRIVACY_POLICY_URL` em `src/bioeduca/config.py` e na Play Console.
2. 🔲 **Segurança dos dados (Data safety)** — respostas coerentes com o app:
   - Coleta ou compartilha dados do usuário? **Não**
   - Dados criptografados em trânsito? **Sim** (HTTPS)
   - Mecanismo de exclusão de dados: **não se aplica** (sem conta)
3. 🔲 **Classificação de conteúdo**: questionário IARC → app educativo, sem violência/jogos de azar → "Livre".
4. 🔲 **Público-alvo**: se incluir crianças <13, ver política "Famílias" (sem anúncios/SDKs de rastreamento — o app já atende). Recomendado: público 13+ ou "todas as idades" educativo.
5. 🔲 **Anúncios**: **Não** contém anúncios.
6. 🔲 **Categoria**: Educação. Informar contato (e-mail, site).
7. 🔲 **Declaração de permissões sensíveis**: `CAMERA` não exige formulário especial.
8. 🔲 **Conta de desenvolvedor pessoal nova** (criada após nov/2023): exige **teste fechado com ≥12 testadores por 14 dias** antes da produção. Conta de organização (UEPG) não exige.
9. 🔲 **Verificação de desenvolvedor** (identidade/D-U-N-S se organização) conforme exigido pela Play Console.

## Ficha da loja
- 🔲 Ícone **512×512 PNG** (gere a partir de `src/assets/icon.png`; sem cantos arredondados próprios).
- 🔲 Gráfico de recursos **1024×500**.
- 🔲 **≥2 capturas de tela** de celular (recomendado 4+; 16:9 ou 9:16).
- 🔲 Título (≤30 caracteres): `BioEduca`; descrição curta (≤80) e completa (≤4000), em português, sem alegações enganosas.

## Build
```powershell
pip install flet-cli flet-desktop flet-camera flet-permission-handler httpx numpy opencv-python
# 1) chave de upload (guarde o .jks e as senhas em local seguro; NUNCA no git)
keytool -genkeypair -v -keystore bioeduca-upload.jks -alias upload -keyalg RSA -keysize 2048 -validity 10000
# 2) AAB assinado
$env:FLET_ANDROID_SIGNING_KEY_STORE="C:\caminho\bioeduca-upload.jks"
$env:FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD="..."
$env:FLET_ANDROID_SIGNING_KEY_PASSWORD="..."
$env:FLET_ANDROID_SIGNING_KEY_ALIAS="upload"
flet build aab
# saída: build/aab/*.aab  → enviar na Play Console (Produção ou Teste fechado)
```
> O 1º `flet build` baixa Flutter e Android SDK automaticamente (vários GB). Precisa de JDK 17 (já instalado).

## Verificar o AAB antes de enviar
- `bundletool dump manifest --bundle app.aab` → conferir `targetSdkVersion`, e que só há `CAMERA` em `uses-permission`.
- Subir em **Teste interno** primeiro e rodar o relatório **pre-launch** da Play Console.
- Testar num aparelho real: permissão de câmera (aceitar/negar/“nunca perguntar”), leitura de QR, entrada manual, modo escuro, sem internet.

## Se o app Expo antigo já estiver publicado
Este app usa o mesmo `applicationId` (`com.bioeduca.projetobioeduca`). Para atualizá-lo é preciso **assinar com a mesma chave do app antigo** (ou, se estava em Play App Signing, usar a chave de *upload* já registrada). Se a chave foi perdida, solicite o *reset da chave de upload* na Play Console.

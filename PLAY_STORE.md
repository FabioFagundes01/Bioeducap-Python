# Checklist de publicação na Google Play — BioEduca

Estado: ✅ feito no código · 🔲 ação sua na Play Console / máquina

## Requisitos técnicos
| Requisito | Estado |
|---|---|
| Formato **AAB** (APK não é mais aceito para novos apps) | ✅ `flet build aab` |
| **Target API 35+** (36 a partir de ago/2026) | ✅ vem do template Flutter atual do Flet. 🔲 Confirme após o build (ver "Verificar") |
| **64 bits** (arm64-v8a, x86_64) | ✅ build padrão do Flet |
| **Páginas de 16 KB** (Android 15+, obrigatório p/ target 35+) | 🔲 Confirme com `zipalign -c -P 16 4 app.aab`/Play Console "pre-launch"; mantenha Flet atualizado |
| `versionCode` maior que o já enviado (Console mostra **28**, versão 1.0.7) | ✅ `build_number = 30` — confira o maior em Teste do app/Painel; se houver mais alto, ajuste em `pyproject.toml` |
| Assinatura com **Play App Signing** + upload key | 🔲 gerar keystore (abaixo) |
| Tráfego só **HTTPS** | ✅ app recusa URL `http://` |
| Permissões mínimas (só `CAMERA`, sem áudio/localização/storage) | ✅ `pyproject.toml` |
| Permissão pedida **em contexto** (ao tocar em Escanear) + alternativa sem câmera | ✅ |
| `android.hardware.camera` não obrigatório | ✅ |

## Política e declarações (Play Console › Conteúdo do app)
1. ✅ **Política de privacidade**: https://fabiofagundes01.github.io/Bioeducap-Python/privacy-policy/ (GitHub Pages, pasta `docs/`). Use essa URL na Play Console.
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
- ✅ Ícone 512×512 PNG: `store/icon-512.png`
- ✅ Gráfico de recursos 1024×500: `store/feature-graphic-1024x500.png`
- 🔲 **≥2 capturas de tela** de celular (recomendado 4+; 16:9 ou 9:16).
- ✅ Textos prontos em `store/LISTING.md`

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

## Chave de assinatura (a antiga foi perdida)
Com o **Play App Signing** (padrão para AAB) o Google guarda a chave real do app; só a *chave de upload* é sua e pode ser redefinida:
1. Chave nova já gerada fora do repositório: `C:\Users\Pichau\BIOEDUCA_chaves\` (`bioeduca-upload.jks`, `LEIA-ME_senhas.txt`, `upload_certificate.pem`). **Faça backup** (nuvem privada/pendrive): sem ela não há como atualizar o app depois.
2. Play Console › app BioEduca › **Integridade do app › Assinatura de apps › Solicitar redefinição da chave de upload** → envie o `upload_certificate.pem`. A ativação leva até ~48 h.
3. Só depois da ativação o AAB assinado com a chave nova é aceito.
4. Se a tela mostrar que o app NÃO usa Play App Signing, a chave perdida impede atualizar este app (aí seria preciso publicar como app novo).

## Estado observado na Play Console (print de 28/11/2026)
- O app **já existe**: Produção com rascunho **1.0.7** ("Iniciar o lançamento completo"), Teste aberto **28 (1.0.7)** e "Pausar faixa" pendente.
- **Não envie as 3 mudanças pendentes** se quiser publicar a versão nova: elas lançariam o app Expo 1.0.7 (target API antigo).
  Em vez disso, crie uma **nova versão** em Produção (ou Teste) com o AAB novo (versionCode 30) e remova/atualize o rascunho 1.0.7.
- Confirme em *Painel › Detalhes do app* que o **ID do pacote** é `com.fabiofagundes.bioeducaapp`. Se for outro, ajuste `bundle_id` em `pyproject.toml` (o AAB com ID diferente é rejeitado).
- O AAB precisa ser assinado com a **mesma chave de upload** do app atual (ou peça reset da chave de upload em *Integridade do app › Assinatura de apps*).

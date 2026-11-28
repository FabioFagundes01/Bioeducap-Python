# Mensagem para o responsável pelo projeto Firebase/Google Cloud

**Assunto:** BioEduca — fotos das plantas fora do ar (conta de faturamento do Google Cloud desvinculada)

Olá! O aplicativo BioEduca está sem exibir as fotos das plantas. O servidor de imagens (Google Cloud Storage) está recusando todos os acessos com o erro abaixo:

```
Código: UserProjectAccountProblem
Mensagem: The project to be billed is associated with an absent billing account.
Detalhe: The billing account for the owning project is disabled in state absent
```

**Projeto afetado:** `projeto-bioeduca-5a2f3` (bucket `projeto-bioeduca-5a2f3.appspot.com`)

**Causa:** o projeto ficou sem conta de faturamento vinculada (conta removida, encerrada ou desativada). Sem ela, o Google bloqueia o acesso público aos arquivos do bucket.

**O que precisa ser feito (leva ~5 minutos):**
1. Acessar https://console.cloud.google.com com uma conta que seja Proprietária do projeto `projeto-bioeduca-5a2f3`.
2. Ir em **Faturamento** (Billing) e verificar se o projeto está vinculado a uma conta de faturamento ativa. Se não estiver, clicar em **Vincular uma conta de faturamento** e escolher uma conta ativa (ou criar uma nova).
3. Se o Firebase estava no plano Spark (gratuito) e o bucket exige o plano Blaze, o Google pode pedir a atualização para **Blaze** (pago conforme uso). O uso do BioEduca é pequeno, mas é recomendável definir um **alerta de orçamento** (ex.: R$ 20/mês) em Faturamento > Orçamentos e alertas.
4. Em até alguns minutos as imagens voltam a abrir. Nada precisa ser alterado no app ou na API.

**Para conferir:** rodar `python tools/check_images.py` (repositório Bioeducap-Python) ou abrir o app e ir na aba "Plantas". Se as fotos ainda não aparecerem depois de religar o faturamento, me avise com o resultado do script.

**Urgência:** o app será publicado na Google Play. Com as imagens fora do ar, ele corre risco de reprovação na revisão.

Obrigado!

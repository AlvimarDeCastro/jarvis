# Jarvis — atendimento jurídico direto no WhatsApp

Conexão direta, sem intermediário (sem Chakra):

```
WhatsApp → Meta (WhatsApp Cloud API) → Jarvis (este servidor) → Gemini → resposta ao cliente
                                                              └→ resumo para o advogado
```

## O que tem aqui
- `app/main.py`: servidor (webhook da Meta, transcrição dos áudios e leitura de fotos e PDFs dos clientes pelo Gemini, memória da conversa por cliente, envio da resposta, resumo para o advogado).
- `app/prompt.py`: monta as instruções do Jarvis a partir das skills em `prompts/`.
- `prompts/`: cópia integral das skills de atendimento (triagem, entrevista processual e fluidez). Para mudar o comportamento, edite esses arquivos e salve no GitHub: o Render atualiza sozinho.
- `render.yaml`: publicação no Render (plano gratuito).

Regra: honorários nunca são informados ao cliente. As tabelas de valores ficam em `prompts/`, mas não entram nas instruções do Jarvis.

## Publicar
1. Render → New → Blueprint → escolha este repositório.
2. Preencha as variáveis: `GEMINI_API_KEY`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `ADVOGADO_WHATSAPP` (número que recebe os resumos), `DADOS_PIX` (dados bancários enviados quando o cliente pede o PIX; use `\n` para quebrar linha), `META_APP_SECRET` (opcional, recomendado).
3. Meta for Developers → WhatsApp → Configuração → Webhook:
   - URL: `https://SEU-SERVICO.onrender.com/webhook`
   - Token de verificação: o valor de `WHATSAPP_VERIFY_TOKEN` no Render
   - Assine o campo `messages`.
4. Desligue o Chakra para o mesmo número.

## Rodar localmente
`pip install -r requirements.txt && uvicorn app.main:app --reload`

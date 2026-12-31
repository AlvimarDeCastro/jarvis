"""Pagina publica da politica de privacidade do atendimento por WhatsApp (GET /privacidade)."""

HTML = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Política de Privacidade – Atendimento por WhatsApp</title>
<style>
  body { font-family: Arial, Helvetica, sans-serif; max-width: 760px; margin: 0 auto; padding: 24px 16px;
         line-height: 1.6; color: #222; }
  h1 { font-size: 1.6em; } h2 { font-size: 1.2em; margin-top: 1.8em; }
</style>
</head>
<body>
<h1>Política de Privacidade – Atendimento por WhatsApp</h1>
<p>Escritório do Dr. Alvimar de Castro (advocacia)</p>

<p>Esta política explica como funciona o atendimento automático do escritório pelo WhatsApp, feito pelo
assistente virtual Jarvis, e o que acontece com os dados de quem entra em contato.</p>

<h2>1. Quais dados recebemos</h2>
<p>Quando você manda mensagem para o número do escritório, o sistema recebe:</p>
<ul>
  <li>o seu número de telefone e o nome do seu perfil no WhatsApp;</li>
  <li>o conteúdo das mensagens de texto;</li>
  <li>áudios, fotos e documentos em PDF que você enviar.</li>
</ul>

<h2>2. Para que usamos os dados</h2>
<ul>
  <li>Responder às suas mensagens e fazer a triagem inicial do seu caso.</li>
  <li>Entender áudios, fotos e documentos: os áudios são transcritos em texto, e fotos e PDFs são lidos
      para identificar o tipo de documento e as informações importantes do caso.</li>
  <li>Enviar ao advogado responsável, pelo WhatsApp dele, um resumo do atendimento, com o seu nome e
      contato, os fatos relatados e os documentos recebidos ou pendentes.</li>
</ul>

<h2>3. Serviços de terceiros que processam os dados</h2>
<ul>
  <li><strong>WhatsApp Business (Meta):</strong> as mensagens chegam e são enviadas pela API oficial do
      WhatsApp, da Meta. Os arquivos que você manda são baixados dos servidores da Meta para serem lidos.</li>
  <li><strong>Gemini (Google):</strong> o texto das mensagens, o histórico recente da conversa e os áudios,
      fotos e PDFs são enviados à inteligência artificial Gemini, do Google, para transcrever áudios, ler
      documentos e gerar as respostas.</li>
  <li><strong>Render:</strong> empresa de hospedagem onde o sistema e o banco de dados do atendimento
      funcionam.</li>
</ul>
<p>Esses serviços tratam os dados conforme as suas próprias políticas de privacidade.</p>

<h2>4. Por quanto tempo guardamos</h2>
<ul>
  <li>O histórico da conversa (as últimas mensagens, as transcrições dos áudios, o resultado da leitura dos
      documentos e as respostas do assistente) fica guardado por até 24 horas desde a última mensagem.
      Depois disso, ele é descartado e é apagado do banco de dados na limpeza automática que o sistema faz
      sempre que recebe uma nova mensagem.</li>
  <li>Os arquivos de áudio, foto e PDF não são guardados pelo sistema: eles são lidos e só o texto
      resultante entra no histórico.</li>
  <li>O resumo enviado ao advogado fica no WhatsApp do advogado, para o acompanhamento do seu caso.</li>
  <li>Os registros técnicos do servidor, usados para corrigir falhas, podem conter o número de telefone.</li>
</ul>

<h2>5. O que não fazemos</h2>
<ul>
  <li>Não vendemos nem compartilhamos os seus dados para publicidade.</li>
  <li>O assistente não informa valores de honorários: esse assunto é tratado diretamente pelo advogado.</li>
</ul>

<h2>6. Seus direitos e exclusão dos dados</h2>
<p>Pela Lei Geral de Proteção de Dados (Lei 13.709/2018), você pode pedir acesso, correção ou exclusão dos
seus dados. Para pedir a exclusão:</p>
<ul>
  <li><strong>Pelo próprio WhatsApp:</strong> envie a mensagem <strong>#reiniciar</strong> para o número do
      escritório. O histórico da sua conversa é apagado na hora.</li>
  <li><strong>Por e-mail:</strong> escreva para
      <a href="mailto:alvimcastro17@gmail.com">alvimcastro17@gmail.com</a> com o assunto
      "Exclusão de dados", informando o número de telefone usado no WhatsApp. Por esse canal também é possível
      pedir a exclusão do resumo enviado ao advogado.</li>
</ul>

<h2>7. Contato</h2>
<p>Dúvidas sobre esta política: <a href="mailto:alvimcastro17@gmail.com">alvimcastro17@gmail.com</a>.</p>
</body>
</html>
"""

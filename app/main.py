"""Jarvis WhatsApp: conexao direta Meta (WhatsApp Cloud API) -> Gemini, sem intermediario."""
import hashlib, hmac, logging, os, re, time, traceback
from pathlib import Path
from collections import deque

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from google import genai
from google.genai import types

from app.prompt import montar_prompt
from app import memoria
from app.privacidade import HTML as HTML_PRIVACIDADE

log = logging.getLogger("jarvis")
logging.basicConfig(level=logging.INFO)

TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN", "")
PHONE_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "")
VERIFY = os.environ.get("WHATSAPP_VERIFY_TOKEN", "jarvis")
APP_SECRET = os.environ.get("META_APP_SECRET", "")  # opcional: valida assinatura da Meta
ADVOGADO = os.environ.get("ADVOGADO_WHATSAPP", "")  # numero que recebe os resumos, ex. 5531999999999
MODELO = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
GRAPH = "https://graph.facebook.com/v21.0"
TEXTO_APRESENTACAO = os.environ.get(
    "JARVIS_TEXTO", "Olá! Eu sou a Ária, assistente virtual do doutor Alvimar. Estou aqui para te ouvir. "
    "Me diga o seu nome e como posso te ajudar?")
# Audio de apresentacao da Aria, enviado so na primeira mensagem de cada cliente (mp3; link ou arquivo do repositorio)
AUDIO_APRESENTACAO = os.environ.get(
    "JARVIS_AUDIO_URL",
    str(Path(__file__).resolve().parent.parent / "audios" / "apresentacao-aria.mp3"))

# Resposta de Feliz Natal / Ano Novo: audio do Jarvis com musica + o mesmo texto, uma vez por contato
AUDIO_NATAL = os.environ.get(
    "JARVIS_AUDIO_NATAL_URL",
    str(Path(__file__).resolve().parent.parent / "audios" / "natal-ano-novo.mp3"))
TEXTO_NATAL = ("Olá! Aqui é a Ária, assistente do Dr. Alvimar. Agradecemos a sua confiança ao longo deste ano, "
               "e estaremos juntos em 2027! Desejamos a você e à sua família um Feliz Natal e um próspero Ano Novo! 🎄✨")
NATAL_ATE = os.environ.get("JARVIS_NATAL_ATE", "2027-01-10")  # depois desta data a resposta automatica para
FELICITACAO = re.compile(r"feliz\s+natal|boas\s+festas|feliz\s+(ano\s+novo|20\d\d)|pr[oó]spero\s+ano|"
                         r"[oó]timo\s+natal|bom\s+natal|santo\s+natal|ano\s+novo\s+(aben[cç]oado|de\s+paz)", re.I)
MARCA_NATAL = "(audio de Natal enviado)"
# Resposta a felicitacao que o Dr. Alvimar ja mandou ("pra voce tambem", "igualmente"): so agradece
RETRIBUICAO = re.compile(r"tamb[eé]m|igualmente|pra\s+voc[eê]|para\s+voc[eê]|pro\s+senhor|para\s+o\s+senhor|"
                         r"\bvc\s+tb\b|\btb\b|\btbm\b|obrigad", re.I)
TEXTO_AGRADECE = os.environ.get("JARVIS_TEXTO_AGRADECE", "Muito obrigada! 😊")


def e_retribuicao(texto: str) -> bool:
    """Felicitacao de volta, ex.: "Feliz Natal pra voce tambem!", "Igualmente, boas festas"."""
    corpo = re.sub(r"^\(audio do cliente, transcrito\):\s*", "", texto).strip()
    return e_felicitacao(texto) and bool(RETRIBUICAO.search(corpo))


def e_felicitacao(texto: str) -> bool:
    """Mensagem curta de felicitacao de fim de ano (nao pega pedido juridico que so cite o Natal)."""
    corpo = re.sub(r"^\(audio do cliente, transcrito\):\s*", "", texto).strip()
    return (time.strftime("%Y-%m-%d") <= NATAL_ATE and len(corpo) <= 250
            and bool(FELICITACAO.search(corpo)))


PROMPT = montar_prompt()
gemini = genai.Client(api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
# Quando o advogado responde pelo app do celular (coexistencia), o Jarvis pausa nesse cliente
PAUSA_MIN = float(os.environ.get("PAUSA_MINUTOS", "60"))
MARCA = re.compile(r"\(o advogado respondeu pessoalmente pelo celular @(\d+)\)")


def ultima_intervencao(numero: str) -> float:
    """Horario da ultima resposta manual do advogado (fica gravado na memoria de 24h)."""
    for m in reversed(memoria.carregar(numero)):
        if m["role"] == "model":
            if "(o advogado devolveu a conversa ao Jarvis" in m["text"]:
                return 0.0
            achou = MARCA.search(m["text"])
            if achou:
                return float(achou.group(1))
    return 0.0
vistos: deque = deque(maxlen=500)  # evita responder 2x a mesma mensagem (a Meta reenvia)
RESUMO = re.compile(r"\[RESUMO_ADVOGADO\](.*?)\[/RESUMO_ADVOGADO\]", re.S)

app = FastAPI(title="Jarvis WhatsApp")


@app.get("/privacidade", response_class=HTMLResponse)
def privacidade():
    return HTML_PRIVACIDADE


@app.get("/health")
def health():
    # ultimos erros sem numeros de telefone nem tokens, para diagnostico rapido
    erros = [re.sub(r"\d{8,}", "***", re.sub(r"(EAA|AIza)[\w-]+", "***", e))[:300]
             for e in list(ultimos_erros)[-5:]]
    return {"ok": True, "modelo": MODELO, "memoria_24h": memoria._ok, "ultimos_erros": erros}


@app.get("/webhook")
def verificar(request: Request):
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == VERIFY:
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(403)


def gerar(**kw):
    """Chama o Gemini com ate 4 tentativas (o Gemini as vezes da 503 por excesso de demanda)."""
    for tentativa in range(4):
        try:
            return gemini.models.generate_content(model=MODELO, **kw)
        except Exception as e:
            temporario = getattr(e, "code", None) in (429, 500, 502, 503, 504)
            if not temporario or tentativa == 3:
                raise
            log.warning("Gemini indisponivel (%s), tentando de novo", getattr(e, "code", e))
            time.sleep(2 * (tentativa + 1))


def responder_ia(numero: str, nome: str, texto: str) -> str:
    memoria.adicionar(numero, "user", f"[{nome}] {texto}" if nome else texto)
    h = [types.Content(role=m["role"], parts=[types.Part(text=m["text"])]) for m in memoria.carregar(numero)]
    r = gerar(
        contents=h,
        config=types.GenerateContentConfig(system_instruction=PROMPT, temperature=0.2),
    )
    saida = (r.text or "").strip()
    memoria.adicionar(numero, "model", saida)
    return saida


async def enviar(numero: str, texto: str):
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(f"{GRAPH}/{PHONE_ID}/messages",
                         headers={"Authorization": f"Bearer {TOKEN}"},
                         json={"messaging_product": "whatsapp", "to": numero,
                               "type": "text", "text": {"body": texto[:4096]}})
        if r.status_code >= 400:
            _erro(f"Falha ao enviar texto para {numero}: {r.text}")
        else:
            log.info("Resposta de texto aceita pela Meta para %s", _mascara(numero))


_audio_media_ids: dict[str, str] = {}
ultimos_erros: deque = deque(maxlen=20)  # visiveis em /debug?token=WHATSAPP_VERIFY_TOKEN


def _mascara(numero) -> str:
    """Telefone escondido: so os 4 ultimos digitos."""
    n = re.sub(r"\D", "", str(numero or ""))
    return f"***{n[-4:]}" if n else "***"


def _erro(txt: str):
    log.error(txt)
    ultimos_erros.append(f"{time.strftime('%d/%m %H:%M:%S')} {txt[:500]}")


async def _subir_audio(link: str) -> str | None:
    """Baixa o mp3 e sobe para a Meta uma vez; reaproveita o media_id."""
    if link in _audio_media_ids:
        return _audio_media_ids[link]
    async with httpx.AsyncClient(timeout=60, follow_redirects=True) as c:
        if link.startswith("http"):
            a = await c.get(link)
            if a.status_code >= 400:
                _erro(f"Falha ao baixar audio ({a.status_code})")
                return None
            conteudo = a.content
        else:
            conteudo = Path(link).read_bytes()  # arquivo do proprio repositorio (pasta audios/)
        r = await c.post(f"{GRAPH}/{PHONE_ID}/media",
                         headers={"Authorization": f"Bearer {TOKEN}"},
                         data={"messaging_product": "whatsapp", "type": "audio/mpeg"},
                         files={"file": ("jarvis.mp3", conteudo, "audio/mpeg")})
        if r.status_code >= 400:
            _erro(f"Falha ao subir audio para a Meta: {r.text}")
            return None
        _audio_media_ids[link] = r.json().get("id")
        return _audio_media_ids[link]


async def enviar_audio(numero: str, link: str) -> bool:
    try:
        mid = await _subir_audio(link)
        if not mid and not link.startswith("http"):
            return False
        audio = {"id": mid} if mid else {"link": link}
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(f"{GRAPH}/{PHONE_ID}/messages",
                             headers={"Authorization": f"Bearer {TOKEN}"},
                             json={"messaging_product": "whatsapp", "to": numero,
                                   "type": "audio", "audio": audio})
        if r.status_code >= 400:
            _erro(f"Falha ao enviar audio para {numero}: {r.text}")
            return False
        log.info("Resposta de audio aceita pela Meta para %s", _mascara(numero))
        return True
    except Exception as e:
        _erro(f"Erro no envio do audio para {numero}: {e!r}")
        return False


@app.get("/debug")
def debug(token: str = ""):
    if token != VERIFY:
        raise HTTPException(403)
    return {"erros": list(ultimos_erros), "audio_media_ids": _audio_media_ids}


async def baixar_midia(media_id: str) -> tuple[bytes, str]:
    """Baixa um arquivo do WhatsApp (2 passos: pega a URL, depois o conteudo)."""
    h = {"Authorization": f"Bearer {TOKEN}"}
    async with httpx.AsyncClient(timeout=60) as c:
        info = (await c.get(f"{GRAPH}/{media_id}", headers=h)).raise_for_status().json()
        arq = (await c.get(info["url"], headers=h)).raise_for_status()
        return arq.content, info.get("mime_type", "audio/ogg").split(";")[0]


def transcrever(audio: bytes, mime: str) -> str:
    r = gerar(
        contents=[types.Part.from_bytes(data=audio, mime_type=mime),
                  "Transcreva este audio em portugues, palavra por palavra. "
                  "Responda so com a transcricao. Se nao houver fala, responda: (audio sem fala)"],
    )
    return (r.text or "").strip()


def ler_documento(dados: bytes, mime: str) -> str:
    r = gerar(
        contents=[types.Part.from_bytes(data=dados, mime_type=mime),
                  "Se a imagem for so um cartao ou mensagem de felicitacao de fim de ano (Feliz Natal, "
                  "Boas Festas, Feliz Ano Novo), sem documento de caso, responda exatamente: CARTAO_FESTAS. "
                  "Caso contrario: voce e assistente de um escritorio de advocacia (criminal e trabalhista). "
                  "Diga em 1 linha que documento e este (ex.: RG, CTPS, extrato FGTS, contracheque, "
                  "TRCT, mandado, nota de culpa, boletim de ocorrencia, print de conversa, comprovante PIX). "
                  "Depois liste os dados importantes para o caso (nomes, CPF, datas, valores, numero do "
                  "processo, empresa, cargo, crime). Se estiver ilegivel, diga que esta ilegivel. Seja breve."],
    )
    return (r.text or "").strip()


async def converter(msg: dict) -> str:
    t = msg.get("type")
    if t == "audio":
        try:
            audio, mime = await baixar_midia(msg["audio"]["id"])
            return f"(audio do cliente, transcrito): {transcrever(audio, mime)}"
        except Exception:
            log.exception("Falha ao transcrever audio")
            return "(cliente enviou um audio que nao consegui ouvir; peca para escrever ou reenviar)"
    if t == "text":
        return msg["text"]["body"]
    if t in ("image", "document"):
        m = msg[t]
        leg = m.get("caption", "")
        nome = m.get("filename", "")
        try:
            dados, mime = await baixar_midia(m["id"])
            if not (mime.startswith("image/") or mime == "application/pdf"):
                return f"(cliente enviou o arquivo {nome or mime}; formato que nao consigo abrir, peca PDF ou foto)"
            leitura = ler_documento(dados, mime)
            if "CARTAO_FESTAS" in leitura:
                return f"(cliente enviou um cartão de Feliz Natal e Ano Novo{', legenda: ' + leg if leg else ''})"
            return (f"(cliente enviou {'foto' if t == 'image' else 'documento ' + nome}"
                    f"{', legenda: ' + leg if leg else ''}. Conteudo lido): {leitura}")
        except Exception:
            log.exception("Falha ao ler documento")
            return "(cliente enviou um arquivo que nao consegui abrir; peca para reenviar em PDF ou foto nitida)"
    if t == "video":
        leg = msg.get(t, {}).get("caption", "")
        return f"(cliente enviou {t}{' com legenda: ' + leg if leg else ''})"
    return f"(mensagem do tipo {t})"


@app.post("/webhook")
async def receber(request: Request):
    try:
        return await _receber(request)
    except HTTPException:
        raise
    except Exception as e:
        log.exception("Erro ao processar mensagem")
        _erro(f"Erro ao processar mensagem: {e!r}"[:300])
        return {"ok": True}


async def _receber(request: Request):
    corpo = await request.body()
    if APP_SECRET:
        assinatura = request.headers.get("x-hub-signature-256", "")
        esperado = "sha256=" + hmac.new(APP_SECRET.encode(), corpo, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(assinatura, esperado):
            raise HTTPException(403)
    dados = await request.json()
    for entry in dados.get("entry", []):
        for ch in entry.get("changes", []):
            v = ch.get("value", {})
            if ch.get("field") == "smb_message_echoes":
                for e in v.get("message_echoes", []):
                    cliente = e.get("to")
                    corpo = (e.get("text") or {}).get("body", "").strip().lower() if e.get("type") == "text" else ""
                    if cliente and corpo == "#retomar":
                        memoria.adicionar(cliente, "model", "(o advogado devolveu a conversa ao Jarvis @0)")
                        log.info("Advogado devolveu %s ao Jarvis", cliente)
                        continue
                    if cliente and corpo == "#reiniciar":
                        memoria.limpar(cliente)
                        log.info("Advogado reiniciou a conversa com %s", cliente)
                        continue
                    if cliente:
                        memoria.adicionar(cliente, "model",
                                          f"(o advogado respondeu pessoalmente pelo celular @{int(time.time())})")
                        log.info("Advogado assumiu a conversa com %s; Jarvis pausado", cliente)
                continue
            for st in v.get("statuses", []):
                destino = _mascara(st.get("recipient_id"))
                log.info("Status %s recebido para %s", st.get("status"), destino)
                if st.get("status") == "failed":
                    for er in st.get("errors") or [{}]:
                        detalhe = (er.get("error_data") or {}).get("details", "")
                        _erro(f"Entrega falhou para {destino}: codigo {er.get('code')} - "
                              f"{er.get('title') or er.get('message', '')}"
                              f"{' (' + detalhe + ')' if detalhe else ''}")
            nomes = {c["wa_id"]: c.get("profile", {}).get("name", "") for c in v.get("contacts", [])}
            for msg in v.get("messages", []):
                if msg["id"] in vistos:
                    continue
                vistos.append(msg["id"])
                numero = msg["from"]
                if msg.get("type") == "text" and msg["text"]["body"].strip().lower() == "#reiniciar":
                    memoria.limpar(numero)  # comando de teste: apaga a conversa deste numero
                    await enviar(numero, "Conversa reiniciada. Mande uma nova mensagem para testar.")
                    continue
                texto_msg = await converter(msg)
                historico = memoria.carregar(numero)
                if e_felicitacao(texto_msg):
                    nome = nomes.get(numero, "")
                    ja_natal = any(MARCA_NATAL in str(h) for h in historico)
                    advogado_falou = any("o advogado respondeu pessoalmente" in str(h) for h in historico)
                    pausado = time.time() - ultima_intervencao(numero) < PAUSA_MIN * 60
                    memoria.adicionar(numero, "user", f"[{nome}] {texto_msg}" if nome else texto_msg)
                    if e_retribuicao(texto_msg) or ja_natal or advogado_falou or pausado:
                        # a mensagem de fim de ano ja foi enviada (pelo Jarvis ou pelo Dr. Alvimar): so agradece
                        memoria.adicionar(numero, "model", TEXTO_AGRADECE)
                        await enviar(numero, TEXTO_AGRADECE)
                    elif AUDIO_NATAL:
                        memoria.adicionar(numero, "model", f"{MARCA_NATAL} {TEXTO_NATAL}")
                        await enviar_audio(numero, AUDIO_NATAL)
                        await enviar(numero, TEXTO_NATAL)
                    continue
                if time.time() - ultima_intervencao(numero) < PAUSA_MIN * 60:
                    # advogado esta atendendo: so registra, nao responde
                    log.info("Mensagem de %s ignorada: Jarvis pausado (advogado respondeu pelo celular)",
                             _mascara(numero))
                    memoria.adicionar(numero, "user", texto_msg)
                    continue
                primeira = len(historico) == 0
                corpo_msg = re.sub(r"^\(audio do cliente, transcrito\):\s*", "", texto_msg)
                completa = len(re.findall(r"\w+", corpo_msg)) >= 8 and not corpo_msg.startswith("(")
                if primeira and completa:
                    # Primeiro contato ja explicando o caso: responde direto, sem o audio de apresentacao
                    texto_msg = "(primeiro contato: a apresentacao NAO foi enviada) " + texto_msg
                elif primeira and AUDIO_APRESENTACAO:
                    # Primeiro contato (ou mais de 24h sem falar): responde SO com o audio do Jarvis
                    texto = texto_msg
                    nome = nomes.get(numero, "")
                    memoria.adicionar(numero, "user", f"[{nome}] {texto}" if nome else texto)
                    memoria.adicionar(numero, "model",
                        "(audio e texto enviados) " + TEXTO_APRESENTACAO)
                    await enviar_audio(numero, AUDIO_APRESENTACAO)
                    await enviar(numero, TEXTO_APRESENTACAO)
                    continue
                try:
                    saida = responder_ia(numero, nomes.get(numero, ""), texto_msg)
                except Exception:
                    log.exception("Erro no Gemini")
                    _erro(f"Erro no Gemini: {traceback.format_exc(limit=1)[-250:]}")
                    saida = "Recebi sua mensagem! Ja te respondo em instantes."
                resumo = RESUMO.search(saida)
                cliente = RESUMO.sub("", saida).strip()
                if cliente:
                    await enviar(numero, cliente)
                if resumo and ADVOGADO:
                    await enviar(ADVOGADO, f"📋 Resumo Ária ({numero}):\n{resumo.group(1).strip()}")
    return {"ok": True}

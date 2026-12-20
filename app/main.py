"""Jarvis WhatsApp: conexao direta Meta (WhatsApp Cloud API) -> Gemini, sem intermediario."""
import hashlib, hmac, logging, os, re, time
from collections import defaultdict, deque

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from google import genai
from google.genai import types

from app.prompt import montar_prompt

log = logging.getLogger("jarvis")
logging.basicConfig(level=logging.INFO)

TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN", "")
PHONE_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "")
VERIFY = os.environ.get("WHATSAPP_VERIFY_TOKEN", "jarvis")
APP_SECRET = os.environ.get("META_APP_SECRET", "")  # opcional: valida assinatura da Meta
ADVOGADO = os.environ.get("ADVOGADO_WHATSAPP", "")  # numero que recebe os resumos, ex. 5531999999999
MODELO = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
GRAPH = "https://graph.facebook.com/v21.0"

PROMPT = montar_prompt()
gemini = genai.Client(api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
historico: dict[str, deque] = defaultdict(lambda: deque(maxlen=30))  # memoria por cliente
vistos: deque = deque(maxlen=500)  # evita responder 2x a mesma mensagem (a Meta reenvia)
RESUMO = re.compile(r"\[RESUMO_ADVOGADO\](.*?)\[/RESUMO_ADVOGADO\]", re.S)

app = FastAPI(title="Jarvis WhatsApp")


@app.get("/health")
def health():
    return {"ok": True, "modelo": MODELO}


@app.get("/webhook")
def verificar(request: Request):
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == VERIFY:
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(403)


def responder_ia(numero: str, nome: str, texto: str) -> str:
    h = historico[numero]
    h.append(types.Content(role="user", parts=[types.Part(text=f"[{nome}] {texto}" if nome else texto)]))
    r = gemini.models.generate_content(
        model=MODELO, contents=list(h),
        config=types.GenerateContentConfig(system_instruction=PROMPT, temperature=0.4),
    )
    saida = (r.text or "").strip()
    h.append(types.Content(role="model", parts=[types.Part(text=saida)]))
    return saida


async def enviar(numero: str, texto: str):
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(f"{GRAPH}/{PHONE_ID}/messages",
                         headers={"Authorization": f"Bearer {TOKEN}"},
                         json={"messaging_product": "whatsapp", "to": numero,
                               "type": "text", "text": {"body": texto[:4096]}})
        if r.status_code >= 400:
            log.error("Falha ao enviar para %s: %s", numero, r.text)


async def baixar_midia(media_id: str) -> tuple[bytes, str]:
    """Baixa um arquivo do WhatsApp (2 passos: pega a URL, depois o conteudo)."""
    h = {"Authorization": f"Bearer {TOKEN}"}
    async with httpx.AsyncClient(timeout=60) as c:
        info = (await c.get(f"{GRAPH}/{media_id}", headers=h)).raise_for_status().json()
        arq = (await c.get(info["url"], headers=h)).raise_for_status()
        return arq.content, info.get("mime_type", "audio/ogg").split(";")[0]


def transcrever(audio: bytes, mime: str) -> str:
    r = gemini.models.generate_content(
        model=MODELO,
        contents=[types.Part.from_bytes(data=audio, mime_type=mime),
                  "Transcreva este audio em portugues, palavra por palavra. "
                  "Responda so com a transcricao. Se nao houver fala, responda: (audio sem fala)"],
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
    if t in ("image", "document", "video"):
        leg = msg.get(t, {}).get("caption", "")
        return f"(cliente enviou {t}{' com legenda: ' + leg if leg else ''})"
    return f"(mensagem do tipo {t})"


@app.post("/webhook")
async def receber(request: Request):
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
            nomes = {c["wa_id"]: c.get("profile", {}).get("name", "") for c in v.get("contacts", [])}
            for msg in v.get("messages", []):
                if msg["id"] in vistos:
                    continue
                vistos.append(msg["id"])
                numero = msg["from"]
                try:
                    saida = responder_ia(numero, nomes.get(numero, ""), await converter(msg))
                except Exception:
                    log.exception("Erro no Gemini")
                    saida = "Recebi sua mensagem! Ja te respondo em instantes."
                resumo = RESUMO.search(saida)
                cliente = RESUMO.sub("", saida).strip()
                if cliente:
                    await enviar(numero, cliente)
                if resumo and ADVOGADO:
                    await enviar(ADVOGADO, f"📋 Resumo Jarvis ({numero}):\n{resumo.group(1).strip()}")
    return {"ok": True}

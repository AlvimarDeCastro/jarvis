"""Historico das conversas por 24h desde a ultima mensagem (Postgres via DATABASE_URL).
Sem banco, cai para memoria temporaria (se perde quando o servidor reinicia)."""
import json, logging, os, time
from collections import defaultdict

log = logging.getLogger("jarvis.memoria")
URL = os.environ.get("DATABASE_URL", "")
HORAS = float(os.environ.get("MEMORIA_HORAS", "24"))
MAX = 30
_mem: dict[str, tuple[float, list]] = defaultdict(lambda: (0.0, []))
_ok = False

if URL:
    try:
        import psycopg
        with psycopg.connect(URL, autocommit=True) as c:
            c.execute("""CREATE TABLE IF NOT EXISTS conversas (
                numero TEXT PRIMARY KEY, mensagens JSONB NOT NULL DEFAULT '[]',
                atualizado TIMESTAMPTZ NOT NULL DEFAULT now())""")
        _ok = True
        log.info("Memoria persistente ativa (%sh)", HORAS)
    except Exception:
        log.exception("Banco indisponivel; usando memoria temporaria")


def carregar(numero: str) -> list[dict]:
    """Mensagens das ultimas HORAS: lista de {"role": "user"|"model", "text": ...}."""
    if _ok:
        try:
            with psycopg.connect(URL, autocommit=True) as c:
                c.execute("DELETE FROM conversas WHERE atualizado < now() - make_interval(secs => %s)",
                          (HORAS * 3600,))
                r = c.execute("SELECT mensagens FROM conversas WHERE numero=%s", (numero,)).fetchone()
                return list(r[0]) if r else []
        except Exception:
            log.exception("Falha ao ler historico")
    t, msgs = _mem[numero]
    return msgs if time.time() - t < HORAS * 3600 else []


def adicionar(numero: str, role: str, text: str):
    item = {"role": role, "text": text}
    _mem[numero] = (time.time(), (carregar_mem(numero) + [item])[-MAX:])
    if _ok:
        try:
            with psycopg.connect(URL, autocommit=True) as c:
                c.execute("""INSERT INTO conversas (numero, mensagens) VALUES (%s, %s::jsonb)
                    ON CONFLICT (numero) DO UPDATE SET
                      mensagens = (SELECT COALESCE(jsonb_agg(e ORDER BY i), '[]'::jsonb) FROM (
                        SELECT e, i FROM jsonb_array_elements(conversas.mensagens || EXCLUDED.mensagens)
                          WITH ORDINALITY AS t(e, i) ORDER BY i DESC LIMIT %s) s),
                      atualizado = now()""", (numero, json.dumps([item]), MAX))
        except Exception:
            log.exception("Falha ao gravar historico")


def carregar_mem(numero: str) -> list:
    t, msgs = _mem[numero]
    return msgs if time.time() - t < HORAS * 3600 else []


def limpar(numero: str):
    _mem.pop(numero, None)
    if _ok:
        try:
            with psycopg.connect(URL, autocommit=True) as c:
                c.execute("DELETE FROM conversas WHERE numero=%s", (numero,))
        except Exception:
            log.exception("Falha ao limpar historico")

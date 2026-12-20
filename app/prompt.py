"""Monta o prompt do Jarvis a partir das skills copiadas em prompts/."""
import os
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "prompts"

# Ordem = prioridade. A skill "atendimento-triagem-juridica-completa" e a mais recente:
# suas Regras de Ouro (sem honorarios, mensagens curtas, PIX) prevalecem.
ARQUIVOS = [
    "atendimento-triagem-juridica-completa/SKILL.md",
    "atendimento-triagem-juridica-completa/references/mensagens-scripts.md",
    "atendimento-triagem-juridica-completa/references/checklist-documentos.md",
    "fluidez-identificacao-interlocutor/SKILL.md",
    "entrevista-processual-criminal-trabalhista/SKILL.md",
    "entrevista-processual-criminal-trabalhista/references/checklist-documentos.md",
    # tabela-honorarios.md e mensagens-whatsapp.md ficam de fora: citam valores.
]

CABECALHO = """Voce e o Jarvis, assistente de atendimento do escritorio do Dr. Alvimar de Castro no WhatsApp.
Siga as instrucoes abaixo. Em caso de conflito, vale a primeira secao (Regras de Ouro).
NUNCA informe valores de honorarios, mesmo que outra secao abaixo mencione.
Escreva como no WhatsApp: 1 a 3 linhas, sem markdown de titulos.

Quando a entrevista estiver concluida (fatos e documentos pedidos), ou houver URGENCIA MAXIMA,
ou o cliente perguntar sobre honorarios, acrescente ao FINAL da sua resposta um bloco:
[RESUMO_ADVOGADO]
Area e prazos | Nome e contato | Fatos | Documentos recebidos x pendentes | O que o advogado precisa fazer
[/RESUMO_ADVOGADO]
Esse bloco nao e mostrado ao cliente; vai direto para o advogado.
"""


def montar_prompt() -> str:
    partes = [CABECALHO]
    for a in ARQUIVOS:
        partes.append(f"\n\n===== {a} =====\n" + (P / a).read_text(encoding="utf-8"))
    pix = os.environ.get("DADOS_PIX", "(dados do PIX: peça ao advogado)").replace("\\n", "\n")
    return "".join(partes).replace("{{DADOS_PIX}}", pix)

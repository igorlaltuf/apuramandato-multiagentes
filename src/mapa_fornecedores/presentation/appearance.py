"""Identidade visual do Apura Cota e acompanhamento dos eventos do grafo."""

from html import escape

from mapa_fornecedores.presentation.history import AGENTS

STYLES = """
<style>
:root {color-scheme:light;}
.stApp {background:#f6f5ef;color:#182c27;}
[data-testid="stMainBlockContainer"] {max-width:1180px;padding-top:3.5rem;padding-bottom:4rem;}
[data-testid="stHeader"] {background:#f6f5ef;}
h1,h2,h3 {color:#182c27;letter-spacing:-.035em;}
.brand {display:flex;align-items:center;gap:12px;font-size:23px;font-weight:800;letter-spacing:-1px;}
.brand-mark {background:#194b39;color:#dcf58c;width:39px;height:39px;display:grid;place-items:center;border-radius:11px;font-family:monospace;}
.search-hero {margin:42px 0 20px;max-width:780px;}
.search-hero .eyebrow {font:12px monospace;letter-spacing:1.8px;color:#537944;text-transform:uppercase;}
.search-hero h1 {font-size:clamp(35px,5vw,58px);line-height:1.08;margin:14px 0;font-weight:750;}
.search-hero h1 span {color:#537944;}
.search-hero p {color:#59645b;font-size:17px;line-height:1.6;}
[data-testid="stChatInput"] {background:#fffef8;border:1px solid #94a489;border-radius:16px;}
[data-testid="stChatInput"] textarea {background:#fffef8;color:#182c27;font-size:16px;}
[data-testid="stChatInput"] textarea::placeholder {color:#596b5a;opacity:1;}
[data-testid="stChatInputSubmitButton"] {color:#194b39;}
[data-testid="stCaptionContainer"] {color:#586650;}
[data-testid="stChatMessage"] {background:#eaece3;border:1px solid #d7ddce;border-radius:14px;}
[data-testid="stExpander"] {border-color:#d7ddce;}
[data-testid="stExpander"] summary {color:#244b38;}
.stApp a {color:#285b3e;}
.agent-working {display:flex;align-items:center;gap:24px;padding:28px;margin:26px 0;background:#eaece3;border:1px solid #d2dccb;border-radius:20px;}
.agent-face {flex-shrink:0;width:82px;height:82px;display:grid;place-items:center;font-size:44px;background:#f6f5ef;border:2px solid #b7c8ab;border-radius:50%;animation:agent-bob 1.8s ease-in-out infinite;}
.agent-bubble {position:relative;background:#fffef8;border:1px solid #c5d1bb;border-radius:16px;padding:18px 22px;max-width:710px;}
.agent-bubble:before {content:"";position:absolute;left:-9px;top:31px;width:16px;height:16px;background:#fffef8;border-left:1px solid #c5d1bb;border-bottom:1px solid #c5d1bb;transform:rotate(45deg);}
.agent-name {font-weight:700;color:#194b39;font-size:15px;}
.agent-bubble p {margin:8px 0 0;color:#334c3d;line-height:1.6;font-size:16px;}
.working-dots {display:inline-flex;gap:4px;margin-left:9px;vertical-align:middle;}
.working-dots i {width:5px;height:5px;background:#537944;border-radius:50%;animation:agent-dot 1.2s ease-in-out infinite;}
.working-dots i:nth-child(2) {animation-delay:.2s;}.working-dots i:nth-child(3) {animation-delay:.4s;}
@keyframes agent-bob {0%,100% {transform:translateY(0);}50% {transform:translateY(-7px);}}
@keyframes agent-dot {0%,80%,100% {opacity:.25;transform:translateY(0);}40% {opacity:1;transform:translateY(-3px);}}
@media (prefers-reduced-motion:reduce) {.agent-face,.working-dots i {animation:none;}}
@media(max-width:600px) {
 [data-testid="stMainBlockContainer"] {padding-top:4.5rem;padding-left:1.1rem;padding-right:1.1rem;}
 .search-hero {margin-top:28px;}.search-hero p {font-size:15px;}
 .agent-working {gap:14px;padding:18px 12px;align-items:flex-start;}
 .agent-face {width:52px;height:52px;font-size:30px;}.agent-bubble {padding:14px;}
 .agent-bubble p {font-size:14px;}
}
</style>
"""

WORK = {
    "supervisor": "Estou organizando sua pergunta e definindo o próximo passo da apuração.",
    "analyst": "Estou calculando os pagamentos e ordenando os fornecedores no recorte da pesquisa.",
    "researcher": "Estou pesquisando os fornecedores nas bases cadastrais, de sanções, ambientais e de dívida ativa, além das referências normativas.",
    "editor": "Estou reunindo os achados, as ligações e as fontes em um dossiê.",
    "auditor": "Estou conferindo os números, as evidências e se o dossiê responde ao que você perguntou.",
    "consensus": "Estamos comparando os pareceres para definir a prioridade de apuração de cada achado.",
}


def activity_after(event: dict) -> str | None:
    """Updates são emitidos após o nó: supervisor.next identifica quem começa agora."""
    if "__interrupt__" in event:
        return None
    for node, update in event.items():
        if not isinstance(update, dict):
            continue
        if update.get("error") or update.get("status") in {"blocked", "clarification_required", "failed"}:
            return None
        if node == "supervisor":
            target = update.get("next")
            return target if target in WORK else None
        if node == "router":
            return "supervisor" if update.get("status") == "running" else None
        if node == "failed":
            return None
        if node in {"analyst", "researcher", "editor", "auditor", "consensus", "blackboard"}:
            return "supervisor"
    return None


def working_html(agent: str) -> str:
    avatar, name = AGENTS[agent]
    return (
        '<div class="agent-working" role="status" aria-live="polite">'
        f'<div class="agent-face" aria-hidden="true">{avatar}</div>'
        f'<div class="agent-bubble"><div class="agent-name">{escape(name)}'
        '<span class="working-dots" aria-hidden="true"><i></i><i></i><i></i></span></div>'
        f"<p>{escape(WORK[agent])}</p></div></div>"
    )

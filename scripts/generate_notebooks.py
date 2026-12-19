import sys
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
common = """from pathlib import Path
import json, tempfile, sqlite3
from mapa_fornecedores.settings import Settings
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Scope, Dossier, HumanDecision
from mapa_fornecedores.runtime import setup_sample, submit, run_next, state, resume
work = tempfile.TemporaryDirectory(prefix='mapa-notebook-')
settings = Settings(mode='dummy', data_dir=Path(work.name), sample_dir=Path('data/sample'))
setup_sample(settings)
store = Store(settings.database)
scope = Scope(years=[2024, 2025], deputy_id=101)
"""
notebooks = {
    "01_stategraph": (
        "Estado, persistência e histórico — Aula 1",
        [
            '''from langchain_core.tools import tool
from langgraph.checkpoint.sqlite import SqliteSaver
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.graphs.react import build_react, run_agent
@tool
def query_payments() -> dict:
    """Consulta pagamentos no recorte autorizado."""
    return analyze(store, scope)
with sqlite3.connect(settings.checkpoints, check_same_thread=False) as conn:
    graph = build_react(settings, [query_payments], checkpointer=SqliteSaver(conn))
    result = run_agent(graph, 'Mapeie fornecedores', config={'configurable':{'thread_id':'n1'}})
    print(graph.get_graph().draw_mermaid())
    print('Mensagens persistidas:', len(graph.get_state({'configurable':{'thread_id':'n1'}}).values['messages']))
with sqlite3.connect(settings.checkpoints, check_same_thread=False) as conn:
    reopened = build_react(settings, [query_payments], checkpointer=SqliteSaver(conn))
    assert reopened.get_state({'configurable':{'thread_id':'n1'}}).values
    assert not reopened.get_state({'configurable':{'thread_id':'other'}}).values
print('Retomada de estado e isolamento verificados em SQLite de arquivo.')'''
        ],
    ),
    "02_raciocinio": (
        "ReAct e Plan-and-Execute — Aula 2",
        [
            '''from langchain_core.tools import tool
from mapa_fornecedores.graphs.react import build_react, run_agent
from mapa_fornecedores.graphs.plan_execute import build_plan_execute
from mapa_fornecedores.domain.payments import analyze
@tool
def query_payments() -> dict:
    """Consulta evidências e totais do recorte."""
    return analyze(store, scope)
react = build_react(settings, [query_payments])
a = run_agent(react, 'Analise os fornecedores')['outputs'][-1]
plan = build_plan_execute(settings, {'analyze':lambda s:run_agent(react,s['instruction'])['outputs'][-1]})
b = plan.invoke({'instruction':'Analise os fornecedores'})
assert a['analysis'] == b['outputs'][-1]['analysis']
print({'ReAct':'ToolNode/tools_condition','Plan-and-Execute':b['completed'],'finish':b['finish_reason']})'''
        ],
    ),
    "03_supervisor": (
        "Supervisor, cooperação e checagem — Aula 3",
        [
            """submit(settings, 'n3', 'Mapeie fornecedores', scope)
events=[]
result=run_next(settings,'n3',on_event=events.append)
print('Etapas:',[list(e) for e in events])
print('Auditoria:',result['result']['verdict'])
print('Pausa:',result['status'])
assert result['status']=='awaiting_review'
from mapa_fornecedores.domain.dossier import verify
bad=Dossier.model_validate(result['result']['dossier'])
bad.profiles[0].total_cents += 1
print('Verificação cruzada do valor adulterado:',verify(store,bad,scope,'Mapeie fornecedores').model_dump())"""
        ],
    ),
    "04_interoperabilidade_governanca": (
        "A2A, checkpoint e fila — Aulas 4 e 5",
        [
            """submit(settings,'n4','Primeiro pedido',scope,request_id='one')
first=run_next(settings,'n4')
submit(settings,'n4','Segundo pedido',Scope(years=[2024],deputy_id=202),request_id='two')
assert run_next(settings,'n4')['status']=='awaiting_review'
dossier=Dossier.model_validate(first['result']['dossier'])
print('Esta é uma decisão AUTOMATIZADA de teste, não a evidência de revisão humana real.')
out=resume(settings,'n4',HumanDecision(action='reject',reviewer='Teste automatizado',dossier_hash=dossier.content_hash()))
print('Rejeição:',out['status'])
print('Próximo pedido:',run_next(settings,'n4')['request_id'])
import subprocess, sys
check = subprocess.run([sys.executable, '-m', 'pytest', '-q', 'tests/test_a2a.py'], capture_output=True, text=True)
print('Interoperabilidade A2A por HTTP, descoberta e negociação:')
print(check.stdout)
assert check.returncode == 0, check.stderr"""
        ],
    ),
    "05_producao_avaliacao": (
        "Infraestrutura, avaliação e monitoramento — Aula 6",
        [
            """from mapa_fornecedores.evaluation.offline import evaluate
out=evaluate(Path(work.name)/'evaluation')
print({k:v for k,v in out.items() if k!='records'})
print('Configuração de deployment disponível; imagem e produção pendentes. Teste HTTP local em entregaveis/.')
print('Pendentes: credenciais válidas, Supabase real, LangSmith e incidente na infraestrutura de produção.')"""
        ],
    ),
    "06_pattern_first": (
        "Blackboard, consenso, auditoria e AgentTool — Aulas 7 e 8",
        [
            """from mapa_fornecedores.graphs.workflow import build_workflow
initial={'instruction':'Mapeie fornecedores','scope':scope.model_dump()}
v2=build_workflow(settings,store,version='v2').invoke(initial,{'recursion_limit':80})
v3=build_workflow(settings,store,version='v3').invoke(initial,{'recursion_limit':80})
print('V2: depósito passivo; Blackboard:',v2.get('board'))
print('V3: fontes selecionadas a partir das lacunas:',v3['board']['attempted'])
print('Consenso dummy:',v3['consensus']['history'])
from comparisons.agents_sdk.component import langgraph_component, sdk_component_async
doc=v3['dossier']['profiles'][0]['cnpj']
a=langgraph_component(settings,store,scope,[doc])
b=await sdk_component_async(settings,store,scope,[doc])
assert set(a['research'])==set(b['research'])
print('Dois frameworks executados com modelos roteirizados; avaliação online permanece pendente.')"""
        ],
    ),
}
for name, (title, cells) in notebooks.items():
    if len(sys.argv) > 1 and name not in sys.argv[1:]:
        continue
    nb = nbf.v4.new_notebook(
        cells=[
            nbf.v4.new_markdown_cell(
                f"# {title}\n\nDemonstração **dummy**, dados sintéticos, sem chaves. Código principal no pacote `mapa_fornecedores`. Exemplos não provam qualidade online. Fontes: notebooks de Gabriel Caldas e plano da disciplina; elaboração com auxílio de ChatGPT/Codex."
            ),
            nbf.v4.new_code_cell(common),
            *[nbf.v4.new_code_cell(c) for c in cells],
        ]
    )
    nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    client = NotebookClient(
        nb, timeout=120, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}}
    )
    client.execute()
    path = ROOT / "notebooks" / f"{name}.ipynb"
    nbf.write(nb, path)
    print(path.name, "executado")

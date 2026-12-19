"""Rastreabilidade: presença de arquivos não é prova de conclusão da rubrica."""

import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
rows = [
    (
        "1.1",
        "StateGraph individual",
        ["src/mapa_fornecedores/graphs/react.py", "notebooks/01_stategraph.ipynb"],
        "local_verified",
    ),
    (
        "1.2",
        "Persistência e threads",
        ["tests/test_workflow.py", "src/mapa_fornecedores/runtime.py"],
        "local_verified",
    ),
    (
        "1.3",
        "Histórico",
        ["src/mapa_fornecedores/graphs/react.py", "tests/test_patterns.py"],
        "local_verified",
    ),
    ("1.4", "LLM Call / Chain / Router", ["docs/arquitetura.md"], "documented"),
    (
        "1.5",
        "ReAct explícito",
        ["src/mapa_fornecedores/graphs/react.py", "notebooks/02_raciocinio.ipynb"],
        "local_verified",
    ),
    (
        "1.6",
        "Arquitetura alternativa e comparação",
        [
            "src/mapa_fornecedores/graphs/plan_execute.py",
            "entregaveis/comparacao-online-reasoning/result.json",
            "docs/comparacoes.md",
        ],
        "real_models_paired_cases_evaluated_limited_sample",
    ),
    (
        "2.1",
        "Supervisor e subgraphs",
        ["src/mapa_fornecedores/graphs/workflow.py", "notebooks/03_supervisor.ipynb"],
        "local_verified",
    ),
    (
        "2.2",
        "Workflow híbrido",
        ["docs/arquitetura.md", "src/mapa_fornecedores/graphs/workflow.py"],
        "local_verified",
    ),
    (
        "2.3",
        "Comparação de orquestrador",
        [
            "comparisons/agents_sdk/component.py",
            "entregaveis/comparacao-online-frameworks/result.json",
            "docs/comparacoes.md",
        ],
        "real_models_two_frameworks_evaluated_sdk_failure_preserved",
    ),
    (
        "2.4",
        "Cooperação e memória",
        ["docs/protocolo.md", "src/mapa_fornecedores/contracts.py"],
        "local_verified",
    ),
    (
        "2.5",
        "Coordenação muda resultado",
        [
            "entregaveis/correcao-controlada.json",
            "entregaveis/correcao-controlada-trace.jsonl",
            "tests/test_advanced.py",
        ],
        "controlled_execution_verified",
    ),
    (
        "3.1",
        "A2A",
        [
            "src/mapa_fornecedores/interop/server.py",
            "src/mapa_fornecedores/interop/client.py",
            "tests/test_a2a.py",
        ],
        "http_verified",
    ),
    ("3.2", "Avaliação ACP", ["docs/protocolo.md"], "documented"),
    (
        "3.3",
        "Estrutura e streaming",
        [
            "src/mapa_fornecedores/contracts.py",
            "src/mapa_fornecedores/presentation/app.py",
            "entregaveis/agent-server-local.json",
        ],
        "local_verified",
    ),
    (
        "3.4",
        "Checkpoint humano real",
        ["src/mapa_fornecedores/runtime.py", "entregaveis/piloto-auditor-acionavel/revisao-humana.json"],
        "real_human_approval_recorded",
    ),
    ("3.5", "Double-texting", ["tests/test_workflow.py", "docs/protocolo.md"], "local_verified"),
    (
        "3.6",
        "Guardrails e riscos",
        ["docs/riscos.md", "src/mapa_fornecedores/domain/guardrails.py", "tests/test_advanced.py"],
        "local_verified_online_review_pending",
    ),
    (
        "4.1",
        "Deployment",
        [
            "src/mapa_fornecedores/serving.py",
            "deployment/systemd/mapa-langserve.service",
            "entregaveis/langserve-local/result.json",
            "deployment/local-serving.md",
        ],
        "langserve_local_http_auth_streaming_and_restart_verified_external_not_claimed",
    ),
    (
        "4.2",
        "LangSmith",
        ["scripts/evaluate_online.py", "entregaveis/avaliacao-online-auditor-final/result.json"],
        "real_dataset_experiments_and_traces_verified_production_pending",
    ),
    (
        "4.3",
        "Supabase/PGVector",
        [
            "migrations/001_pgvector.sql",
            "scripts/ingest_documents.py",
            "data/corpus/normas.json",
            "entregaveis/supabase-validacao.json",
            "entregaveis/supabase-estrutura.json",
        ],
        "remote_pgvector_ingestion_and_retrieval_verified",
    ),
    (
        "4.4",
        "Dataset e avaliadores",
        [
            "entregaveis/dataset-real-desenvolvimento.json",
            "entregaveis/holdout/cases.json",
            "scripts/evaluate_online.py",
        ],
        "development_and_first_pass_heldout_evaluated_human_calibration_pending",
    ),
    (
        "4.5",
        "Resposta, passo e trajetória",
        ["entregaveis/avaliacao-holdout/result.json", "scripts/evaluate_online.py"],
        "real_response_step_trajectory_heldout_first_pass_recorded",
    ),
    (
        "4.6",
        "Erro real com trace produção",
        ["docs/incidentes/INC-005.md", "docs/incidentes/INC-006.md"],
        "local_errors_fixed_production_trace_pending",
    ),
    ("5.1", "Nomear padrões", ["docs/padroes.md"], "documented"),
    (
        "5.2",
        "Reconstruir mecanismo",
        ["src/mapa_fornecedores/graphs/blackboard.py", "tests/test_patterns.py", "tests/test_advanced.py"],
        "local_verified",
    ),
    (
        "5.3",
        "Consenso em divergência real",
        ["src/mapa_fornecedores/graphs/consensus.py", "entregaveis/debate-real-politica-final/result.json"],
        "genuine_priority_boundary_debate_recorded_human_weights_pending",
    ),
    (
        "5.4",
        "Auditor de fidelidade",
        ["src/mapa_fornecedores/evaluation/semantic.py", "entregaveis/controles-juiz-gpt41/result.json",
         "docs/incidentes/INC-008.md"],
        "request_scope_and_coverage_veto_regression_and_real_rerun_verified",
    ),
    (
        "5.5",
        "Hierarquia AgentTool",
        ["src/mapa_fornecedores/agents/agent_tool.py", "tests/test_patterns.py", "docs/padroes.md"],
        "local_verified",
    ),
    (
        "5.6",
        "Componente em dois frameworks",
        [
            "comparisons/agents_sdk/component.py",
            "entregaveis/comparacao-online-frameworks/result.json",
            "docs/comparacoes.md",
        ],
        "two_runtimes_real_models_evaluated_with_failure_preserved",
    ),
]
record = []
for number, label, files, status in rows:
    missing = [p for p in files if not (root / p).is_file()]
    record.append(
        {"rubric": number, "criterion": label, "artifacts": files, "missing_files": missing, "status": status}
    )
assert len(record) == 29
assert not any(r["missing_files"] for r in record)
result = {
    "scope": "Implementation traceability; not a claim of full academic completion",
    "goal_complete": False,
    "rubrics": record,
    "outstanding": [
        "strict production-environment incident evidence remains distinguished from demonstrated local incidents",
        "personal webcam video",
    ],
    "validation_limits": [
        "Global approval of opinions recorded as user-declared assumption; no per-case priority labels or quantitative calibration invented.",
        "Human calibration is additional validation; not a separately mandated paid service or new minimum from the course.",
        "Local serving is for one trusted operator; multi-user isolation and A2A operational recovery remain unvalidated for external use.",
        "Paid LangSmith hosting is optional; ready-to-deploy wording is preserved without claiming external execution.",
    ],
}
(root / "entregaveis/rubricas.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
lines = [
    "# Rastreabilidade das 29 rubricas",
    "",
    "A tabela distingue código/evidência local de exigências ainda pendentes. Nenhum conjunto de arquivos, por si só, certifica o trabalho completo.",
    "",
    "| Rubrica | Critério | Estado | Artefatos |",
    "|---|---|---|---|",
]
for r in record:
    artifacts = ", ".join(f"[{p}](../{p})" for p in r["artifacts"])
    lines.append(f"| {r['rubric']} | {r['criterion']} | {r['status']} | {artifacts} |")
(root / "docs/RUBRICAS.md").write_text("\n".join(lines) + "\n")
print({"rubrics": 29, "missing_files": 0, "goal_complete": False})

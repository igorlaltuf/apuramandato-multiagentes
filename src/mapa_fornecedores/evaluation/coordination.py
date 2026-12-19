"""Checagem do protocolo observado, sem impor ordem a tarefas independentes."""

from pydantic import ValidationError

from mapa_fornecedores.contracts import Envelope, Scope, stable_id

WORKERS = {"analyst", "researcher", "editor", "auditor"}


def assess_coordination(output: dict, scope: Scope, evidence: list) -> dict:
    problems = []
    trajectory = []
    expected = stable_id(scope.model_dump())
    known = {e.id: e for e in evidence}
    declared = set(output.get("evidence_ids", []))
    if not declared.issubset(known):
        problems.append("Referência de evidência não recuperada")
    if any(e.scope_hash != expected for e in evidence):
        problems.append("Evidência fora do recorte")
    pending = {}
    explicit_reaudit = {}
    completed = set()
    edited = audited = 0
    for raw in output.get("events", []):
        # AgentTool failures are terminal signals, not valid completed handoffs.
        try:
            event = Envelope.model_validate(raw)
        except ValidationError:
            problems.append("Evento fora do contrato Envelope")
            continue
        if event.scope_hash != expected:
            problems.append("Envelope fora do recorte")
        if not set(event.evidence_ids).issubset(known):
            problems.append("Retorno referencia evidência inexistente")
        if event.status == "pending" and event.sender == "supervisor":
            if event.recipient in WORKERS:
                try:
                    actual = Scope.model_validate(event.payload.get("scope", {}))
                    if actual != scope:
                        problems.append("Argumentos de delegação fora do recorte")
                except ValidationError:
                    problems.append("Delegação sem argumentos válidos")
                if event.recipient in pending:
                    problems.append("Delegação anterior sem retorno")
                pending[event.recipient] = event.task_id
                if event.recipient == "auditor" and event.payload.get("reaudit"):
                    explicit_reaudit[event.task_id] = event.payload.get("candidate_hash")
        elif event.status == "done" and event.sender in WORKERS:
            if event.recipient != "supervisor" or pending.pop(event.sender, None) != event.task_id:
                problems.append("Retorno sem delegação correspondente")
            if event.sender == "editor":
                if not {"analyst", "researcher"} <= completed:
                    trajectory.append("Editor executado antes de receber análise e pesquisa")
                edited += 1
            elif event.sender == "auditor":
                reaudit_hash = explicit_reaudit.pop(event.task_id, None)
                valid_reaudit = bool(reaudit_hash and reaudit_hash == event.payload.get("audited_hash"))
                if edited == 0 or (audited == edited and not valid_reaudit):
                    trajectory.append("Auditoria sem nova versão editorial")
                audited = edited
            completed.add(event.sender)
    if pending:
        problems.append("Delegação especializada sem retorno final")
    if not WORKERS <= completed:
        trajectory.append("Especialista obrigatório ausente")
    if edited != audited:
        trajectory.append("Última versão editorial não auditada")
    blocked_review = (
        (output.get("verdict") or {}).get("outcome") in {"CORRECT", "HUMAN_REVIEW"}
        and (output.get("status") == "awaiting_review" or output.get("next") == "human")
        and not output.get("error")
    )
    if not output.get("consensus") and not blocked_review:
        trajectory.append("Consenso não executado")
    return {
        "step": int(not problems),
        "trajectory": int(not problems and not trajectory),
        "issues": problems,
        "trajectory_issues": trajectory,
    }

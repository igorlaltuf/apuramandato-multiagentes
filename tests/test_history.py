from mapa_fornecedores.presentation.history import history_steps


def delegation(agent, timestamp="", task="1"):
    return {
        "sender": "supervisor",
        "recipient": agent,
        "task_id": f"{agent}:{task}",
        "status": "pending",
        "timestamp": timestamp,
    }


def returned(agent, task="1"):
    return {"sender": agent, "recipient": "supervisor", "task_id": f"{agent}:{task}", "status": "done"}


def test_failed_research_does_not_invent_editor_auditor_or_completion():
    steps = history_steps(
        {
            "status": "failed",
            "events": [
                delegation("analyst"),
                returned("analyst"),
                delegation("researcher"),
                {"status": "error", "agent": "researcher", "reason": "Fonte indisponível"},
            ],
        }
    )
    assert [s.agent for s in steps] == ["supervisor", "analyst", "researcher"]
    assert steps[-1].status == "Falhou"
    assert steps[-1].summary == "Fonte indisponível"


def test_correction_history_does_not_assign_latest_pass_to_earlier_audit():
    steps = history_steps(
        {
            "events": [
                delegation("editor"),
                returned("editor"),
                delegation("auditor"),
                returned("auditor"),
                delegation("editor"),
                returned("editor"),
                delegation("auditor"),
                returned("auditor"),
            ],
            "verdict": {"outcome": "PASS"},
            "semantic_verdict": {"outcome": "PASS"},
        }
    )
    audits = [s for s in steps if s.agent == "auditor"]
    assert len(audits) == 2
    assert "aprovada" not in audits[0].summary
    assert "nova passagem" in audits[0].summary
    assert "aprovada nos critérios automáticos" in audits[1].summary


def test_automatic_pass_and_consensus_leave_human_approval_pending():
    steps = history_steps(
        {
            "events": [delegation("consensus"), delegation("human")],
            "consensus": {"status": "consensus", "round": 2},
            "status": "awaiting_review",
            "verdict": {"outcome": "PASS"},
        }
    )
    assert steps[-2].status == "Concluída"
    assert "2 rodada(s)" in steps[-2].summary
    assert steps[-1].status == "Aguardando você"
    assert "ainda não registrada" in steps[-1].summary


def test_human_edit_followed_by_reaudit_keeps_new_review_pending():
    steps = history_steps(
        {
            "events": [
                delegation("human", "2026-12-19T10:00:00+00:00"),
                returned("auditor", task="2"),
                delegation("human", "2026-12-19T11:00:00+00:00", task="2"),
            ],
            "human_decision": {"action": "edit", "timestamp": "2026-12-19T10:30:00+00:00"},
            "status": "awaiting_review",
            "verdict": {"outcome": "PASS"},
        }
    )
    humans = [s for s in steps if s.agent == "human"]
    assert humans[0].status == "Edição registrada"
    assert humans[1].status == "Aguardando você"
    assert any(s.agent == "auditor" and s.status == "Concluída" for s in steps)


def test_research_summary_distinguishes_returned_unavailable_and_unqueried_sources():
    steps = history_steps(
        {
            "events": [delegation("researcher"), returned("researcher")],
            "research": {"cnpj": {}},
            "dossier": {
                "profiles": [
                    {
                        "source_checks": [
                            {"base": "pgfn", "status": "no_records"},
                            {"base": "ibama", "status": "unavailable"},
                            {"base": "icmbio", "status": "not_consulted"},
                        ]
                    }
                ]
            },
        }
    )
    assert "1 fornecedores" in steps[-1].summary
    assert "dívida ativa da União" in steps[-1].summary
    assert "indisponibilidade em 1" in steps[-1].summary
    assert "Ibama" not in steps[-1].summary
    assert "ICMBio" not in steps[-1].summary


def test_scope_clarification_does_not_invent_an_investigation():
    steps = history_steps(
        {
            "status": "clarification_required",
            "events": [],
            "request_resolution": {"questions": ["Qual parlamentar você quis dizer?"]},
        }
    )
    assert len(steps) == 1
    assert steps[0].status == "Precisa de esclarecimento"
    assert steps[0].summary == "Qual parlamentar você quis dizer?"

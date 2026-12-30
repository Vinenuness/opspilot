from app.engine.executor import load_playbooks
from app.engine.policy import decide


def test_low_risk_automatic_playbook_runs_immediately():
    decision = decide("Baixo", automatic=True)

    assert decision.execute_now is True
    assert decision.status == "Executando"


def test_manual_or_elevated_risk_always_requires_approval():
    assert decide("Baixo", automatic=False).execute_now is False
    assert decide("Médio", automatic=True).execute_now is False
    assert decide("Alto", automatic=True).execute_now is False


def test_catalog_is_loaded_from_all_three_yaml_playbooks():
    catalog = load_playbooks()

    assert set(catalog) == {"cleanup_disk", "collect_diag", "restart_nginx"}
    assert catalog["cleanup_disk"]["risk"] == "Baixo"
    assert catalog["collect_diag"]["risk"] == "Baixo"
    assert catalog["restart_nginx"]["risk"] == "Médio"

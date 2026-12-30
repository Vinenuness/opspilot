from dataclasses import dataclass


@dataclass(frozen=True)
class Decision:
    status: str
    execute_now: bool


def decide(risk: str, automatic: bool) -> Decision:
    if risk == "Baixo" and automatic:
        return Decision(status="Executando", execute_now=True)
    return Decision(status="Aguardando Aprovação", execute_now=False)

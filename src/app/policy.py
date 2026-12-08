"""Regras de negócio puras e auditáveis: SEM LLM."""
from dataclasses import dataclass

DATASETS = {
    "open_sales": {"classification": "public", "description": "Vendas abertas, dados sintéticos"},
    "internal_ops": {"classification": "internal", "description": "Operação interna, dados sintéticos"},
    "restricted_finance": {"classification": "restricted", "description": "Finanças, dados sintéticos"},
    "confidential_hr": {"classification": "confidential", "description": "Recursos humanos, dados sintéticos"},
}


@dataclass(frozen=True)
class PolicyResult:
    allowed: bool
    requires_approval: bool
    reason: str


def evaluate(classification: str | None) -> PolicyResult:
    if classification in {"public", "internal"}:
        return PolicyResult(True, False, "Aprovação automática permitida pela política")
    if classification == "restricted":
        return PolicyResult(True, True, "Requer aprovação humana obrigatória")
    return PolicyResult(False, False, "Dataset inexistente ou classe confidencial bloqueada")

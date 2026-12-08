"""Agentes especializados (sem LLM), coordenados pelo orquestrador.

Cada agente encapsula responsabilidade, entrada, saída e ferramentas externas.
Os MCP servers são ferramentas; os agentes são consumidores com comportamento.
"""
from dataclasses import dataclass
from app.mcp_client import call_tool, CATALOG_URL, ACCESS_URL
from app.policy import PolicyResult, evaluate


@dataclass(frozen=True)
class CatalogAgent:
    """Agente de consulta: obtém contexto no servidor MCP de catálogo."""
    async def lookup(self, dataset_id: str) -> dict:
        result = await call_tool(CATALOG_URL, "lookup_dataset", {"dataset_id": dataset_id})
        if "found" not in result or "classification" not in result:
            raise ValueError("Contrato de catálogo incompleto")
        return result


@dataclass(frozen=True)
class PolicyAgent:
    """Agente deliberativo: toma decisões determinísticas por regras explícitas."""
    def decide(self, catalog_record: dict) -> PolicyResult:
        classification = catalog_record.get("classification") if catalog_record.get("found") else None
        return evaluate(classification)


@dataclass(frozen=True)
class ProvisioningAgent:
    """Agente executor: invoca a tool de escrita e valida sua confirmação."""
    async def grant(self, request_id: str) -> dict:
        result = await call_tool(ACCESS_URL, "grant_access", {"request_id": request_id})
        if not result.get("granted"):
            raise RuntimeError("Concessão não confirmada pelo servidor")
        return result

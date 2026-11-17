"""Avaliação financeira determinística, com aritmética inteira em centavos."""

from .contracts import (
    CostCategory,
    FinancialCostBreakdown,
    FinancialRequest,
    FinancialResponse,
    FinancialRevisionConstraints,
)

COST_CATEGORIES: tuple[CostCategory, ...] = ("entradas", "transporte", "alimentacao", "outros")


class FinancialAgent:
    """Calcula custos e orienta a revisão sem estimar dados ausentes."""

    def evaluate(self, proposal: FinancialRequest) -> FinancialResponse:
        missing: list[str] = []
        if proposal.participantes is None:
            missing.append("participantes")
        if proposal.orcamento_disponivel_centavos is None:
            missing.append("orcamento_disponivel_centavos")
        if proposal.custos is None:
            missing.append("custos")

        totals: dict[CostCategory, int | None] = {
            category: None if proposal.custos is None else 0 for category in COST_CATEGORIES
        }
        breakdown: list[FinancialCostBreakdown] = []
        known_total = 0

        for index, cost in enumerate(proposal.custos or []):
            if cost.valor_centavos is None:
                missing.append(f"custos[{index}].valor_centavos")
            if cost.incidencia is None:
                missing.append(f"custos[{index}].incidencia")

            quantity = (1 if cost.incidencia == "grupo" else
                        proposal.participantes if cost.incidencia == "por_pessoa" else None)
            subtotal = (cost.valor_centavos * quantity
                        if cost.valor_centavos is not None and quantity is not None else None)
            breakdown.append(FinancialCostBreakdown(
                **cost.model_dump(), quantidade=quantity, subtotal_centavos=subtotal,
            ))

            if subtotal is None:
                totals[cost.categoria] = None
            else:
                known_total += subtotal
                category_total = totals[cost.categoria]
                if category_total is not None:
                    totals[cost.categoria] = category_total + subtotal

        # O total só é definitivo quando todos os itens puderem ser calculados.
        total = (known_total if proposal.custos is not None
                 and all(item.subtotal_centavos is not None for item in breakdown) else None)
        budget = proposal.orcamento_disponivel_centavos
        balance = budget - total if budget is not None and total is not None else None
        excess = max(0, -balance) if balance is not None else None

        if missing:
            status = "dados_insuficientes"
        elif excess:
            status = "revisao_necessaria"
        else:
            status = "aprovado"

        instructions = []
        if budget is not None:
            instructions.append(f"O custo total da nova proposta deve ser de no máximo {budget} centavos.")
        if proposal.participantes is not None:
            instructions.append(f"Manter os {proposal.participantes} participantes informados.")
        if missing:
            instructions.append("Completar os dados faltantes antes de aprovar a proposta.")
        if excess:
            instructions.append(f"Reduzir os gastos em pelo menos {excess} centavos.")
        if status != "aprovado":
            instructions.append("Recalcular entradas, transporte e demais gastos após alterar a proposta.")

        return FinancialResponse(
            status=status,
            custos_discriminados=breakdown,
            totais_por_categoria_centavos=totals,
            total_conhecido_centavos=known_total,
            total_centavos=total,
            saldo_restante_centavos=balance,
            excedente_orcamento_centavos=excess,
            dados_faltantes=missing,
            restricoes_nova_proposta=FinancialRevisionConstraints(
                custo_maximo_total_centavos=budget,
                reducao_minima_centavos=excess,
                participantes_a_manter=proposal.participantes,
                orientacoes=instructions,
            ),
        )

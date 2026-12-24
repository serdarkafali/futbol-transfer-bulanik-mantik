"""Komut satırı demosu: senaryo oyuncularını değerlendirip açıklamasıyla yazdırır.

Çalıştırma:  uv run transfer-fuzzy-demo
"""

from __future__ import annotations

from transfer_fuzzy.examples import EXAMPLE_CLUB, EXAMPLE_PLAYERS
from transfer_fuzzy.inputs import to_fuzzy_inputs, total_cost_m
from transfer_fuzzy.rules import ALL_RULES
from transfer_fuzzy.system import Evaluation, TransferEvaluator


def format_evaluation(name: str, result: Evaluation, cost_m: float) -> str:
    i = result.inputs
    lines = [
        f"■ {name}",
        f"  Girdiler : performans {i.performance:5.1f} | istikrar {i.consistency:5.1f} % | "
        f"maliyet {i.cost:5.1f} % bütçe | yaş {i.age:.0f}",
        f"  Ara      : sportif değer {result.sporting_value:5.1f} | "
        f"finansal uygunluk {result.financial_fit:5.1f}",
        f"  Sonuç    : Transfer Uygunluk Puanı {result.score:5.1f} → {result.recommendation.value}",
        f"  Risk     : kısa vadeli parlama derecesi {result.spike_risk:.2f}",
        f"  Para kar.: {result.score / cost_m:5.2f} puan / milyon €",
        "  Neden?",
    ]
    for table in ALL_RULES:
        strongest = result.explanation[table.output.name]
        if strongest:
            lines.append(f"    - {strongest[0].describe(table)}")
    return "\n".join(lines)


def main() -> None:
    evaluator = TransferEvaluator()
    print(f"Kulüp transfer bütçesi: {EXAMPLE_CLUB.transfer_budget_m:.0f} milyon €")
    print("(Senaryo oyuncuları uydurmadır, gerçek kişiler değildir.)\n")
    for player in EXAMPLE_PLAYERS:
        result = evaluator.evaluate(to_fuzzy_inputs(player, EXAMPLE_CLUB))
        print(format_evaluation(player.name, result, total_cost_m(player)))
        print()


if __name__ == "__main__":
    main()

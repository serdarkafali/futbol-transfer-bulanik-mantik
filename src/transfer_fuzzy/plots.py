"""Rapor için üyelik fonksiyonu grafikleri.

Çalıştırma:  uv run python -m transfer_fuzzy.plots  → docs/figures/*.png
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # ekran açmadan dosyaya çiz
import matplotlib.pyplot as plt

from transfer_fuzzy.variables import INPUTS, OUTPUTS, Variable

FIGURE_DIR = Path(__file__).resolve().parents[2] / "docs" / "figures"


def tr_capitalize(text: str) -> str:
    """Türkçe büyük harf: str.capitalize() 'i' harfini 'I' yapar, biz 'İ' istiyoruz."""
    first = {"i": "İ", "ı": "I"}.get(text[:1], text[:1].upper())
    return first + text[1:]


def plot_variable(variable: Variable, path: Path) -> None:
    """Bir değişkenin bütün terimlerini tek grafikte çizer."""
    universe = variable.universe
    fig, ax = plt.subplots(figsize=(7, 2.8))
    for term in variable.terms:
        ax.plot(universe, term.membership(universe), linewidth=2, label=term.name)
    ax.set_title(f"{tr_capitalize(variable.name)} – üyelik fonksiyonları")
    ax.set_xlabel(variable.unit)
    ax.set_ylabel("üyelik derecesi μ")
    ax.set_xlim(variable.low, variable.high)
    ax.set_ylim(0, 1.05)
    ax.grid(alpha=0.3)
    ax.legend(loc="center left", bbox_to_anchor=(1.0, 0.5), frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def file_name(variable: Variable) -> str:
    ascii_name = variable.name.translate(str.maketrans("çğıöşü ", "cgiosu_"))
    return f"uyelik_{ascii_name}.png"


def main() -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    for variable in (*INPUTS, *OUTPUTS):
        path = FIGURE_DIR / file_name(variable)
        plot_variable(variable, path)
        print(f"yazıldı: {path}")


if __name__ == "__main__":
    main()

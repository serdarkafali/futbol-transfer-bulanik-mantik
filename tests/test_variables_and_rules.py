"""Değişken ve kural tabanının yapısal doğruluğu."""

from __future__ import annotations

import numpy as np
import pytest

from transfer_fuzzy.rules import ALL_RULES, RuleTable
from transfer_fuzzy.variables import INPUTS, OUTPUTS, PERFORMANCE, Shape, Term, Variable


@pytest.mark.parametrize("variable", (*INPUTS, *OUTPUTS), ids=lambda v: v.name)
def test_every_value_belongs_to_some_term(variable: Variable) -> None:
    # Evrende hiçbir terime ait olmayan bir "boşluk" olursa o değer için
    # hiçbir kural ateşlenmez ve sistem sonuç üretemez.
    universe = variable.universe
    coverage = np.max([term.membership(universe) for term in variable.terms], axis=0)
    assert coverage.min() > 0


@pytest.mark.parametrize("variable", (*INPUTS, *OUTPUTS), ids=lambda v: v.name)
def test_every_term_reaches_full_membership(variable: Variable) -> None:
    universe = variable.universe
    for term in variable.terms:
        assert term.membership(universe).max() == pytest.approx(1.0)


def test_degrees_clip_values_outside_the_universe() -> None:
    assert PERFORMANCE.degrees(150) == PERFORMANCE.degrees(100)
    assert PERFORMANCE.degrees(-5)["düşük"] == 1.0


def test_term_rejects_wrong_point_count_and_order() -> None:
    with pytest.raises(ValueError, match="3 nokta"):
        Term(name="x", shape=Shape.TRIANGLE, points=(0, 1))
    with pytest.raises(ValueError, match="sıralı"):
        Term(name="x", shape=Shape.TRAPEZOID, points=(0, 3, 2, 4))


@pytest.mark.parametrize("table", ALL_RULES, ids=lambda t: t.output.name)
def test_rule_tables_are_complete(table: RuleTable) -> None:
    assert len(table) == len(table.rows.terms) * len(table.columns.terms)


def test_rule_count_is_far_below_a_flat_system() -> None:
    hierarchical = sum(len(table) for table in ALL_RULES)
    flat = int(np.prod([len(variable.terms) for variable in INPUTS]))
    assert hierarchical == 46
    assert flat == 108


def test_rule_table_rejects_a_missing_cell() -> None:
    complete = ALL_RULES[0]
    cells = dict(complete.cells)
    cells.pop(next(iter(cells)))
    with pytest.raises(ValueError, match="eksik"):
        RuleTable(
            rows=complete.rows,
            columns=complete.columns,
            output=complete.output,
            cells=cells,
            notes={},
        )


@pytest.mark.parametrize("table", ALL_RULES, ids=lambda t: t.output.name)
def test_better_inputs_never_give_a_worse_rule_output(table: RuleTable) -> None:
    # Monotonluk: tablo satır ve sütunlarda "iyi yöne" giderken sonuç kötüleşmemeli.
    # Sportif tabloda iki eksen de iyi yöne artar; finansal tabloda maliyet ve
    # yaş arttıkça sonuç iyileşmemeli; son tabloda iki eksen de iyi yöne artar.
    rank = {name: i for i, name in enumerate(table.output.term_names)}
    rows, columns = table.rows.term_names, table.columns.term_names
    sign = -1 if table.output.name == "finansal uygunluk" else 1
    for i, row in enumerate(rows):
        for j, column in enumerate(columns):
            here = sign * rank[table.cells[(row, column)]]
            if i + 1 < len(rows):
                assert sign * rank[table.cells[(rows[i + 1], column)]] >= here
            if j + 1 < len(columns):
                assert sign * rank[table.cells[(row, columns[j + 1])]] >= here

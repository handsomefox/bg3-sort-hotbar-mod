"""Layout: column-major placement and group spacing."""

import pytest


def assign(mod, sizes, rows, columns, spacing="columns"):
    layout = mod.require("Shared/Layout.lua")
    groups = mod.table([[{"name": f"{g}.{i}"} for i in range(size)] for g, size in enumerate(sizes)])
    layout.Assign(groups, rows, columns, spacing)
    return [[groups[g + 1][i + 1].slot for i in range(size)] for g, size in enumerate(sizes)]


def test_each_group_starts_a_new_column_when_there_is_room(mod):
    assert assign(mod, [2, 3, 1], rows=4, columns=8) == [[0, 1], [4, 5, 6], [8]]


def test_packed_spacing_leaves_no_gaps(mod):
    assert assign(mod, [2, 3, 1], rows=4, columns=8, spacing="packed") == [[0, 1], [2, 3, 4], [5]]


def test_a_full_column_needs_no_padding(mod):
    assert assign(mod, [4, 2], rows=4, columns=2) == [[0, 1, 2, 3], [4, 5]]


def test_padding_stops_when_free_cells_run_out(mod):
    # 3 rows x 3 columns = 9 cells for 7 slots: 2 free cells pay for exactly one pad of 2.
    assert assign(mod, [1, 3, 3], rows=3, columns=3) == [[0], [3, 4, 5], [6, 7, 8]]


def test_overfull_bar_is_packed(mod):
    assert assign(mod, [3, 3], rows=2, columns=2) == [[0, 1, 2], [3, 4, 5]]


@pytest.mark.parametrize("rows", [1, 2, 3, 4])
def test_slots_are_unique_and_inside_the_grid_when_they_fit(mod, rows):
    sizes = [2, 1, 5, 3]
    columns = 8
    slots = [s for group in assign(mod, sizes, rows, columns) for s in group]
    assert len(set(slots)) == sum(sizes)
    if sum(sizes) <= rows * columns:
        assert max(slots) < rows * columns


def test_cell_is_column_major(mod):
    layout = mod.require("Shared/Layout.lua")
    assert layout.Cell(0, 4) == (0, 0)
    assert layout.Cell(5, 4) == (1, 1)
    assert layout.Cell(5, 2) == (2, 1)

import pytest

from mcp_diff import diff_mcp_pins


@pytest.mark.parametrize(
    "current_pins, saved_pins",
    [
        ("", {}),
        ({}, None),
        (["a"], {}),
        ({}, 123),
    ],
)
def test_diff_mcp_pins_rejects_invalid_inputs(current_pins, saved_pins):
    with pytest.raises(ValueError):
        diff_mcp_pins(current_pins, saved_pins)


@pytest.mark.parametrize(
    "current_pins, saved_pins, expected_matched, expected_changes",
    [
        pytest.param(
            {"a": "h1"},
            {"a": "h1"},
            True,
            {"added": [], "modified": [], "deleted": []},
            id="all-matched",
        ),
        pytest.param(
            {"a": "h1", "b": "h2"},
            {"a": "h1"},
            False,
            {"added": ["b"], "modified": [], "deleted": []},
            id="one-added",
        ),
        pytest.param(
            {"a": "h_new"},
            {"a": "h1"},
            False,
            {"added": [], "modified": ["a"], "deleted": []},
            id="one-modified",
        ),
        pytest.param(
            {},
            {"a": "h1"},
            False,
            {"added": [], "modified": [], "deleted": ["a"]},
            id="one-deleted",
        ),
        pytest.param(
            {},
            {},
            True,
            {"added": [], "modified": [], "deleted": []},
            id="both-empty",
        ),
        pytest.param(
            {"a": "h_new", "c": "h3"},
            {"a": "h1", "b": "h2"},
            False,
            {"added": ["c"], "modified": ["a"], "deleted": ["b"]},
            id="combined-drift",
        ),
        pytest.param(
            {"a": "h1", "new1": "h2", "new2": "h3"},
            {"a": "h1", "old1": "h4", "old2": "h5"},
            False,
            {
                "added": ["new1", "new2"],
                "modified": [],
                "deleted": ["old1", "old2"],
            },
            id="multiple-added-and-deleted",
        ),
    ],
)
def test_diff_mcp_pins(
    current_pins,
    saved_pins,
    expected_matched,
    expected_changes,
):
    result = diff_mcp_pins(current_pins, saved_pins)

    assert result["matched"] is expected_matched
    assert result["changes"] == expected_changes

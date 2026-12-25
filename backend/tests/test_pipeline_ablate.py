"""Step 12: the ablation switch refuses names it does not know (no model is called)."""
import pytest

from services.chess import pipeline


def test_an_unknown_ablation_is_refused():
    with pytest.raises(ValueError):
        pipeline.answer_question("q", ablate="no_such_part")


def test_whole_schema_ablations_are_known():
    assert pipeline.SHOWS_WHOLE_SCHEMA <= set(pipeline.ABLATIONS)

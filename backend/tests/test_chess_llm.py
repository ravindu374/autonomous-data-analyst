"""Step 11: one llama3 call can use its own temperature and seed (no model is called)."""
from services.chess import llm as chess_llm


class FakeModel:
    temperature, seed, num_predict = 0, 0, 700

    def __init__(self):
        self.kwargs = []

    def invoke(self, prompt, **kwargs):
        self.kwargs.append(kwargs)
        return '{"sql": "SELECT 1"}'


def test_a_call_can_change_temperature_and_seed(monkeypatch):
    fake = FakeModel()
    monkeypatch.setattr(chess_llm, "llm", fake)
    answer, _ = chess_llm.ask_json("p", temperature=0.5, seed=2)
    options = fake.kwargs[0]["options"]
    assert answer == {"sql": "SELECT 1"}
    assert options["temperature"] == 0.5 and options["seed"] == 2 and options["num_predict"] == 700
    chess_llm.ask_json("p")
    assert fake.kwargs[1] == {}  # a plain call sends the model's own settings


def test_only_temperature_and_seed_change_in_what_ollama_receives():
    real = chess_llm.llm
    sampled = real._generate_params("p", options=chess_llm.call_options(0.5, 1))
    default = real._generate_params("p")
    assert sampled["options"]["temperature"] == 0.5 and sampled["options"]["seed"] == 1
    assert sampled["format"] == default["format"] == "json"
    for field in chess_llm.OPTION_FIELDS:
        if field not in ("temperature", "seed"):
            assert sampled["options"][field] == default["options"][field], field
    assert real.temperature == 0 and real.seed == 0  # the shared model is unchanged

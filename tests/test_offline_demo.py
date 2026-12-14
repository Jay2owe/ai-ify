from pathlib import Path


def test_practice_example(tmp_path, monkeypatch):
    text = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf8")
    code = text.split("## Practice offline")[1].split("```python")[1].split("```")[0]
    monkeypatch.chdir(tmp_path)
    exec(code + "\nassert included_count() == 2", {})
    assert not list(tmp_path.iterdir())

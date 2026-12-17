"""Runs the Streamlit app headlessly and clicks the sample-data button."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent.parent / "app.py")


def test_app_runs_on_sample_data(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception

    app.button[0].click().run()
    assert not app.exception
    assert any("Summary" in h.value for h in app.subheader)
    assert any("Anomalies (3)" in h.value for h in app.subheader)


def test_no_key_means_template_summary(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from report_agent.summary import anthropic_llm

    assert anthropic_llm() is None

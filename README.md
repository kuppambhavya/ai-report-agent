# ðŸ“Š AI Report Agent

**Messy CSV in â†’ clean data, flagged problems, and an AI-written summary where every number is checked against the data.**

![CI](https://github.com/kuppambhavya/ai-report-agent/actions/workflows/ci.yml/badge.svg)

ðŸ”— **Live demo:** _add your Streamlit link here_  
ðŸŽ¥ **Demo video:** _add a short GIF or Loom link here_

---

## Why I built this

During my internship I automated internal reporting with Python and Excel macros, cutting manual data entry by 20%. The hard part was never the maths. It was the messy input: dates in different formats, prices typed as text, the same region spelled five ways.

This project rebuilds that idea with AI, with one rule: **the AI never does the maths, and nothing it writes is shown without being checked.**

## What it does

1. **Cleans** the data: unifies date formats, turns `Â£1,200.50` into a number, fixes `" north "` / `NORTH` â†’ `North`, removes duplicates, and logs every change.
2. **Flags anomalies**: negative quantities, extreme values (IQR method).
3. **Calculates facts** with pandas: totals, breakdowns, monthly trend. Flagged rows are left out of the totals so one typo can't distort the results.
4. **Writes a summary** with Claude (or a template if no API key is set).
5. **Verifies** every number in the summary against the facts. If any number isn't real, the agent tells the AI exactly which ones were wrong and asks it to rewrite. After 3 failed attempts it falls back to the template rather than show unchecked numbers.

```
clean â†’ find anomalies â†’ calculate facts â†’ AI writes summary â†’ verify numbers
                                                 â†‘                    â”‚
                                                 â””â”€â”€ retry with the â”€â”€â”˜
                                                     exact bad numbers
```

## Problems I found while building it

- **Dates silently read wrong.** UK dates are day-first (`05/03/2026` = 5 March), but with day-first parsing, pandas also read the ISO date `2026-03-05` as **3 May**. No error appeared, the monthly totals were just wrong. Fix: parse ISO dates separately. There's a regression test for it.
- **One typo changed the whole story.** A `Â£48,500` order (extra zeros) made one region look like 54% of all revenue and the wrong month look like the best one. Fix: flagged rows are left out of the totals, and the report says so and shows the total with them included.
- **"Â£7 trillion" passed the number check.** The verifier didn't know the word "trillion", so it only saw "7", which counts as a small number and is allowed. A test that tried to fool the verifier caught it.

## Run it locally

```bash
git clone https://github.com/kuppambhavya/ai-report-agent.git
cd ai-report-agent
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

streamlit run app.py                                 # web app
python -m report_agent data/messy_sales.csv --no-ai  # command line
```

**Optional AI summaries:** set `ANTHROPIC_API_KEY` in your environment (see `.env.example`). Without it, everything still works using the template summary.

## Tests

```bash
pytest -v      # 20 tests, no API key or internet needed: the AI is faked
ruff check .   # code style
```

GitHub Actions runs both on every push (Python 3.11 and 3.12).

## Project structure

```
report_agent/
  cleaning.py    # messy â†’ clean, with a log of every change
  anomalies.py   # IQR outliers and impossible negatives
  facts.py       # all maths happens here, never in the AI
  summary.py     # prompt, Claude client, template fallback
  verify.py      # checks every number in the summary is real
  agent.py       # runs the steps, with the retry/fallback loop
app.py           # Streamlit web interface
data/            # messy sample data and its generator
tests/
```

## Limitations and next steps

- Small whole numbers (0â€“10) are allowed without a matching fact, so "top 3 regions" passes. That means a wrong small count could also pass.
- The verifier checks numbers, not claims: "Edinburgh led" vs "Glasgow led" isn't checked yet. **Next:** check names in the summary against the breakdown facts.
- Works best on tabular business data with a clear numeric column.

## What I learned

_Write 2â€“3 lines in your own words after you've worked through the code._

---

Built by **Bhavya Kuppam** Â· MSc Computing, Edinburgh Napier University Â· [LinkedIn](https://www.linkedin.com/in/bhavyakuppam)

# Revenue Truth

Web analytics, the shop system and finance show three different revenues. This project finds out why, to the cent, and lets people ask about it in plain words.

**What it is:** a self-made demo by Zafer Yorgancı, built with AI coding tools. The online store in the main demo is fictional and its data is generated. The second demo, in `real_data/`, uses 1,067,371 real sales lines from a UK retailer.

**What it is not:** it has not been used by a client and has not been deployed to AWS.

![Star schema](docs/diagrams/schema.svg)

## Results at a glance
| Question | Answer |
|---|---|
| How much did the real shop sell? | £18.98m, not £20.97m. Every one of 1,067,371 rows has a class |
| Why do analytics and finance disagree? | Six causes explain €0.73m to the cent |
| Does a broken row reach a report? | No. All 450 went to quarantine with a reason |
| Can the assistant show an invented number? | No. Code compares each number with the query result |

### The assistant, measured with open models on one machine
| Who plans the answer | 40 known questions | 20 new questions |
|---|---|---|
| Fixed rules, no model | 36 | 12 |
| Qwen3 1.7B, first prompt | 24 | |
| Qwen3 1.7B, metrics explained in more detail | 17 | |
| Qwen3 1.7B, seven examples added | 38 | 16 |
| Qwen3 4B, seven examples added | **40** | **19** |

The 20 new questions were written after the last change of the prompt. In the runs with a 1.7B planner, the 4B model writes the answer. All result files are in `evals/`. In every run, a person without the right role never got a margin.

## Run it
Python 3.13, about one minute, no account needed.

```
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=src
python -m revenue_truth demo                       # make the data, load it, print the revenue bridge
python -m revenue_truth ask "Why do analytics and the ledger disagree?"
python -m revenue_truth ask "What is the gross margin by category?"                  # refused
python -m revenue_truth ask "What is the gross margin by category?" --role finance   # answered
python -m revenue_truth load                       # load new files; safe to repeat
python -m revenue_truth serve                      # API on http://127.0.0.1:8000/docs
python -m revenue_truth.mcp_server                 # the same tools for any MCP client
python real_data/run.py                            # the real data (5 MB download)
pytest && python evals/run.py                      # tests and evaluations
```

On Windows, use `.venv\Scripts\activate` and `set PYTHONPATH=src`.

To use open models on your machine, install `llama-cpp-python`, set `PROVIDER=local`, `LOCAL_SMALL_MODEL` and `LOCAL_LARGE_MODEL` (paths to GGUF files), and run `python evals/run.py`. `QUESTIONS=fresh.yml` uses the 20 new questions.

To use Amazon Bedrock, set `PROVIDER=bedrock`, `BEDROCK_SMALL_MODEL`, `BEDROCK_LARGE_MODEL` and AWS credentials, then run `serve` or the evaluations. This path is tested against a fake client only.

## Read it
| Where | What |
|---|---|
| `src/revenue_truth/contracts.py`, `ingest.py` | Data contracts, quarantine, safe reloading |
| `warehouse/` | dbt models: silver, gold star schema, the revenue bridge, tests |
| `src/revenue_truth/semantic.py`, `metrics.yml` | One definition per metric, access rules in code |
| `src/revenue_truth/retrieval.py` | Document search: words, vectors and both together |
| `src/revenue_truth/gateway.py` | Model routing, fallback, budget, usage log |
| `src/revenue_truth/agent.py` | The assistant as a LangGraph workflow with a human approval |
| `src/revenue_truth/mcp_server.py`, `api.py` | MCP server and HTTP API |
| `real_data/` | One million real sales lines, classified row by row |
| `evals/` | 33 search questions, 60 assistant questions, all results |
| `infra/template.yaml` | AWS design as CloudFormation |
| `docs/` | [Architecture](docs/architecture.md), [decisions](docs/decisions.md), [risks](docs/risks.md), [runbook](docs/runbook.md), [way to production](docs/production.md), [cost model](docs/cost.py) |

## Data credit
Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D, CC BY 4.0. Downloaded from the R package [onlineretail2](https://github.com/allanvc/onlineretail2) by Allan Quadros, whose README limits its use to non-commercial purposes.

"""python -m revenue_truth demo | load | ask "question" [--role finance] | serve"""
import argparse

from . import ROOT

DATA = ROOT / "data"


def main() -> None:
    p = argparse.ArgumentParser(prog="revenue_truth")
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("demo", help="create the data, run the pipeline, print the revenue bridge")
    s.add_parser("load", help="load new files from data/landing; safe to repeat")
    a = s.add_parser("ask", help="ask the assistant one question")
    a.add_argument("question")
    a.add_argument("--role", default="analyst", choices=["analyst", "finance"])
    s.add_parser("serve", help="start the API on localhost:8000")
    args = p.parse_args()
    if args.cmd == "demo":
        from .generate import generate
        from .pipeline import run
        generate(DATA / "landing")
        (DATA / "warehouse.duckdb").unlink(missing_ok=True)
        print(run(DATA / "warehouse.duckdb", DATA / "landing"))
        from .agent import Assistant
        for row in Assistant(DATA / "warehouse.duckdb").ask("How big is the revenue gap?")["result"]["rows"]:
            print(f"{row['label']:<40}{row['value']:>16,.2f}")
    elif args.cmd == "load":
        from .pipeline import run
        print(run(DATA / "warehouse.duckdb", DATA / "landing"))
    elif args.cmd == "ask":
        from .agent import Assistant
        bot = Assistant(DATA / "warehouse.duckdb")
        r = bot.ask(args.question, args.role)
        print(r["answer"])
        if r["outcome"] == "needs_approval":
            print(r["draft"])
            print(bot.approve(r["trace_id"], input("Approve? (yes/no) ").strip().lower() == "yes")["answer"])
    else:
        import uvicorn
        uvicorn.run("revenue_truth.api:app", host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()

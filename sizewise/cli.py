import argparse
import json
from .catalog import Catalog
from .models import Requirements
from .sizing import build_all


def main():
    p = argparse.ArgumentParser(prog="sizewise")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("chat", help="Interactive Claude agent")
    q = sub.add_parser("quote", help="Run the rule engine directly (no LLM)")
    q.add_argument("--cores", type=int, required=True)
    q.add_argument("--ghz", type=float, required=True)
    q.add_argument("--memory-gb", type=int, required=True)
    q.add_argument("--raw-tb", type=float, required=True)
    q.add_argument("--eth-gbps", type=float, required=True)
    q.add_argument("--san-gbps", type=float, required=True)
    q.add_argument("--vendor", default="HPE", choices=["HPE", "Dell"])
    a = p.parse_args()

    if a.cmd == "chat":
        from .agent import chat_loop  # lazy: quote works without the SDK
        chat_loop()
        return
    req = Requirements(a.cores, a.ghz, a.memory_gb, a.raw_tb, a.eth_gbps,
                       a.san_gbps, a.vendor)
    print(json.dumps([l.to_dict() for l in build_all(Catalog(), req)], indent=2))


if __name__ == "__main__":
    main()

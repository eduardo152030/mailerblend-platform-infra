"""Generate or check the isolated CT637 canvas against the PO export."""
import copy
import json
from pathlib import Path
import sys

HERE = Path(__file__).parent
OUTPUT = HERE / "replica-3packs.json"
CRM = "https://infra-svc01.mailerblend.com/_svc/"
BLOCKED = {"Send Invite", "LinkedIn Search People", "Update Lead", "Track Stats", "Log Activity"}


def replica(source):
    graph = json.loads((HERE / "ct619-historical-graphs.json").read_text())[0]
    nodes = source["nodes"]
    edges = {name: [[[x["node"], x["index"]] for x in branch] for branch in value["main"]]
             for name, value in source["connections"].items()}
    if (source["versionId"] != "edf29517-389f-4d0a-bc15-dd245f60146d"
            or any(source[k] != graph[k] for k in ("name", "id", "active"))
            or [[n["name"], n["type"], n["typeVersion"]] for n in nodes] != graph["nodes"]
            or edges != graph["connections"]):
        raise ValueError("Unexpected historical export")
    result = copy.deepcopy({k: source[k] for k in ("name", "active", "nodes", "connections", "settings")})
    for node in result["nodes"]:
        node.pop("credentials", None)
        if node["type"] != "n8n-nodes-base.httpRequest":
            continue
        p = node["parameters"]
        if node["name"] in BLOCKED:
            # Disabled n8n nodes pass input through. Block false activity after Send Invite too.
            node["disabled"] = True
            p["url"] = ""
        elif p["url"].lstrip("=").startswith(CRM):
            p["url"] = p["url"].replace(CRM, "http://crm-api:8080/", 1)
        else:
            raise ValueError("Unexpected HTTP target")
    return result


if __name__ == "__main__":
    expected = replica(json.loads(Path(sys.argv[1]).read_text()))
    if sys.argv[2:] == ["--write"]:
        OUTPUT.write_text(json.dumps(expected, ensure_ascii=False, indent=2) + "\n")
    if json.loads(OUTPUT.read_text()) != expected:
        raise SystemExit("Replica differs from sanitized PO export")
    print("42 nodes verified against PO export and CT619 graph")

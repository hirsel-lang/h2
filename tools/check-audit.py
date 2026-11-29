import json
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    card = json.load(source)

packages = card["packages"]
if len(packages) != 1 or packages[0]["id"] != "hirsel.ai/h2@1":
    raise SystemExit("expected one packed h2 binding")
package = packages[0]["card"]
if package["verdict"] != "pure":
    raise SystemExit(f"h2 is not pure: {package['verdict']}")
if not package["reached"]:
    raise SystemExit("no h2 exports were reached by the packed consumer")
for export, reach in package["reached"].items():
    if reach["kinds"] or reach["unresolved"] is not None or reach["contained"] or reach["provided"]:
        raise SystemExit(f"unexpected authority in {export}: {reach}")

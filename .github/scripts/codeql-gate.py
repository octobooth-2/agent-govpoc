import json
import sys
from pathlib import Path

files = list(Path(sys.argv[1]).rglob("*.sarif"))
if not files:
    sys.exit("Nenhum resultado SARIF do CodeQL encontrado.")

failures = []
for path in files:
    data = json.loads(path.read_text(encoding="utf-8"))
    for run in data.get("runs", []):
        rules = {
            rule["id"]: rule
            for rule in run.get("tool", {}).get("driver", {}).get("rules", [])
        }
        for result in run.get("results", []):
            rule = rules.get(result.get("ruleId"), {})
            score = rule.get("properties", {}).get("security-severity")
            if score is not None and float(score) >= 7:
                failures.append(f"{result.get('ruleId')}: CVSS {score}")

if failures:
    sys.exit("CodeQL encontrou riscos altos/críticos:\n" + "\n".join(failures))
print("Nenhum resultado CodeQL com CVSS >= 7.")

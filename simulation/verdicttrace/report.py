"""Self-contained offline review. Only presentation data is embedded in the HTML."""
import html
from pathlib import Path
from .io import canonical

NAMES = {"v2x_only": "V2X only", "time_only": "Time only", "event_match": "Event match"}


def build(path, scored, stats, anchor):
    template = Path(__file__).with_name("replay.html").read_text(encoding="utf-8")
    data = canonical(scored).decode().replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    summary = []
    for method in ("event_match", "time_only", "v2x_only"):
        r = stats[method]
        cells = [NAMES[method], f'{r["valid"]["blocked"]} / {r["valid"]["n"]}',
                 f'{r["malicious"]["blocked"]} / {r["malicious"]["n"]}',
                 f'{r["answers"]} / {r["total"]}', str(r["outcomes"].get("unknown",0))]
        summary.append("<tr>"+"".join("<td>"+html.escape(x)+"</td>" for x in cells)+"</tr>")
    r = stats["event_match"]
    values = dict(CASES=len(scored), GROUPS=len({v["truth"]["group"] for v in scored}),
        PIN=anchor["pin"], SIGNED="Signed receipt + SHA-256" if anchor["public_key"] else "SHA-256 receipt pin",
        UNCERTAIN=r["valid"]["unresolved"], TOTAL=r["valid"]["n"], ROWS="".join(summary),
        LOST=r["outcomes"].get("lost",0), LATE=r["outcomes"].get("late",0),
        BYPASS=r["unintended_receipts"], DATA=data)
    for key, value in values.items():
        template = template.replace("@@"+key+"@@", str(value))
    Path(path).write_text(template, encoding="utf-8")

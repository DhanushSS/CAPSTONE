"""Generate a self-contained benchmark explorer with native, offline controls."""
from html import escape
from pathlib import Path

MODELS = (("current_only","Current message"), ("with_history","Braking + history"),
          ("both_scenarios","Mixed training"), ("five_seconds","5 s context"))
SETS = (("highway","Highway braking"), ("urban","Urban braking"),
        ("stop","Highway stop"), ("urban_stop","Urban stop"))


def pct(a):
    if a is None:
        return "—"
    return "&lt;0.01%" if 0 < a < .0001 else f"{a:.2%}"


def table(head,rows):
    top = "".join(f"<th scope='col'>{name}</th>" for name in head)
    body = "".join("<tr><th scope='row'>"+row[0]+"</th>" +
        "".join(f"<td>{v}</td>" for v in row[1:])+"</tr>" for row in rows)
    return "<div class='scroll'><table><thead><tr>"+top+"</tr></thead><tbody>"+body+"</tbody></table></div>"


def card(title,value,sub):
    return f"<div class='card'><small>{title}</small><b>{value}</b><span>{sub}</span></div>"


def section(key,title,v):
    d=v["test"]
    p=v["policies"]
    best=p["with_history"]["test"]
    f=p["five_seconds"]
    s=f["test"]
    inc=f["review_inclusive"]
    g=f["bundles"]
    rows=[]
    for model,label in MODELS:
        z=p[model]["test"]
        rows.append((label, f'{z["tp"]:,}',f'{z["fn"]:,}',f'{z["fp"]:,}',
                     pct(z["precision"]),pct(z["recall"]),pct(z["fpr"]),pct(z["f1"])))
    detail = table(["Automatic alerts","Caught","Missed","False alarms","Precision","Recall","FPR","F1"],rows)
    text = ("The training data for the braking model did not include sudden stops. "
            "Its recall drops when the driving pattern changes." if "stop" in key else
            "The two braking models differ only in the history available to the tree. Their cutoffs were selected separately on validation.")
    recent=p["with_history"]["history_strata"]
    scale=100/d["positive"]
    queue = inc["tp"]-s["tp"]
    still=inc["fn"]
    assert queue+still+s["tp"]==d["positive"]
    return f"""<div class="set {key}">
    <div class="over"><div><small>Selected test</small><h2>{title}</h2></div>
    <p>{d['receptions']:,} receptions · {d['positive']:,} positive labels<br>{d['broadcasts']:,} distinct broadcast keys · {d['receiver_files']:,} receiver files</p></div>
    {detail}
    <p>{text}</p>
    <details><summary>How much did recent history matter?</summary>
    <p>For the braking model with history, recall was {pct(recent['1']['recall'])} on receptions with a usable prior observation and {pct(recent['0']['recall'])} without one. Giving equal total weight to each unique broadcast changes F1 from {pct(best['f1'])} to {pct(p['with_history']['broadcast_weighted']['f1'])}.</p></details>
    <div class="review"><small>Analyst queue &nbsp; / &nbsp; 5 s context only</small>
    <h3>Where the {d['positive']:,} positive labels went</h3>
    <div class="strip" aria-hidden="true"><i style="width:{s['tp']*scale:.6f}%"></i><i style="width:{queue*scale:.6f}%"></i><i style="width:{still*scale:.6f}%"></i></div>
    <div class="legend"><span><b>{s['tp']:,}</b> automatic alerts</span><span><b>{queue:,}</b> review only</span><span><b>{still:,}</b> missed by both</span></div>
    <p>The queue contains {g['items']:,} receptions, including {inc['fp']-s['fp']:,} with negative labels. Local grouping turns these into <b>{g['cases']:,} review cases</b>. No human review was conducted.</p>
    <details><summary>Inspect the review workload</summary>
    <p>{g['all_positive']:,} cases contain only positive labels, {g['all_negative']:,} only negative labels and {g['mixed']:,} both. The largest case contains {g['largest']:,} receptions. Repeated notifications from one receiver and temporary sender alias are grouped for up to 10 seconds, with a maximum gap of two seconds. An unqueued reception for that pair closes its case.</p>
    <p>Automated alerts alone have a {pct(s['fpr'])} false positive rate. Treating every queued reception as an alert would raise the total to {pct(inc['fpr'])}. The queue is an exploratory workload estimate.</p></details>
    </div></div>"""


def render(result, path):
    v,c=result["radio"],result["can"]
    sets={"highway":v,**v["transfer"]}
    options=[(k,s) for k,s in SETS if k in sets]
    default=options[0][0]
    toggles="".join(f'<input type="radio" class="tab" name="split" aria-label="{s}" id="view-{k}" '+
                     ('checked' if k==default else '')+'>' for k,s in options)
    labels="".join(f'<label for="view-{k}">{s}</label>' for k,s in options)
    styles="".join(f'#view-{k}:checked ~ .set.{k}{{display:block}}'
                   f'#view-{k}:checked ~ nav label[for=view-{k}]{{color:white;background:#006854;border-color:#006854}}'
                   f'#view-{k}:focus-visible ~ nav label[for=view-{k}]{{outline:3px solid #db9700}}'
                   for k,s in options)
    pages="".join(section(k,s,sets[k]) for k,s in options)
    radio_table=table(["Test scenario","Reception count"]+[label for _,label in MODELS],
            [(s,f"{sets[k]['test']['receptions']:,}",*[pct(sets[k]["policies"][m]["test"]["recall"]) for m,_ in MODELS])
             for k,s in options])
    count=sum(o["test"]["receptions"] for o in sets.values())
    cats=c["policies"]["byte_model"]["by_category"]
    missed=sum(cats[k]["n"]-cats[k]["flagged"] for k in ("Brake Tampering","Steering Tampering"))
    overview=(card("Recorded CAN",f"{c['normal']+c['scenario']:,}","Frames from one vehicle")
            +card("Simulated V2X",f"{count:,}","Test receptions across variants")
            +card("CAN tampering missed",f"{missed:,}","Brake and steering frames"))
    radio=v["policies"]["with_history"]["test"]
    stop=v["transfer"]["stop"]["policies"]["with_history"]["test"]
    rows=[]
    for name,label in (("identifier_only","Unseen ID"),("byte_model","Byte rarity")):
        d=c["policies"][name]
        counts=d["by_category"]
        def stat(k):
            return f"{counts[k]['flagged']:,} / {counts[k]['n']:,}"
        rows.append([label,stat("DoS"),stat("Brake Tampering"),stat("Steering Tampering"),
                     pct(d["clean_test"]["fpr"]),pct(d["scenario"]["fpr"]),pct(d["scenario"]["f1"])])
    can_table=table(["Rule","Flood","Brake","Steering","Clean FPR","Scenario FPR","Scenario F1"],rows)
    sources="".join('<li><a href="https://zenodo.org/records/'+s["record"]+'">'+escape(s["filename"])+'</a> · '+
                   f"{s['size']:,} bytes<br><code>{s['sha256']}</code></li>" for s in result["sources"])
    template=Path(__file__).with_name("benchmark.template").read_text(encoding="utf-8")
    validation = ("The urban sudden-stop variant was opened after all models were frozen. Other results informed development."
                  if "urban_stop" in sets else "These highway results informed model development. Run the full study to include urban tests.")
    values=dict(styles=styles,overview=overview,validation=validation,brake=pct(radio["recall"]),stop=pct(stop["recall"]),
                radio_table=radio_table,can_table=can_table,controls=toggles,labels=labels,pages=pages,
                sources=sources,version=result["version"])
    for k,s in values.items():
        template=template.replace("@@"+k+"@@",s)
    if "@@" in template:
        raise ValueError("unfilled template")
    Path(path).write_text(template,encoding="utf-8")

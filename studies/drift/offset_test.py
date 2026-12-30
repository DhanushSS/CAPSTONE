"""Second analysis. The initial 800 drives and the two held-out cohorts never overlap."""
import argparse
import csv
import gzip
import hashlib
import io
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import random

import calibration as cal
import evidence as ev
import replay_study as study
from checkpoint import prepare, decide, U, S

COHORTS = {**study.BATCHES, "sumo_offset":(658000,100), "stops_offset":(660000,100)}
SCENARIOS = ("clean","bias","coherent","uniform","burst")
METHODS = ("fixed","two_sides","speed","raw","corrected","corrected20")
HEADER = ("cohort","seed","second","case","truth","prior",*METHODS)
DRIVE = ("cohort","seed","motion_sha","input_sha","case","bias_micro","used_seconds",
         "fit_low_tenths","fit_high_tenths","fit_status","supported_intervals")


def observations(measurements, case, amount):
    return {t:y + (amount if case!="burst" or 560<=t<=650 else 0)
            for t,y in measurements.items()}


def record(seed):
    data,digest = study.read(seed)
    study.prev.old.check_motion(data)
    assert max(abs(a[0]-b[0]) for a,b in zip(data["speeds"],data["speeds"][1:])) <= ev.ACC
    local,radio,_ = study.streams(data,"busy")
    block,window,motion,_,_ = study.prev.measurements(data)
    dist = study.travel_channel(data)
    forced = random.Random("vt-drive-offset-v1/"+str(seed)).randint(-cal.MAX_BIAS,cal.MAX_BIAS)
    details,rows = [],[]
    for kind,profiles in ((study.MAIN,("clean","bias","uniform","burst")),
                          ("coherent_both",("coherent",))):
        _,blocks,refs,_ = study.inputs(data,block,kind,dist)
        speeds = ev.speed_support(local,radio,ev.reference_bounds(refs,1200))
        speed_index = ev.Index(speeds)
        fixed = [prepare(p) for p,_,_ in blocks]
        prev = []
        for sec in range(1,121):
            tick = sec*10
            first = data["base"]["busy"][sec-1][0]
            pts,lat = window(kind,sec,"busy")
            earlier,nominal,guard = study.prev.old.decisions(first,pts,lat)
            b,rem = divmod(tick-1,50)
            chk = decide(earlier,local[tick],radio[tick],fixed[b][rem+1])
            old = guard==S or (nominal==S and motion(kind,tick))
            prev.append((earlier,chk==S,old,bool(speed_index.check(tick,50))))
        for case in profiles:
            amount = {"clean":0,"uniform":forced}.get(case,1_000_000)
            series = observations(dist,case,amount)
            model = cal.fit(cal.residuals(local,series),cal.BAD_SECONDS)
            # A negative distance outside the clean measurement contract is
            # unavailable to the uncalibrated control. Biased readings can be signed.
            raw = ev.distance_support(local,{k:v for k,v in series.items() if v>=-ev.DISTANCE})
            plain,corrected = ev.Index(speeds+raw),ev.Index(speeds+model.intervals)
            if case!="burst":
                assert model.status=="ok" and model.low<=10*amount<=model.high
            details.append([seed,data["motion_sha"],digest,case,amount,model.used,model.low,
                            model.high,model.status,len(model.intervals)])
            for sec,(earlier,chk,old,speed) in enumerate(prev,1):
                t = sec*10
                answers = (chk,old,speed,bool(plain.check(t,50)),
                           bool(corrected.check(t,50)),bool(corrected.check(t,20)))
                additions = [int(v and earlier==U) for v in answers]
                y = data["base"]["busy"][sec-1][1]
                if y!=S and case!="burst":
                    assert not additions[4] and not additions[5]
                rows.append([seed,sec,case,y,earlier,*additions])
    return details,rows


def run(dest,jobs):
    study.check_files()
    for line in (study.ROOT/"offset.sha256").read_text().splitlines():
        h,f = line.split("  ",1)
        if hashlib.sha256((study.ROOT/f).read_bytes()).hexdigest()!=h:
            raise ValueError("File changed "+f)
    dest.mkdir(parents=True,exist_ok=True)
    seen = set()
    with ProcessPoolExecutor(jobs) as pool, (dest/"offset.csv.gz").open("xb") as binary, \
            gzip.GzipFile(fileobj=binary,mode="wb",filename="",mtime=0,compresslevel=6) as out, \
            io.TextIOWrapper(out,newline="") as txt, (dest/"offset_drives.csv").open("x",newline="") as info:
        w = csv.writer(txt,lineterminator="\n")
        m = csv.writer(info,lineterminator="\n")
        w.writerow(HEADER)
        m.writerow(DRIVE)
        for label,(first,n) in COHORTS.items():
            for i,(drives,rows) in enumerate(pool.map(record,range(first,first+n)),1):
                assert len(drives)==5 and len(rows)==600
                assert drives[0][0]==first+i-1 and drives[0][1] not in seen
                seen.add(drives[0][1])
                m.writerows([label,*d] for d in drives)
                w.writerows([label,*r] for r in rows)
                if i%50==0:
                    print(label,i,"of",n,flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dest",type=Path)
    p.add_argument("--jobs",type=int,choices=range(1,13),default=4)
    opts = p.parse_args()
    run(opts.dest,opts.jobs)

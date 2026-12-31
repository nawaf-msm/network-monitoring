#!/usr/bin/env python3
"""Network connectivity monitor: latency, packet loss, outage detection."""
import argparse, json, re, statistics, subprocess, sys, time
from dataclasses import dataclass, asdict

@dataclass
class Result:
    host: str; sent: int; received: int; loss_pct: float
    latency_ms: float | None; status: str; timestamp: float

def parse_ping(output: str, host: str) -> Result:
    m = re.search(r"(\d+) packets transmitted, (\d+) received.*?([\d.]+)% packet loss", output, re.S)
    sent, recv, loss = (int(m.group(1)), int(m.group(2)), float(m.group(3))) if m else (0,0,100.0)
    lat = re.search(r"(?:rtt|round-trip).*?=\s*[\d.]+/([\d.]+)/", output)
    latency = float(lat.group(1)) if lat else None
    status = "down" if recv == 0 else ("degraded" if loss > 0 else "up")
    return Result(host, sent, recv, loss, latency, status, time.time())

def ping(host: str, count: int = 4, timeout: int = 2) -> Result:
    try:
        p = subprocess.run(["ping","-c",str(count),"-W",str(timeout),host],
                           capture_output=True, text=True, timeout=count*timeout+5)
        return parse_ping(p.stdout + p.stderr, host)
    except Exception:
        return Result(host, count, 0, 100.0, None, "down", time.time())

def summarize(results):
    lats=[r.latency_ms for r in results if r.latency_ms is not None]
    return {"checks":len(results),"up":sum(r.status=="up" for r in results),
            "down":sum(r.status=="down" for r in results),
            "avg_loss_pct": round(statistics.mean([r.loss_pct for r in results]),2) if results else 0,
            "avg_latency_ms": round(statistics.mean(lats),2) if lats else None}

def main():
    a=argparse.ArgumentParser(); a.add_argument("hosts",nargs="+")
    a.add_argument("--count",type=int,default=4); a.add_argument("--log")
    args=a.parse_args(); results=[ping(h,args.count) for h in args.hosts]
    for r in results: print(json.dumps(asdict(r)))
    print(json.dumps({"summary":summarize(results)}))
    if args.log:
        with open(args.log,"a") as f:
            for r in results: f.write(json.dumps(asdict(r))+"\n")
    return 0 if all(r.status!="down" for r in results) else 1
if __name__=="__main__": sys.exit(main())

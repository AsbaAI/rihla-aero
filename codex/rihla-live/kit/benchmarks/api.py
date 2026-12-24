"""Coût de l'API de banc dans un processus local, sans navigateur."""
import http.client
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

import psutil
root=Path(__file__).resolve().parents[1]
port=int(os.getenv("RIHLA_BENCH_PORT","18765"))
with subprocess.Popen([sys.executable,"-B","-m","uvicorn","services.main:app","--port",str(port),"--host","127.0.0.1","--no-access-log","--log-level","error"],cwd=root) as proc:
    try:
        client=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
        for _ in range(100):
            if proc.poll() is not None: raise RuntimeError("Service arrêté")
            try:
                client.connect()
                break
            except OSError:
                time.sleep(.05)
        ps=psutil.Process(proc.pid)
        def call(i):
            data=json.dumps({"flight_code":["RX101","RX102","RX103"][i%3],"busy":i%4==0,"coffee":i%7==0})
            start=time.perf_counter_ns()
            client.request('POST','/v1/route',body=data,headers={'Content-Type':'application/json'})
            response=client.getresponse()
            raw=response.read()
            elapsed=(time.perf_counter_ns()-start)*1e-6
            if response.status!=200 or json.loads(raw)['decision']!='GUIDE':
                raise ValueError("Réponse de guidage attendue")
            return elapsed,len(raw)
        for i in range(30): call(i)
        def cpu():
            c=ps.cpu_times()
            return c.user+c.system
        before=cpu()
        samples=[call(i) for i in range(1000)]
        delta=cpu()-before
        lat=sorted(x for x,y in samples)
        print(json.dumps(dict(calls=len(lat),warmup=30,server_cpu_ms_per_call=round(delta*1000/len(lat),4),
                              latency_ms_p50=round(statistics.median(lat),3),
                              latency_ms_p95=round(lat[math.ceil(.95*len(lat))-1],3),
                              avg_response_bytes=round(statistics.mean(y for x,y in samples)),
                              server_rss_end_MiB=round(ps.memory_info().rss/2**20,1)),indent=2))
    finally:
        proc.terminate()
        proc.wait(timeout=10)

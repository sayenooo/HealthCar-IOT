"""Persistent, local-only vehicle gateway server. Never generates telemetry."""
import argparse
import os
from pathlib import Path
from iot.vehicle_pilot import serve

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8513)
    p.add_argument("--db",type=Path,default=Path.home()/".healthcar"/"vehicle.sqlite3")
    p.add_argument("--profiles",type=Path,help="Reviewed vehicle-specific advisory profiles")
    p.add_argument("--open-browser",action="store_true",help="Open local website after successful bind")
    a=p.parse_args()
    a.token=os.environ.get("HEALTHCAR_PILOT_TOKEN","")
    if len(a.token)<24:
        p.error("Configure a private HEALTHCAR_PILOT_TOKEN in the trusted local environment")
    if not 1<=a.port<=65535:
        p.error("Invalid port")
    a.db=a.db.expanduser().resolve()
    a.db.parent.mkdir(parents=True,exist_ok=True)
    a.gateway_only=True
    a.research_dir=None
    print("Gateway-only mode: waiting for external telemetry; no simulation.",flush=True)
    print("Database:",a.db,flush=True)
    serve(a)

if __name__=="__main__":
    main()

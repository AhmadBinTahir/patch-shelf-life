"""Print a results file compactly."""
import json, sys


def show(o, p=""):
    for k, v in o.items():
        if k == "curves":
            continue
        if isinstance(v, dict) and "d30" in v:
            n = f"n={v['events']}/{v['packages']} ended={v['ended']} " if "events" in v else ""
            print(p + str(k), n + " ".join(f"{g}:{v[g]['est']:.3f}[{v[g]['ci'][0]:.3f},{v[g]['ci'][1]:.3f}]" for g in ("d30", "d90", "d180", "d365")))
        elif isinstance(v, dict):
            print(p + str(k)); show(v, p + "  ")
        else:
            print(p + str(k), v)


show(json.load(open(sys.argv[1])))

"""Regenerate parked-car mesh, livery and oriented obstacle sidecar."""
import json
from collections import Counter

from parking import BOXFILE, RESOURCE, plan
from geometry import write_pack
from coach import build
from livery import atlas


def main():
    sites, _ = plan()
    print(len(sites), 'sites', Counter(b.model.style for b in sites))
    RESOURCE.mkdir(exist_ok=True)
    batches = build(sites, atlas(len(sites)))
    print('Total vertices', sum(len(b['positions']) for b in batches))
    write_pack(RESOURCE/'Parked.bytes', batches)
    BOXFILE.write_text(json.dumps([b.box for b in sites],separators=(',',':'))+'\n',encoding='utf-8')


if __name__ == '__main__':
    main()

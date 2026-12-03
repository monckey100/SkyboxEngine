"""jobs.txt from prismN.json: one line per face (name W H P0 E1 E2)."""
import json, sys
faces = json.load(open(sys.argv[1])); WW, WH, CS = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
with open(sys.argv[5], 'w') as o:
    for f in faces:
        P0, P1, P2 = f['P0'], f['P1'], f['P2']
        E1 = [b - a for a, b in zip(P0, P1)]; E2 = [b - a for a, b in zip(P0, P2)]
        W, H = (WW, WH) if f['name'].startswith('wall') else (CS, CS)
        o.write(' '.join([f['name'], str(W), str(H)] + ['%.9f' % x for x in P0 + E1 + E2]) + '\n')

import sys,math,glob
def ca(f):
    d={}
    for l in open(f):
        if l.startswith(('ATOM','HETATM')) and l[12:16].strip()=='CA': d.setdefault(l[21],{})[l[22:27].strip()]=(l[17:20],tuple(float(l[30+8*i:38+8*i]) for i in range(3)),l[60:66])
    return d
ref=ca(sys.argv[1])['A']
for f in sorted(glob.glob(sys.argv[2]+'/*.pdb')):
    for ch,d in ca(f).items():
        common=[k for k in ref if k in d and d[k][0]==ref[k][0]]
        if len(common)<100: continue
        dev=max(math.dist(ref[k][1],d[k][1]) for k in common)
        bm=sum(ref[k][2]==d[k][2] for k in common)
        if dev<5: print(f.split('/')[-1],ch,len(common),'maxdev %.3f'%dev,'bfac_match',bm)

import json,sys,pathlib
a,b=map(pathlib.Path,sys.argv[1:3])
def leaves(o,p=''):
    if isinstance(o,dict):
        for k,v in o.items(): yield from leaves(v,f'{p}/{k}')
    elif isinstance(o,list):
        for i,v in enumerate(o): yield from leaves(v,f'{p}[{i}]')
    else: yield p,o
out=[]
for f in sorted(x for d in ("explain","detail","translate","evidence") for x in (b/d).glob("*.json")):
    r=f.relative_to(b); A=dict(leaves(json.load(open(a/r)))); B=dict(leaves(json.load(open(f))))
    for k in sorted(set(A)|set(B)):
        if A.get(k,'<無>')!=B.get(k,'<無>'): out.append((str(r),k,A.get(k,'<無>'),B.get(k,'<無>')))
json.dump(out,open(sys.argv[3],'w'),ensure_ascii=False,indent=1)
for r,k,x,y in out: print(r,k)
print('changed leaves:',len(out))

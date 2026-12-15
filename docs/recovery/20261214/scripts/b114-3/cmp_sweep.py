# 比較前一批（基準）與本批的全面點選結果與回歸測試；allow=允許變動的卡片鍵（逗號分隔，可空）
import json,sys,collections
base,new,allow=sys.argv[1],sys.argv[2],set(filter(None,(sys.argv[4] if len(sys.argv)>4 else '').split(',')))
out={}
for vp in ['phone','desktop']:
    A=json.load(open(f'{base}/N-{vp}.json'));B=json.load(open(f'{new}/N-{vp}.json'))
    ch=[k for k in B['res'] if A['res'].get(k)!=B['res'][k]]
    vis=collections.Counter(k[:3] for k,v in B['res'].items() if v['mine'])
    RA=json.load(open(f'{base}/regN-{vp}.json'));RB=json.load(open(f'{new}/regN-{vp}.json'))
    td=[k for k in set(RA['texts'])|set(RB['texts']) if RA['texts'].get(k)!=RB['texts'].get(k)]
    out[vp]=dict(checked=B['meta']['checked'],errors=len(B['meta']['errors']),hscroll=len(B['meta']['hscroll']),vis=dict(sorted(vis.items())),total=sum(vis.values()),
      changedCards=ch,unexpectedCards=[k for k in ch if k not in allow],reg=dict(pass_=RB['pass'],fail=RB['fail'],errors=RB['errors'],textDiff=td))
json.dump(out,open(sys.argv[3],'w'),ensure_ascii=False,indent=1)
for vp,o in out.items(): print(vp,o['checked'],'err',o['errors'],'hs',o['hscroll'],'total',o['total'],'114',o['vis'].get('114'),'changed',o['changedCards'],'reg',o['reg']['pass_'],'textDiff',o['reg']['textDiff'])

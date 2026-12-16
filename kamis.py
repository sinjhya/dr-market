import json,os,urllib.parse,urllib.request
def key():
    k=os.environ.get('KAMIS_KEY')
    if k:return k.strip()
    return open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'.kamis_key')).read().strip()
def get(ctg,item,d1,d2,extra=None,rows=1000):
    K=key();out=[];page=1
    while True:
        q={'serviceKey':K,'pageNo':page,'numOfRows':rows,'cond[exmn_ymd::GTE]':d1,'cond[exmn_ymd::LTE]':d2,'cond[ctgry_cd::EQ]':ctg,'cond[item_cd::EQ]':item,'returnType':'json'}
        if extra:q.update(extra)
        u='https://apis.data.go.kr/B552845/perDay/price?'+urllib.parse.urlencode(q)
        raw=urllib.request.urlopen(u,timeout=40).read().decode('utf-8','replace')
        try:j=json.loads(raw)
        except ValueError:raise RuntimeError('aT 응답이 JSON이 아님: '+raw[:200].replace(K,'***'))
        b=j['response']['body'];it=b.get('items') or {};it=it.get('item',[]) if isinstance(it,dict) else it
        if isinstance(it,dict):it=[it]
        out+=it
        if len(out)>=int(b.get('totalCount',0)) or not it:break
        page+=1
    return out

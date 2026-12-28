"""Bulk and block deals and insider trades from NSE's public website, kept as daily totals per stock (no names)."""
import requests,time,json,gzip,calendar,csv,io,re,collections
def new():
    s=requests.Session(); s.headers.update({'User-Agent':'Mozilla/5.0','Accept':'application/json,text/plain,*/*'}); s.get('https://www.nseindia.com/companies-listing/corporate-filings-insider-trading',timeout=25); return s
s=new(); bad=collections.Counter()
def get(n,u,js):
    global s
    for k in range(3):
        try:
            r=s.get(u,timeout=90)
            if r.status_code==200: return r.json() if js else r.text
        except Exception as e: print('LOOK',n,str(e)[:80])
        time.sleep(8*(k+1)); s=new()
    bad[n]+=1; return None
num=lambda x: float(re.sub(r'[^0-9.\-]','',str(x or '0')) or 0) if re.sub(r'[^0-9.\-]','',str(x or '0')) not in('','-','.') else 0.
INST=re.compile(r'FUND|MUTUAL|INSURANCE|PENSION|MORGAN|GOLDMAN|SOCIETE|MERRILL|CITIGROUP|CREDIT SUISSE|UBS|NOMURA|BNP|DEUTSCHE|BARCLAYS|HSBC|JPMORGAN|J\.? ?P\.? ?MORGAN|BOFA|BLACKROCK|VANGUARD|TRUST|AMC|ASSET MANAGEMENT|LIFE|SOVEREIGN|GOVERNMENT|MAURITIUS|SINGAPORE|PTE|LLC|CAPITAL GROUP|FIDELITY|ABU DHABI|MONETARY')
months=[(y,m) for y in range(2011,2027) for m in range(1,13)]
for kind in('bulk_deals','block_deals'):
    A=collections.defaultdict(lambda:[0.,0.,0.,0.]); rows=0; first=True
    for y,m in months:
        a='01-%02d-%d'%(m,y); b='%02d-%02d-%d'%(calendar.monthrange(y,m)[1],m,y)
        t=get(kind,f'https://www.nseindia.com/api/historicalOR/bulk-block-short-deals?optionType={kind}&from={a}&to={b}&csv=true',False)
        if not t: continue
        R=list(csv.reader(io.StringIO(t.lstrip('\ufeff'))))
        if first: print('LOOK',kind,len(R),R[:2]); first=False
        for x in R[1:]:
            if len(x)<7: continue
            d,sym,_,cl,side,q,p=[z.strip() for z in x[:7]]; v=num(q)*num(p)/1e7; k=(sym,d); i=0 if side.upper().startswith('B') else 1; A[k][i]+=v; rows+=1
            if INST.search(cl.upper()): A[k][2+i]+=v
        time.sleep(1.2)
    with gzip.open(f'out/{kind}.json.gz','wt') as f: json.dump([[*k,*[round(z,3) for z in v]] for k,v in A.items()],f)
    print('LOOK',kind,'rows',rows,'stock-days',len(A),'months failed',bad[kind],flush=True)
A=collections.defaultdict(lambda:[0.,0]); rows=0; modes=collections.Counter()
for y,m in months:
    if y<2014: continue
    a='01-%02d-%d'%(m,y); b='%02d-%02d-%d'%(calendar.monthrange(y,m)[1],m,y); j=get('insider',f'https://www.nseindia.com/api/corporates-pit?index=equities&from_date={a}&to_date={b}',True); j=(j or {}).get('data',[]) if isinstance(j,dict) else (j or [])
    if y in(2018,) and m==1 and j: print('LOOK insider',json.dumps({k:v for k,v in j[0].items() if 'Name' not in k and k!='company'})[:900])
    for x in j:
        md=str(x.get('acqMode')); modes[md]+=1; sec=str(x.get('secType','')).lower()
        if 'market' not in md.lower() or 'equity' not in sec: continue
        who='promoter' if 'romoter' in str(x.get('personCategory')) else 'other'; side=str(x.get('tdpTransactionType') or md); side='sell' if 'sell' in side.lower() or 'sale' in side.lower() or 'disposal' in side.lower() else 'buy'
        k=(str(x.get('symbol')),str(x.get('date')),who,side); A[k][0]+=num(x.get('secVal'))/1e7; A[k][1]+=1; rows+=1
    time.sleep(1.2)
with gzip.open('out/insider.json.gz','wt') as f: json.dump([[*k,round(v[0],4),v[1]] for k,v in A.items()],f)
print('LOOK insider rows',rows,'kept',len(A),modes.most_common(12),'months failed',bad['insider'])

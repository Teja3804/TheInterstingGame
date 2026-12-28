"""Does NSE's or BSE's public website give past company results dates for free? Reads a few pages, saves nothing."""
import requests,time
s=requests.Session(); s.headers.update({'User-Agent':'Mozilla/5.0','Accept':'application/json,text/plain,*/*'})
def t(n,u,**k):
    try:
        r=s.get(u,timeout=25,**k); print('LOOK',n,r.status_code,len(r.text),r.text[:330].replace('\n',' '))
    except Exception as e: print('LOOK',n,'ERR',str(e)[:160])
    time.sleep(2)
t('nse page','https://www.nseindia.com/companies-listing/corporate-filings-board-meetings')
for a,b in(('01-01-2013','31-01-2013'),('01-10-2026','31-10-2026')): t('nse board meetings '+a,f'https://www.nseindia.com/api/corporate-board-meetings?index=equities&from_date={a}&to_date={b}')
t('bse page','https://www.bseindia.com/corporates/board_meeting.aspx')
for a,b in(('20130101','20130131'),('20260101','20260131')): t('bse board meetings '+a,f'https://api.bseindia.com/BseIndiaAPI/api/BoardMeeting/w?ddlcategorys=&fromdate={a}&todate={b}&scripcode=&segment=0&strSearch=',headers={'Referer':'https://www.bseindia.com/'})

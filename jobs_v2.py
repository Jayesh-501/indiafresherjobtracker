"""Freshers Jobs India. No sends unless explicitly run in live mode."""
import collections
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

import requests

CHANNEL = '@freshersjobsindia24'
BOT = 'freshers_job_daily_bot'
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
NOW = dt.datetime.now(IST)
DAY = NOW.date().isoformat()
SOURCES = {
    'gh': '''
        stripe:Stripe groww:Groww cloudflare:Cloudflare twilio:Twilio 
        databricks:Databricks okta:Okta rubrik:Rubrik glance:Glance 
        inmobi:InMobi rzr:RZR_Global gleanwork:Glean celonis:Celonis 
        knowbe4:KnowBe4 instawork:Instawork machinify-india:Machinify capco:Capco 
        smartsheet:Smartsheet coherehealth:Cohere_Health acurussolutions:Acurus_Solutions altevarcm:Alteva_RCM 
        truveta:Truveta redwoodsoftware:Redwood_Software alphagrepsecurities:AlphaGrep mitsogoinc:Mitsogo 
        accordionindia:Accordion flexport:Flexport energyexemplarllc:Energy_Exemplar yipitdatajobs:YipitData 
        commvault:Commvault spauldingridge:Spaulding_Ridge worldquant:WorldQuant globalhealthcareexchangeinc:GHX 
        ethoslife:Ethos taketwo:Take-Two razorpaysoftwareprivatelimited:Razorpay
    '''.split(),
    'lever': '''
        meesho:Meesho fampay:Fam paytm:Paytm pditechnologies:PDI_Technologies 
        dozee:Dozee termgrid:Termgrid weloglobal:Welo_Data thinkahead:AHEAD 
        drivetrain:Drivetrain brillio-2:Brillio lingarogroup:Lingaro ion:ION 
        paytmpayments:Paytm_Payments_Services
    '''.split(),
    'ash': '''
        notion:Notion saturnlabs:Saturn_Labs verint:Verint aiprise:AiPrise 
        certifyos:CertifyOS bolna:Bolna sentilink:SentiLink rezolv:Rezolv 
        ontic:Ontic Abound:Abound
    '''.split(),
}
ENDPOINT = {
    'gh': 'https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true',
    'lever': 'https://api.lever.co/v0/postings/{}?mode=json',
    'ash': 'https://api.ashbyhq.com/posting-api/job-board/{}'
}
ALLOWED = ('greenhouse.io','lever.co','ashbyhq.com','stripe.com','razorpay.com','phonepe.com',
           'groww.in','postman.com','cloudflare.com','twilio.com','databricks.com','okta.com',
           'rubrik.com','glance.com','inmobi.com','chargebee.com','myntra.com','navi.com',
           'innovaccer.com','meesho.io','meesho.com','sprinto.com','browserstack.com','deel.com')
CITIES = r'India|Pune|Bengaluru|Bangalore|Hyderabad|Mumbai|New Delhi|Delhi|Noida|Gurgaon|Gurugram|Chennai|Ahmedabad|Kolkata|Indore|Jaipur|Nagpur|Kochi|Coimbatore|Aurangabad|Chhatrapati Sambhajinagar|Chandigarh|Thane|Mohali|Vadodara|Mysuru|Navi Mumbai|Bhubaneswar|Visakhapatnam|Trivandrum'
ENTRY = r'\b(?:freshers?|new grad(?:uate)?s?|graduate trainee|trainee|entry[- ]level|apprentice|junior|intern(?:ship)?|campus hire|no prior experience)\b'
SENIOR = r'\b(?:senior|sr|manager|lead|principal|director|head|staff|vp|architect|chief|iii|iv|expert|dgm|agm|gm|avp|svp|evp|president|deputy|mid|midlevel|associate director|leadership|leader|supervisor)\b'
EDU = r'\b(?:B\.?\s?(?:CA|Tech|Sc|Pharm|Com|BA)|M\.?\s?(?:CA|Tech|Sc|Pharm|Com|BA)|B\.E\.?|any graduate|graduation|graduate degree|bachelor(?:’s|.s|s)? degree|master(?:’s|.s|s)? degree|diploma|life sciences|nursing|CPC|12th pass)\b'
YEARS = re.compile(r'\b(\d{1,2})(?:\s*(?:-|–|to)\s*(\d{1,2}))?\s*\+?\s*(?:years?|yrs?)\b',re.I)
SKILLS = ['Excel','SQL','Power BI','Python','Tableau','Java','JavaScript','React','AWS','SAP','KYC','AML','ICD-10','CPT','Medical terminology','Accounting','Communication']
GROUPS = [
    ('MedicalCoding',r'medical cod|medical bill|clinical|pharmacovigilance|medical scribe|healthcare|claims analyst|revenue cycle|AR caller'),
    ('Voice',r'voice process|telecall|call cent|phone support'),
    ('Analytics',r'analyst|data |business intelligence|reporting|MIS executive'),
    ('Finance',r'credit|financ|payment|accounting|audit|banking|tax |fraud|risk'),
    ('HR',r'recruit|human resources|talent acquisition|\bHR\b'),
    ('IT',r'engineer|software|developer|technical|programmer|testing|cloud|QA\b'),
    ('Operations',r'operations|support|associate|executive|process|quality|customer|administrat|verification')
]

def has(pattern, text):
    return re.search(pattern, text, re.I)

def plain(raw):
    s = html.unescape(str(raw or ''))
    return ' '.join(html.unescape(re.sub(r'<[^>]*>', ' ', s)).split())

def trusted(url):
    try:
        p = urlsplit(url)
        return (p.scheme == 'https' and not p.username and p.port in (None,443)
                and p.path not in ('','/','/jobs','/careers')
                and any(p.hostname == h or (p.hostname or '').endswith('.'+h) for h in ALLOWED))
    except ValueError:
        return False

def read_board(item):
    kind, spec = item
    slug, label = spec.split(':')
    key = kind + '/' + slug
    rows = []
    try:
        res = requests.get(ENDPOINT[kind].format(slug),timeout=(5,20))
        res.raise_for_status()
        body = res.json()
        for j in (body if kind=='lever' else body['jobs']):
            if j.get('isListed') is False:
                continue
            if kind == 'gh':
                loc, url, desc = j['location']['name'], j['absolute_url'], j.get('content')
            elif kind == 'ash':
                loc, url, desc = j['location'], j['jobUrl'], j.get('descriptionPlain')
                if j.get('isRemote'):
                    loc += ' (Remote)'
            else:
                loc, url = j['categories'].get('location',''), j['hostedUrl']
                desc = ' '.join([j.get('descriptionPlain') or '']+[x['content'] for x in j.get('lists',[])])
                if j.get('workplaceType') == 'remote':
                    loc += ' (Remote)'
            if not has(r'\b('+CITIES+r')\b',loc or ''):
                continue
            rows.append((key+'/'+str(j['id']),label.replace('_',' '),plain(j.get('title') or j.get('text')),plain(loc),url,plain(desc),j.get('first_published') or j.get('publishedAt') or j.get('createdAt')))
        count = len(body if kind=='lever' else body['jobs'])
        return key, rows, count, ''
    except (requests.RequestException,KeyError,ValueError,TypeError,AttributeError) as e:
        return key, [], 0, str(getattr(getattr(e,'response',None),'status_code',None) or type(e).__name__)

def classify(row):
    ident, company, title, loc, url, desc, stamp = row
    if not has(r'\b('+CITIES+r')\b',loc):
        return 'outside India'
    if not trusted(url) or not title or not desc or len(title)>125:
        return 'missing details or unsupported URL'
    if has(r'\b(?:4|5|6|7|8|9|10)\+?\s*(?:yrs?|years?)\b', title) or has(SENIOR,title) or has(r'\bunpaid\b|registration fee required|pay a deposit|must (?:be based|reside) in (?:the )?(?:US|UK|United States)\b',desc):
        return 'seniority or exclusions'
    if has(r'\bintern(?:ship)?\b',title) and not has(r'\b(paid internship|stipend|internship is paid)\b',desc):
        return 'internship pay unclear'
    spans = [m for m in YEARS.finditer(desc) if has(r'experience|minimum|at least|working|hands.on|background|\bin (?:a |an |[a-z]+ing\b)',desc[max(0,m.start()-38):m.end()+45])]
    if any(int(m[1])>3 or int(m[2] or 0)>3 for m in spans):
        return 'experience outside range'
    if has(r'\b(?:four|five|six|seven|eight|nine|ten) (?:or more )?years? (?:of )?(?:relevant |professional )?experience',desc):
        return 'experience outside range'
    exp = max(spans,key=lambda m:int(m[1]))[0] if spans else ''
    entry = has(ENTRY,title) or has(r'\b(freshers? (?:can|may|are)|no (?:prior )?experience (?:is )?required|recent graduates? welcome)\b',desc)
    if not exp and not entry:
        return 'no entry evidence'
    if not exp:
        exp = ('Freshers' if entry[0].lower().startswith('fresher') else entry[0]) + ' · see listing'
    remote = bool(has(r'\bremote\b|work from home',loc+' '+title))
    city = has(r'\b('+CITIES+r')\b',loc)[0]
    city = {'bangalore':'Bengaluru','gurgaon':'Gurugram'}.get(city.lower(),city.title())
    mode = 'Remote' if remote else ('Hybrid' if has('hybrid',loc+' '+title) else '')
    shift = has(r'\b(?:US|UK|Australian|USA|United States|United Kingdom)[ -](?:shift|hours|business hours|time zone)s?\b',desc+' '+title)
    group = next((g for g,rx in GROUPS if has(rx,title)), 'Graduate')
    if has(r'non[- ]voice',title):
        group = 'NonVoice'
    if remote:
        group = 'InternationalRemote' if shift else 'RemoteIndia'
    if remote and not has(r'\bindia\b',loc) and has(r'\b(USA|UK|United States|Europe)\b',loc):
        return 'ambiguous region'
    domain = ''
    if has('field sales experience from healthcare',desc):
        domain = 'Field operations or field sales in healthcare or hospitals'
    elif has('distribution sales in fintech',desc):
        domain = 'Distribution sales in fintech, banking or EDC sales'
    degree = list(dict.fromkeys(m[0] for m in re.finditer(EDU,desc,re.I)))[:4]
    skills = [s for s in SKILLS if has(r'\b'+re.escape(s)+r'\b',desc)][:4]
    date = ''
    if stamp:
        try:
            posted = dt.datetime.fromtimestamp(stamp/1000,IST) if isinstance(stamp,int) else dt.datetime.fromisoformat(stamp.replace('Z','+00:00')).astimezone(IST)
            age = (NOW-posted).days
            if age>45 or age < -1:
                return 'outside freshness window'
            date = posted.date().isoformat()
        except (ValueError,TypeError,OverflowError):
            pass
    # Require a confirmed role page plus independent eligibility evidence.
    score = 65 + (15 if date and age<=14 else 0) + (10 if degree else 0) + (5 if mode else 0)
    score = min(100, score + (10 if skills else 0) + (5 if exp and spans else 0))
    if score<80:
        return 'review needed'
    return dict(domain=domain,id=ident,company=company,title=title,city=city,loc=loc[:85],url=url,exp=exp,
                group=group,mode=mode,shift=shift[0] if shift else '',degree=degree,skills=skills,score=score,date=date)

def valid_link(j):
    try:
        with requests.get(j['url'],timeout=(4,10),allow_redirects=False,stream=True) as r:
            if r.status_code!=200 or 'html' not in r.headers.get('Content-Type',''):
                return False
            text = plain(r.content[:1500000].decode('utf-8','replace')).lower()
            return j['title'].lower() in text and not has(r'this (?:job|position) is no longer (?:open|available)|this job has expired',text)
    except requests.RequestException:
        return False

def keys(j):
    norm = lambda s: re.sub('[^a-z0-9]','',s.lower())
    return [j['id'],j['url'].split('#')[0],norm(j['company']+' '+j['title']+' '+j['city'])]

def render(j):
    esc = html.escape
    tags = '#'+j['group']+' #'+re.sub(r'\W','',j['city'])
    lines = [f"<b>{esc(j['title'])}</b>",esc(j['company'])+' · '+esc(j['loc']),
             'Experience · '+esc(j['exp'])]
    for label,value in [('Background',j['domain']),('Mode',j['mode']),('Shift mentioned',j['shift']),('Education mentioned',', '.join(j['degree'])),('Skills',', '.join(j['skills'])),('Listed',j['date'])]:
        if value:
            lines.append(label+' · '+esc(value))
    lines.append('<a href="'+esc(j['url'])+'">Apply early · Official listing</a>')
    return '\n'.join(lines+[tags])

def tg(method, **payload):
    try:
        r = requests.post('https://api.telegram.org/bot'+os.environ['TELEGRAM_BOT_TOKEN']+'/'+method,json=payload,timeout=15)
        data = r.json()
        if data.get('ok'):
            return data['result']
        raise RuntimeError('Telegram '+method+' returned '+str(r.status_code))
    except (ValueError,requests.RequestException):
        raise RuntimeError('Telegram connection error in '+method) from None

def check():
    bot = tg('getMe')
    chat = tg('getChat',chat_id=CHANNEL)
    member = tg('getChatMember',chat_id=chat['id'],user_id=bot['id'])
    if chat['type']!='channel' or not member.get('can_post_messages') or bot['username'].lower()!=BOT:
        raise SystemExit('Check channel permission or bot identity')
    print('Channel verified',CHANNEL)

def persist(state):
    path = Path('published.json')
    path.write_text(json.dumps(state,ensure_ascii=False,indent=1)+'\n',encoding='utf8')
    for cmd in [['add','--','published.json'],['commit','-m','Record channel batch [skip ci]','--','published.json'],['push','origin','HEAD:main']]:
        subprocess.run(['git',*cmd],check=True)

def dispatch(batch, state, slot):
    # Reserve before sending. On an ambiguous timeout, require review instead of re-posting.
    record = dict(day=DAY,slot=slot,status='reserved',keys=[k for j in batch for k in keys(j)],count=len(batch))
    state.append(record)
    persist(state)
    result = tg('sendMessage',chat_id=CHANNEL,text=message(batch),parse_mode='HTML',
                link_preview_options={'is_disabled':True},
                reply_markup={'inline_keyboard':[[{'text':'Apply · '+j['company'],'url':j['url']}] for j in batch]})
    record.update(status='published',message_id=result['message_id'])
    persist(state)

def message(batch):
    return '\n\n'.join(render(j) for j in batch)+'\n\nCheck eligibility before applying. Never pay a recruitment fee.\n'+CHANNEL

def collect(mode):
    boards = [(k,b) for k,v in SOURCES.items() for b in v]
    results = list(ThreadPoolExecutor(5).map(read_board,boards))
    state = json.loads(Path('published.json').read_text()) if Path('published.json').exists() else []
    if any(r['status']=='reserved' for r in state):
        print('::warning::Review pending publication in published.json before retrying it.')
    seen = {key for r in state for key in r['keys']}
    legacy = json.loads(Path('seen_jobs.json').read_text() or '[]') if Path('seen_jobs.json').exists() else []
    today = [r for r in state if r['day']==DAY]
    pool, rejected, failed = [], collections.Counter(), []
    counts = []
    for board,rows,n,error in results:
        if error:
            failed.append(board+' '+error)
        else:
            counts.append(board+'='+str(len(rows)))
        for row in rows:
            j = classify(row)
            if isinstance(j,str):
                rejected[j]+=1
            elif set(keys(j)) & seen or 'gh_'+j['id'].split('/')[-1] in legacy:
                rejected['already seen']+=1
            else:
                seen.update(keys(j))
                pool.append(j)
    pool.sort(key=lambda j:(j['date'],j['score']),reverse=True)
    sample = pool[:60]
    valid = [j for j,v in zip(sample,ThreadPoolExecutor(4).map(valid_link,sample)) if v]
    rejected['link not confirmed']=len(sample)-len(valid)
    hour = NOW.hour
    slot = (hour-8)*60+NOW.minute
    slot = slot//90
    ready = 0<=slot<9 and not any(r['slot']==slot for r in today)
    preferred = ['Graduate','IT','Analytics','Operations','Finance','MedicalCoding','HR','RemoteIndia','InternationalRemote'][slot%9]
    def ranking(j):
        years = re.match(r'\d+',j['exp'])
        minimum = int(years[0]) if years else 0
        return (minimum>1, j['group']!=preferred, minimum)
    valid.sort(key=ranking)
    batch = []
    for j in valid:
        if len(batch)>=3:
            break
        if any(x['company']==j['company'] or x['city']==j['city'] for x in batch):
            continue
        if len(message(batch+[j]))<3600:
            batch.append(j)
    summary = [f'## {DAY} · {mode} · India job tracker',
        f'{len(results)-len(failed)} boards responding / {len(results)} attempted',
        f'{sum(x[2] for x in results)} jobs scanned · {sum(len(x[1]) for x in results)} India location hits',
        f'{len(pool)} eligible before link checks · {len(valid)} links verified in first {len(sample)}',
        f'{sum(r["count"] for r in today if r["status"]=="published")} published today before this run',
        'Skipped · '+str(dict(rejected)), 'Unavailable · '+', '.join(failed), 'India by board · '+', '.join(counts), 'Unconfirmed links · '+', '.join(j['id'] for j in sample if j not in valid)]
    for j in valid:
        summary.append('- '+html.escape(j['company']+' | '+j['title']+' | '+j['city']+' | '+j['exp']+' | '+str(j['score']))+' '+j['url'])
    if batch:
        summary.extend(['### Next batch (subject to availability)', ' • '.join(html.escape(j['company']+' — '+j['title']+' ('+j['city']+')') for j in batch)])
    print('\n'.join(summary))
    if 'GITHUB_STEP_SUMMARY' in os.environ:
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
            f.write('\n\n'.join(summary)+'\n')
    if not any(x[2] for x in results):
        raise SystemExit('All sources empty or unavailable')
    if batch:
        print('Preview',message(batch))
    if mode=='live' and ready and batch:
        check()
        dispatch(batch,state,slot)
        post = 'https://t.me/'+CHANNEL[1:]+'/'+str(state[-1]['message_id'])
        print('Published',len(batch),'jobs',post)
        if 'GITHUB_STEP_SUMMARY' in os.environ:
            with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
                f.write(f'\n\n[Published {len(batch)} jobs]({post})\n')
    else:
        print('No publication · preview, quiet hours, occupied slot or no new matches')

def selftest():
    def sample(title='Analyst',loc='Pune',desc='BCA with 0-2 years of experience with SQL'):
        return classify(('test/1','Sample',title,loc,'https://jobs.lever.co/demo/1',desc,DAY+'T00:00:00+05:30'))
    assert isinstance(sample(),dict)
    assert sample(loc='Bangalore')['city']=='Bengaluru'
    assert sample('Medical Coder')['group']=='MedicalCoding'
    assert sample(loc='Remote India',desc='UK shift. 1 year of experience')['group']=='InternationalRemote'
    assert isinstance(sample(loc='US Remote'),str)
    assert isinstance(sample('Senior Analyst'),str)
    assert isinstance(sample('Team Leader'),str)
    assert isinstance(sample('Payments - DGM - Delhi'),str)
    assert isinstance(sample('Mid Level Developer'),str)
    assert isinstance(sample(desc='5 years of experience'),str)
    assert isinstance(sample('Intern',desc='Unpaid internship'),str)
    assert isinstance(sample('Internal Systems',desc='Excel'),str)
    assert not trusted('https://jobs.lever.co.bad.example/demo/1')
    assert not trusted('http://localhost/1')
    assert '&lt;' in render(sample('Analyst <Test>'))
    assert len(set(keys(sample())+keys(sample())))==3
    from unittest.mock import patch
    with patch(__name__+'.tg',return_value={'message_id':123}) as api, patch(__name__+'.persist') as save:
        state = []
        dispatch([sample()],state,0)
        api.assert_called_once()
        assert api.call_args.kwargs['chat_id']=='@freshersjobsindia24'
        assert state[0]['status']=='published' and save.call_count==2
        assert set(keys(sample())) & set(state[0]['keys'])
        api.reset_mock()
        save.side_effect = OSError('simulated write failure')
        try:
            dispatch([sample()],[],1)
        except OSError:
            pass
        api.assert_not_called()
    print('Filter, HTML, duplicate and destination checks passed')

if __name__=='__main__':
    selftest()
    mode = sys.argv[1] if len(sys.argv)>1 else 'preview'
    if mode=='check':
        check()
    elif mode in ('preview','live'):
        collect(mode)
    elif mode!='test':
        raise SystemExit('Unknown command')

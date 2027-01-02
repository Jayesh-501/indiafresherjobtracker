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
# The checked-in registry is also the human-readable company list on GitHub.
import csv
SOURCES = {}
PORTALS = {}
with (Path('companies_v3.csv') if Path('companies_v3.csv').exists() else Path('companies.csv')).open(encoding='utf-8-sig',newline='') as registry:
    for record in csv.DictReader(registry):
        kind, slug, company = record['Type'], record['Board'], record['Company']
        if kind not in ('gh','lever','ash','sr','rc','pe','portal') or not re.fullmatch(r'[A-Za-z0-9_-]+',slug):
            raise ValueError('Invalid board identifier')
        if kind=='portal':
            PORTALS[company] = record['Listings URL']
        SOURCES.setdefault(kind,[]).append(slug+':'+company.replace(' ','_'))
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
ENTRY = r'\b(?:freshers?|new grad(?:uate)?s?|graduate engineer trainee|graduate trainee|management trainee|campus graduate|graduate program(?:me)?|apprenticeship|zero experience|trainee|entry[- ]level|apprentice|junior|intern(?:ship)?|campus hire|no prior experience)\b'
SENIOR = r'\b(?:senior|sr|manager|lead|principal|director|head|staff|vp|architect|chief|iii|iv|expert|dgm|agm|gm|avp|svp|evp|president|deputy|mid|midlevel|associate director|leadership|leader|supervisor)\b'
EDU = r'\b(?:B\.?\s?(?:CA|Tech|Sc|Pharm|Com|BA)|M\.?\s?(?:CA|Tech|Sc|Pharm|Com|BA)|B\.E\.?|any graduate|graduation|graduate degree|bachelor(?:’s|.s|s)? degree|master(?:’s|.s|s)? degree|diploma|life sciences|nursing|CPC|12th pass)\b'
YEARS = re.compile(r'\b(\d{1,2})(?:\s*(?:-|–|to)\s*(\d{1,2}))?\s*\+?\s*(?:years?|yrs?)\b',re.I)
SKILLS = ['Excel','SQL','Power BI','Python','Tableau','Java','JavaScript','React','AWS','SAP','KYC','AML','ICD-10','CPT','Medical terminology','Accounting','Communication']
GROUPS = [
    ('MedicalCoding',r'medical cod|medical bill|inpatient cod|outpatient cod|ICD-10|HCC cod|CPC cod|denial management|revenue cycle|clinical|pharmacovigilance|medical scribe|healthcare|claims analyst|revenue cycle|AR caller'),
    ('Voice',r'voice process|telecall|call cent|phone support'),
    ('Analytics',r'analyst|data |business intelligence|reporting|MIS executive'),
    ('Finance',r'credit|financ|payment|accounting|audit|banking|mortgage|loan|underwriting|kyc|aml analyst|tax |fraud|risk'),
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

ALLOWED += ('jobs.personio.com','recruitee.com','jobs.smartrecruiters.com', 'careers.smartrecruiters.com', 'canonical.com',
            'gitlab.com','grafana.com','mongodb.com','remote.com','elastic.co','coinbase.com',
            'datadoghq.com','airbnb.com','careers.infosys.com') + tuple(urlsplit(u).hostname for u in PORTALS.values())
CITIES += r'|Mangalore|Mangaluru|Mysore|Thiruvananthapuram|Cochin|Bhubaneshwar|Gandhinagar|Nashik|Raipur|Surat|Lucknow|Patna|Bhopal|Faridabad|Ghaziabad|Kozhikode|Vijayawada|Guwahati|Karnataka|Maharashtra|Telangana|Tamil Nadu|Kerala|Uttar Pradesh|West Bengal|Haryana|Andhra Pradesh|Gujarat|Rajasthan|Madhya Pradesh|Odisha'
WORLD = r'\b(?:worldwide|world[- ]wide|anywhere in the world|global remote|remote globally|remote anywhere|anywhere globally)\b'

def region(loc, title, desc):
    loc = plain(loc)
    if has(r'\b(?:excluding|except|outside|not available in|not open to|cannot hire in)\s+(?:candidates in )?India\b',loc+' '+desc):
        return ''
    if has(r'\b(?:remote|work from home)\b',loc+' '+title) and has(r'\b(?:US|USA|UK|Europe|Canada|United States|EU)[ -]only\b|(?:must|need to) (?:be based|reside|live|be located|be authorized to work) in (?:the )?(?:USA?|UK|United States|Canada|United Kingdom|Europe)\b',desc):
        return ''
    if has(r'\b('+CITIES+r')\b',loc):
        return loc
    if not has(r'\bremote\b|work from (?:home|anywhere)|worldwide',loc+' '+title):
        return ''
    if has(r'\b(?:USA?|UK|United States|United Kingdom|Canada|Europe|EMEA|LATAM|Americas|EU|Australia|only|excluding|except|outside)\b',loc):
        return ''
    if has(r'(?:must|need to|required to|only|restricted to|limited to).{0,40}(?:reside|based|located|authorized to work|right to work|work authori[sz]ation|residents|citizens)|(?:US|UK|Europe|EU|Canada|USA|Australia|United States|EMEA)[ -]only|(?:excluding|except|outside of) India',desc):
        return ''
    if has(r'\b(?:APAC|Asia|Africa|Latin America|North America|South America|Germany|France|Brazil|Japan|Singapore|Philippines)\b',loc):
        return ''
    if has(WORLD,loc) or re.fullmatch(r'(?:remote[ ,/()-]*)?(?:anywhere|global)(?:[ ,/()-]*remote)?',loc,re.I):
        return 'Remote · Worldwide'
    if re.fullmatch(r'remote(?: \(remote\))?',loc,re.I) and has(r'\b(?:work from anywhere in the world|open to candidates worldwide|hiring worldwide)\b',desc):
        return 'Remote · Worldwide'
    return ''

from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

def public_get(url, **kwargs):
    r = requests.get(url,timeout=(4,9),allow_redirects=False,**kwargs)
    if r.status_code != 200:
        raise ValueError('HTTP '+str(r.status_code))
    return r


FOCUS = 'medical cod|medical bill|claims|revenue cycle|denial management|rcm|clinical|pharmacovigilance|underwrit|bank|mortgage|finance|loan|kyc|aml|back.office|non.voice|process|operations|customer|support|data entry|coordinator|recruit|associate|executive|analyst|audit|account|billing|clerical|human resources'
PAGES = {}

def rank_title(s):
    return (not bool(has(ENTRY,s)),not bool(has(FOCUS,s)))

def smart_pages(api):
    jobs = {}
    for offset in range(0,200,50):
        try:
            page = public_get(api,params={'country':'in','limit':50,'offset':offset}).json()
        except (ValueError,requests.RequestException):
            if not jobs: raise
            break
        data = page['content']
        before = len(jobs)
        jobs.update((j['id'],j) for j in data if j.get('id'))
        PAGES[api] = offset//50+1
        if len(jobs)==before or len(data)<50 or len(jobs)>=int(page.get('totalFound') or 100000): break
    return list(jobs.values())

def personio_rows(slug,label):
    from xml.etree import ElementTree
    base = 'https://'+slug+'.jobs.personio.com'
    data = public_get(base+'/xml?language=en').content
    if len(data)>12000000 or b'<!DOCTYPE' in data.upper(): raise ValueError('unexpected feed')
    try:
        positions = ElementTree.fromstring(data).findall('position')
    except ElementTree.ParseError as e:
        raise ValueError('invalid feed') from e
    rows = []
    usable = False
    for p in positions:
        ident = p.findtext('id','')
        title = plain(p.findtext('name',''))
        desc = plain(' '.join(v.text or '' for v in p.findall('.//jobDescription/value')))
        if not ident.isdigit() or not title or not desc: continue
        usable = True
        for office in [p.findtext('office','')]+[o.text for o in p.findall('.//additionalOffices/office')]:
            loc = region(office,title,desc)
            if loc:
                rows.append(('pe/'+slug+'/'+ident,label,title,loc,base+'/job/'+ident+'?language=en',desc,p.findtext('createdAt')))
                break
    return 'pe/'+slug, rows, len(positions), '' if usable else 'no supported role pages'

def recruitee_rows(slug,label):
    host = slug+'.recruitee.com'
    offers = public_get('https://'+host+'/api/offers/').json()['offers']
    rows, usable = [], False
    for j in offers:
        url = j.get('careers_url') or ''
        title = plain(j.get('title'))
        if not title or not trusted(url) or urlsplit(url).hostname!=host.lower() or not j.get('id'): continue
        desc = plain((j.get('description') or '')+' '+(j.get('requirements') or ''))
        if not desc: continue
        usable = True
        for p in [j]+[l for l in j.get('locations') or [] if isinstance(l,dict)]:
            loc = ', '.join(plain(p[k]) for k in ('city','state','country','location') if isinstance(p.get(k),str) and p.get(k))
            if j.get('remote') is True: loc += ' (Remote)'
            loc = region(loc,title,desc)
            if loc:
                rows.append(('rc/'+slug+'/'+str(j['id']),label,title,loc,url,desc,j.get('published_at') or j.get('created_at')))
                break
    return 'rc/'+slug,rows,len(offers),'' if usable else 'no supported role pages'

def portal_rows(label):
    start = PORTALS[label]
    origin = 'https://'+urlsplit(start).hostname
    rules = RobotFileParser()
    robots = requests.get(origin+'/robots.txt',timeout=(4,8),allow_redirects=False)
    if robots.status_code not in (200,404):
        raise ValueError('robots unavailable')
    rules.parse(robots.text.splitlines() if robots.ok else [])
    def permitted(u):
        return u.startswith(origin+'/') and rules.can_fetch('*',u)
    if not permitted(start):
        raise ValueError('listing restricted')
    if (rules.crawl_delay('*') or 0)>8:
        raise ValueError('listing restricted by delay')
    links = {}
    from urllib.parse import parse_qs, urlencode
    for offset in (0,25,50):
        u = start
        if offset:
            params = parse_qs(urlsplit(start).query)
            params['startrow'] = [str(offset)]
            u = start.split('?')[0]+'?'+urlencode(params,doseq=True)
            if not permitted(u): break
            time.sleep(max(1,rules.crawl_delay('*') or 0))
        try:
            page = public_get(u).text
        except (ValueError,requests.RequestException):
            if not links: raise
            break
        before = len(links)
        PAGES[start] = offset//25+1
        for href, title in re.findall(r'''<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>''',page,re.I|re.S):
            url = urljoin(start,html.unescape(href))
            if has(r'/(?:job|jobdetails|jobs/description)/',url) and plain(title) and permitted(url):
                links[url] = plain(title)
        if len(links)==before: break
    if not links:
        raise ValueError('no public role links')
    rows = []
    checked = 0
    for url,title in sorted(links.items(),key=lambda pair:rank_title(pair[1])):
        if has(SENIOR,title) or not has(ENTRY+'|'+FOCUS+'|analyst|associate|executive|consultant|engineer|developer|coder|support',title):
            continue
        if checked >= 18 or checked*max(1,rules.crawl_delay('*') or 0)>=75:
            break
        checked += 1
        time.sleep(max(1,rules.crawl_delay('*') or 0))
        try:
            doc = public_get(url).text
        except (ValueError,requests.RequestException):
            continue
        text = plain(re.sub(r'<(script|style)\b.*?</\1>',' ',doc,flags=re.S|re.I))
        loc = re.search(r'Location\s*:\s*(.{1,85}?)(?:\s+(?:Company|Designation|Requisition|Job ID|Job description)\s*:|,\s*IN\b)',text,re.I)
        city = has(r'\b('+CITIES+r')\b',loc[1] if loc else title)
        if not city:
            continue
        date = re.search(r'"datePosted"\s*:\s*"([^"]+)"',doc)
        rows.append(('portal/'+label+'/'+urlsplit(url).path.strip('/').split('/')[-1],label,title,city[0],url,text,date[1] if date else None))
    return rows,len(links)

def smart_rows(slug):
    api = 'https://api.smartrecruiters.com/v1/companies/'+slug+'/postings'
    jobs = smart_pages(api)
    rows = []
    checked = 0
    jobs = [j for j in jobs if not has(SENIOR,plain(j.get('name')))]
    jobs.sort(key=lambda j:rank_title(plain(j.get('name'))))
    # Keep high-priority jobs and rotate remaining detail requests through later pages.
    if len(jobs)>24:
        tail = jobs[12:]
        start = (int(NOW.timestamp())//3600*12)%len(tail)
        jobs = jobs[:12]+tail[start:]+tail[:start]
    for j in jobs:
        place = j.get('location') or {}
        title = plain(j['name'])
        if str(place.get('country')).lower()!='in' or has(SENIOR,title):
            continue
        if checked>=24:
            break
        checked += 1
        jid = str(j['id'])
        if not re.fullmatch(r'[a-zA-Z0-9-]+',jid):
            continue
        try:
            d = public_get(api+'/'+jid).json()
            parts = d['jobAd']['sections']
            desc = plain(' '.join((parts.get(k) or {}).get('text') or '' for k in ('jobDescription','qualifications','additionalInformation')))
            url = d.get('postingUrl') or ''
            if not trusted(url):
                continue
            loc = (place.get('city') or '')+', India'+(' (Remote)' if place.get('remote') else '')
            rows.append(('sr/'+slug+'/'+jid,plain(d['company']['name']),title,loc,url,desc,j.get('releasedDate')))
        except (requests.RequestException,ValueError,KeyError,TypeError,AttributeError):
            continue
    return rows,len(jobs)

def read_board(item):
    kind, spec = item
    slug, label = spec.split(':')
    key = kind + '/' + slug
    rows = []
    try:
        if kind=='pe': return personio_rows(slug,label.replace('_',' '))
        if kind=='rc': return recruitee_rows(slug,label.replace('_',' '))
        if kind in ('sr','portal'):
            rows,count = smart_rows(slug) if kind=='sr' else portal_rows(label)
            return key,rows,count,'' if rows else 'no usable detail pages'
        res = requests.get(ENDPOINT[kind].format(slug),timeout=(5,20),allow_redirects=False)
        if res.is_redirect:
            return key,[],0,'redirect'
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
                    other = [plain(x.get('location')) for x in (j.get('secondaryLocations') or []) if isinstance(x,dict)]
                    india = next((x for x in other if has(r'\bIndia\b',x)),None)
                    loc = (india or loc or '')+' (Remote)'
            else:
                loc, url = j['categories'].get('location',''), j['hostedUrl']
                desc = ' '.join([j.get('descriptionPlain') or '']+[x['content'] for x in j.get('lists',[])])
                if j.get('workplaceType') == 'remote':
                    locations = j['categories'].get('allLocations') or []
                    india = next((x for x in locations if isinstance(x,str) and has(r'\bIndia\b',x)),None)
                    loc = (india or loc or '')+' (Remote)'
            loc = region(loc,j.get('title') or j.get('text') or '',plain(desc) if has(r'remote|worldwide|anywhere',loc or '') else '')
            if not loc:
                continue
            rows.append((key+'/'+str(j['id']),label.replace('_',' '),plain(j.get('title') or j.get('text')),plain(loc),url,plain(desc),j.get('first_published') or j.get('publishedAt') or j.get('createdAt')))
        count = len(body if kind=='lever' else body['jobs'])
        usable = any(trusted(j.get('absolute_url') or j.get('hostedUrl') or j.get('jobUrl') or '') and
                     (j.get('title') or j.get('text')) for j in (body if kind=='lever' else body['jobs']))
        return key, rows if usable else [], count, '' if usable else 'empty or no supported links'
    except (requests.RequestException,KeyError,ValueError,TypeError,AttributeError,IndexError) as e:
        if kind in ('sr','portal') and isinstance(e,ValueError) and str(e).startswith(('HTTP ','no public','listing restricted','robots unavailable')):
            return key,[],0,str(e)[:35]
        return key, [], 0, str(getattr(getattr(e,'response',None),'status_code',None) or type(e).__name__)

def classify(row):
    ident, company, title, loc, url, desc, stamp = row
    loc = region(loc,title,desc)
    if not loc:
        return 'outside India'
    if not trusted(url) or not title or not desc or len(title)>125:
        return 'missing details or unsupported URL'
    if has(r'\b(?:4|5|6|7|8|9|10)\+?\s*(?:yrs?|years?)\b', title) or has(SENIOR,title) or has(r'\bunpaid\b|registration fee required|pay a deposit|must (?:be based|reside) in (?:the )?(?:US|UK|United States)\b',desc):
        return 'seniority or exclusions'
    if has(r'\bintern(?:ship)?\b',title) and (has(r'\b(?:no stipend|without (?:any )?(?:stipend|pay)|non[- ]paid|unpaid)\b',title+' '+desc) or not has(r'\b(paid internship|stipend|internship is paid|paid intern|paid position|monthly remuneration|internship compensation|compensated internship|paid summer internship)\b',title+' '+desc)):
        return 'internship pay unclear'
    spans = [m for m in YEARS.finditer(desc) if has(r'experience|minimum|at least|working|hands.on|background|\bin (?:a |an |[a-z]+ing\b)',desc[max(0,m.start()-38):m.end()+45])]
    if any(int(m[1])>3 or int(m[2] or 0)>3 for m in spans):
        return 'experience outside range'
    if has(r'\b(?:four|five|six|seven|eight|nine|ten) (?:or more )?years? (?:of )?(?:relevant |professional )?experience',desc):
        return 'experience outside range'
    exp = max(spans,key=lambda m:int(m[1]))[0] if spans else ''
    entry = has(ENTRY,title) or has(r'\b(freshers? (?:can|may|are)|no (?:prior )?experience (?:is )?required|recent graduates? welcome|fresh graduates? (?:can|may|are|welcome)|zero (?:years? of )?experience|no (?:prior )?work experience (?:is )?required)\b',desc)
    if not exp and not entry:
        return 'no entry evidence'
    if not exp:
        exp = ('Freshers' if entry[0].lower().startswith('fresher') else entry[0]) + ' · see listing'
    remote = bool(has(r'\bremote\b|work from home',loc+' '+title))
    city = 'Worldwide' if loc=='Remote · Worldwide' else has(r'\b('+CITIES+r')\b',loc)[0]
    city = {'bangalore':'Bengaluru','gurgaon':'Gurugram'}.get(city.lower(),city.title())
    mode = 'Remote' if remote else ('Hybrid' if has('hybrid',loc+' '+title) else '')
    shift = has(r'\b(?:US|UK|Australian|USA|United States|United Kingdom)[ -](?:shift|hours|business hours|time zone)s?\b',desc+' '+title)
    group = next((g for g,rx in GROUPS if has(rx,title)), 'Graduate')
    if has(r'non[- ]voice',title):
        group = 'NonVoice'
    if remote:
        group = 'InternationalRemote' if shift or city=='Worldwide' else 'RemoteIndia'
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
    if entry and (degree or skills or date): score = min(100,score+10)
    if score<80:
        return 'review needed'
    return dict(domain=domain,id=ident,company=company,title=title,city=city,loc=loc[:85],url=url,exp=exp,
                group=group,mode=mode,shift=shift[0] if shift else '',degree=degree,skills=skills,score=score,date=date)

def foreign_restriction(text):
    return bool(has(r'(?:authori[sz]ed to work|eligible to work|right to work|work authori[sz]ation|legally work|must (?:reside|live|be located|be based)) (?:in |for )?(?:the )?(?:U\.?S\.?(?:A\.?)?\b|United States|UK\b|United Kingdom|Canada|European Union|EU\b|Australia|Germany|France|Singapore)|(?:US|UK|Canada|Europe|EU|EMEA|LATAM|USA)[ -]only\b',text))

def valid_link(j):
    import unicodedata
    def normalize(s):
        return ' '.join(re.findall(r'[\w+#]+',unicodedata.normalize('NFKC',html.unescape(s)).casefold()))
    def fail(reason):
        j['link_error'] = reason
        return False
    url = j['url']
    try:
        for hop in range(4):
            if not trusted(url): return fail('untrusted destination')
            with requests.get(url,timeout=(5,15),allow_redirects=False,stream=True) as r:
                if r.is_redirect:
                    url = urljoin(url,r.headers['Location'])
                    continue
                if r.status_code!=200: return fail('HTTP '+str(r.status_code))
                if 'html' not in r.headers.get('Content-Type',''): return fail('non-HTML')
                source = r.content[:2000000].decode('utf-8','replace')
                text = plain(re.sub(r'<(script|style)\b.*?</\1>', ' ', source,flags=re.S|re.I))
                if j['city']=='Worldwide' and foreign_restriction(text): return fail('foreign restriction')
                if has(r'this (?:job|position|role) (?:is no longer (?:open|available|accepting)|has (?:expired|been filled|closed))|no longer accepting applications|job not found',text): return fail('expired')
                title = normalize(j['title'])
                if not title or ' '+title+' ' not in ' '+normalize(text)+' ': return fail('role title missing')
                if hop:
                    original = urlsplit(j['url'])
                    if urlsplit(url).hostname!=original.hostname and not has(re.escape(j['company']),text): return fail('unverified redirect')
                    headings = re.findall(r'<(?:h1|title)\b[^>]*>(.*?)</(?:h1|title)>',source,re.S|re.I)
                    if not any(title in normalize(plain(h)) for h in headings): return fail('redirect missing role heading')
                return True
        return fail('redirect limit')
    except (requests.RequestException,ValueError) as e:
        return fail(type(e).__name__)

def identity_url(url):
    from urllib.parse import parse_qsl, urlencode, urlunsplit
    u = urlsplit(url)
    query = [(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('gh_src','lever-source','referrer')]
    return urlunsplit((u.scheme,u.netloc.lower(),u.path.rstrip('/'),urlencode(sorted(query)),''))

def history(state):
    seen, recent = set(), {}
    for r in state:
        for key in r['keys']:
            if key.startswith('https://'):
                seen.add(identity_url(key))
            elif '/' in key:
                seen.add(key)
            else:
                recent[key] = max(r['day'],recent.get(key,''))
                if r['status']=='reserved' or (NOW.date()-dt.date.fromisoformat(r['day'])).days<30:
                    seen.add(key)
    return seen,recent

def duplicate(j,seen,recent):
    k = keys(j)
    return bool(set(k)&seen or (k[2] in recent and (not j.get('date') or j['date']<=recent[k[2]])))

def keys(j):
    norm = lambda s: re.sub('[^a-z0-9]','',s.lower())
    return [j['id'],identity_url(j['url']),norm(j['company']+' '+j['title']+' '+j['city'])]

def role_key(j):
    # Keep technical distinctions such as C++ and C# intact.
    title = re.sub(r'[\s–—-]+',' ',j['title'].casefold()).strip()
    return (' '.join(j['company'].casefold().split()),title)

def place(j):
    return {'gurgaon':'Gurugram','bangalore':'Bengaluru'}.get(j['loc'].lower(),j['loc'])

def details(j):
    return {'💼 Experience':re.sub(r'(?<=\d)\s*-\s*(?=\d)','–',j['exp']),
            '🎓 Education mentioned':', '.join(j['degree']),
            '🛠 Skills':', '.join(j['skills']), '🩺 Background':j['domain'],
            '🏠 Mode':j['mode'], '🕒 Shift mentioned':j['shift'], '📅 Listed':j['date']}

def fields(info):
    return [label+' · '+html.escape(value) for label,value in info.items() if value]

def apply_link(j):
    return '<a href="'+html.escape(j['url'])+'">Apply now ↗</a>'

def heading(j):
    title = re.sub(r'\s*[-–—]\s+', ' – ', j['title'])
    return '🏢 <b>'+html.escape(j['company'])+'</b> · <b>'+html.escape(title)+'</b>'

def render(j):
    return '\n'.join([heading(j),'📍 '+html.escape(place(j)),*fields(details(j)),
                      apply_link(j)+'  #'+j['group']+' #'+re.sub(r'\W','',j['city'])])

def multi(batch):
    return len(batch)>1 and all(role_key(j)==role_key(batch[0]) for j in batch)

def location_post(batch):
    info = [details(j) for j in batch]
    common = {k:v for k,v in info[0].items() if all(d[k]==v for d in info)}
    lines = [heading(batch[0]),'',*fields(common),'','📍 <b>Choose your location</b>']
    for j,d in zip(batch,info):
        lines.append('• <b>'+html.escape(place(j))+'</b> · '+apply_link(j))
        lines.extend(fields({k:v for k,v in d.items() if k not in common}))
    return '\n'.join(lines)

def buttons(batch):
    grouped = multi(batch)
    return [[{'text':'🔗 Apply · '+(place(j) if grouped else j['company']), 'url':j['url']}] for j in batch]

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
    record = dict(day=DAY,slot=slot,at=int(time.time()),status='reserved',keys=[k for j in batch for k in keys(j)],count=len(batch))
    state.append(record)
    persist(state)
    result = tg('sendMessage',chat_id=CHANNEL,text=message(batch),parse_mode='HTML',
                link_preview_options={'is_disabled':True},
                reply_markup={'inline_keyboard':buttons(batch)})
    record.update(status='published',message_id=result['message_id'])
    persist(state)

def message(batch):
    body = location_post(batch) if multi(batch) else '\n\n'.join(render(j) for j in batch)
    return body+'\n\n🛡 Check eligibility on the official listing. Never pay a recruitment fee.\n'+CHANNEL

def fits(batch):
    return len(message(batch).encode('utf-16-le'))<=7800

def plan_batches(valid, today, now):
    if not dt.time(8) <= now.time() < dt.time(21,30):
        return []
    roles = collections.defaultdict(list)
    for j in valid:
        roles[role_key(j)].append(j)
    batches, singles = [], []
    for group in roles.values():
        if len(group)==1:
            singles.extend(group)
            continue
        # One dedicated post per role, splitting only when the Telegram size limit requires it.
        part = []
        for j in group:
            if part and not fits(part+[j]):
                batches.append(part)
                part = []
            if not fits(part+[j]):
                raise ValueError('Listing exceeds Telegram message size')
            part.append(j)
        batches.append(part)
    todo = singles
    while todo:
        batch = []
        for diversity in (2,1,0):
            for j in todo[:]:
                if len(batch)>=5:
                    break
                if any((diversity and x['company']==j['company']) or
                       (diversity==2 and x['city']==j['city']) for x in batch):
                    continue
                if len(message(batch+[j]).encode('utf-16-le'))<=7800:
                    batch.append(j)
                    todo.remove(j)
        if not batch:
            raise ValueError('An individual listing is too long to deliver')
        batches.append(batch)
    order = {id(j):i for i,j in enumerate(valid)}
    batches.sort(key=lambda b:min(order[id(j)] for j in b))
    return batches

PENDING = Path('pending.json')

def save_pending(jobs):
    content = json.dumps(sorted(jobs,key=lambda j:j['id']),ensure_ascii=False,indent=1)+chr(10)
    if PENDING.exists() and PENDING.read_text(encoding='utf8')==content:
        return
    if not jobs and not PENDING.exists():
        return
    PENDING.write_text(content,encoding='utf8')
    for args in (['add','--','pending.json'],['commit','-m','Update verified job queue [skip ci]','--','pending.json'],['push','origin','HEAD:main']):
        subprocess.run(['git',*args],check=True)

def collect(mode):
    started = time.monotonic()
    # Interleave providers to limit bursts on one job service.
    import itertools
    boards = [b for row in itertools.zip_longest(*[[(k,s) for s in v] for k,v in SOURCES.items()]) for b in row if b]
    results = list(ThreadPoolExecutor(8).map(read_board,boards))
    state = json.loads(Path('published.json').read_text()) if Path('published.json').exists() else []
    if any(r['status']=='reserved' for r in state):
        print('::warning::Review pending publication in published.json before retrying it.')
    # Permanently block exact IDs/URLs. Allow a fresh requisition with the same title after 30 days.
    seen,recent = history(state)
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
            elif duplicate(j,seen,recent) or 'gh_'+j['id'].split('/')[-1] in legacy:
                rejected['already seen']+=1
            else:
                seen.update(keys(j))
                pool.append(j)
    pool.sort(key=lambda j:(j['date'],j['score']),reverse=True)
    prior = json.loads(PENDING.read_text(encoding='utf8')) if PENDING.exists() else []
    waiting = {j['id']:j.get('queued',DAY) for j in prior}
    active = {k+'/'+s.split(':')[0] for k,s in boards}
    for j in prior:
        if j['id'].rsplit('/',1)[0] not in active or not trusted(j['url']) or duplicate(j,seen,recent):
            continue
        if j.get('date') and (NOW.date()-dt.date.fromisoformat(j['date'])).days>45:
            continue
        if (NOW.date()-dt.date.fromisoformat(j.get('queued',DAY))).days>7:
            continue
        pool.append(j)
        seen.update(keys(j))
    sample = pool
    valid = [j for j,v in zip(sample,ThreadPoolExecutor(4).map(valid_link,sample)) if v]
    rejected['link not confirmed']=len(sample)-len(valid)
    for j in valid:
        j.pop('link_error',None)
        j['queued'] = waiting.get(j['id'],DAY)
    hour = NOW.hour
    slot = (hour-8)*60+NOW.minute
    slot = slot//90
    preferred = ['Graduate','IT','Analytics','Operations','Finance','MedicalCoding','HR','RemoteIndia','InternationalRemote'][slot%9]
    def ranking(j):
        years = re.match(r'\d+',j['exp'])
        minimum = int(years[0]) if years else 0
        early = bool(has(ENTRY,j['title']) or has('freshers?|no (prior )?experience',j['exp']) or (years and minimum==0))
        return (not early,minimum,not bool(has(FOCUS,j['title'])),j['group']!=preferred,-j['score'])
    valid.sort(key=ranking)
    valid.sort(key=lambda j:((NOW.date()-dt.date.fromisoformat(j['queued'])).days<2,ranking(j)[0],j['queued']))
    batches = plan_batches(valid,today,dt.datetime.now(IST))
    preview = plan_batches(valid,[],NOW.replace(hour=8,minute=15))
    batch = batches[0] if batches else (preview[0] if preview else [])
    summary = [f'## {DAY} · {mode} · India job tracker',
        f'{len(results)-len(failed)} boards responding / {len(results)} attempted',
        f'{sum(x[2] for x in results)} jobs scanned · {sum(len(x[1]) for x in results)} India or worldwide candidates',
        f'{len(pool)} eligible before link checks · {len(valid)} links verified out of {len(sample)}',
        f'{sum(r["count"] for r in today if r["status"]=="published")} published today before this run',
        f'Planned for this window · {sum(map(len,batches))} jobs in {len(batches)} messages · no daily cap',
        f'{sum(1 for j in valid if j["city"]=="Worldwide")} worldwide remote · {sum(1 for j in valid if j["mode"]=="Remote" and j["city"]!="Worldwide")} remote with Indian location',
        'Multi-page sources · '+str(sum(n>1 for n in PAGES.values()))+' · total pages on paginated sources '+str(sum(PAGES.values())),
        'Link exclusions · '+str(dict(collections.Counter(j['link_error'] for j in sample if j.get('link_error')))),
        'Entry priority matches · '+str(sum(not ranking(j)[0] for j in valid))+' · paid internships '+str(sum(bool(has(r'\bintern(?:ship)?\b',j['title'])) for j in valid)),
        'Verified by category · '+str(dict(collections.Counter(j['group'] for j in valid))),
        'Sources returning India or worldwide candidates · '+str(sum(bool(rows) for _,rows,_,_ in results)),
        'Skipped · '+str(dict(rejected)), 'Unavailable · '+', '.join(failed), 'India or worldwide by board · '+', '.join(counts), 'Unconfirmed links · '+', '.join(j['id']+' '+j.get('link_error','') for j in sample if j not in valid)]
    summary.append('Active sources · '+', '.join(x.split('=')[0] for x in counts))
    for j in valid:
        summary.append('- '+html.escape(j['company']+' | '+j['title']+' | '+j['city']+' | '+j['exp']+' | '+str(j['score']))+' '+j['url'])
    if batch:
        summary.extend(['### Scheduled batch' if batches else '### Example selection only (no delivery due)', ' • '.join(html.escape(j['company']+' — '+j['title']+' ('+j['city']+')') for j in batch)])
    if mode=='preview':
        examples = [b for b in preview if multi(b)]
        summary.append('Grouped location posts · '+str(len(examples)))
        for b in examples:
            summary.append('### '+html.escape(b[0]['company'])+' · '+str(len(b))+' listings'+chr(10)+chr(10)+message(b).replace(chr(10),'<br>'))
    print('\n'.join(summary))
    if 'GITHUB_STEP_SUMMARY' in os.environ:
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
            f.write('\n\n'.join(summary)+'\n')
    if not counts:
        raise SystemExit('All sources empty or unavailable')
    if batch:
        print('Preview',message(batch))
    retry = [j for j in prior if any(x['id']==j['id'] and x.get('link_error') in ('ReadTimeout','ConnectTimeout','ConnectionError','HTTP 429','HTTP 502','HTTP 503','HTTP 504') for x in sample)]
    if mode=='live':
        save_pending(valid+retry)
    if mode=='live' and batches:
        check()
        for index,batch in enumerate(batches):
            if index:
                time.sleep(20)
            if time.monotonic()-started>1450 or not dt.time(8)<=dt.datetime.now(IST).time()<dt.time(21,30):
                break
            dispatch(batch,state,slot)
            post = 'https://t.me/'+CHANNEL[1:]+'/'+str(state[-1]['message_id'])
            print('Published',len(batch),'jobs',post)
            if 'GITHUB_STEP_SUMMARY' in os.environ:
                with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
                    f.write(f'\n\n[Published {len(batch)} jobs]({post})\n')
        delivered,_ = history(state)
        save_pending([j for j in valid+retry if not set(keys(j)) & delivered])
    else:
        print('No publication · preview, quiet hours or no new matches')

def selftest():
    def sample(title='Analyst',loc='Pune',desc='BCA with 0-2 years of experience with SQL'):
        return classify(('test/1','Sample',title,loc,'https://jobs.lever.co/demo/1',desc,DAY+'T00:00:00+05:30'))
    from unittest.mock import Mock,patch
    one = sample()
    old_day = (NOW.date()-dt.timedelta(days=31)).isoformat()
    previous = [dict(day=old_day,keys=keys(one),status='published')]
    known,recent = history(previous)
    new = dict(one,id='test/2',url='https://jobs.lever.co/demo/2')
    assert not duplicate(new,known,recent)
    assert duplicate(dict(new,date=''),known,recent)
    assert duplicate(dict(new,id=one['id']),known,recent)
    assert duplicate(dict(new,url=one['url']+'?utm_medium=referral'),known,recent)
    assert duplicate(new,*history([dict(previous[0],day=DAY)]))
    assert duplicate(new,*history([dict(previous[0],status='reserved')]))
    assert rank_title('Graduate Trainee')<rank_title('Software Engineer')
    assert isinstance(sample('Intern',desc='Paid internship. BCA'),dict)
    assert isinstance(sample('Medical Billing Trainee',desc='BCA and Excel'),dict)
    assert isinstance(sample('KYC Analyst',desc='Graduates welcome. No prior work experience required.'),dict)
    with patch(__name__+'.public_get') as get:
        get.return_value.json.side_effect=[{'content':[{'id':str(i)} for i in range(50)],'totalFound':51},{'content':[{'id':'50'}],'totalFound':51}]
        assert len(smart_pages('test'))==51 and get.call_count==2
        PAGES.clear()
        get.return_value.json.side_effect=None
        get.return_value.json.return_value={'offers':[dict(id=1,city='Pune',title='Trainee',careers_url='https://demo.recruitee.com/o/job',description='Excel')]}
        assert len(recruitee_rows('demo','Demo')[1])==1
        get.return_value.content = b'<workzag-jobs><position><id>42</id><office>India</office><name>Trainee</name><jobDescriptions><jobDescription><value>Excel</value></jobDescription></jobDescriptions></position></workzag-jobs>'
        assert personio_rows('demo','Demo')[1][0][4].endswith('/job/42?language=en')
    from unittest.mock import MagicMock
    with patch('requests.get') as get:
        redir, page = MagicMock(), MagicMock()
        redir.is_redirect=True
        redir.headers={'Location':'https://jobs.lever.co/demo/2'}
        page.is_redirect=False
        page.status_code=200
        page.content=b'<h1>Junior - Analyst</h1>'
        page.headers={'Content-Type':'text/html'}
        get.return_value.__enter__.side_effect=[redir,page]
        assert valid_link(dict(one,title='Junior Analyst'))
        redir.headers={'Location':'https://example.org/unsafe'}
        get.return_value.__enter__.side_effect=[redir]
        assert not valid_link(dict(one))
        page.content=b'<h1>Analyst</h1>This job has expired'
        get.return_value.__enter__.side_effect=[page]
        assert not valid_link(dict(one))
    assert foreign_restriction('Are you authorized to work in the United States?')
    assert not foreign_restriction('India-based applicants welcome. US shift.')
    assert isinstance(sample(),dict)
    assert sample(loc='Bangalore')['city']=='Bengaluru'
    assert sample('Medical Coder')['group']=='MedicalCoding'
    assert sample(loc='Remote India',desc='UK shift. 1 year of experience')['group']=='InternationalRemote'
    assert isinstance(sample(loc='US Remote'),str)
    assert sample(loc='Remote Worldwide')['group']=='InternationalRemote'
    assert isinstance(sample(loc='Remote Europe'),str)
    assert isinstance(sample(loc='Remote Worldwide',desc='US only. 1 year of experience'),str)
    assert isinstance(sample(loc='Remote'),str)
    assert isinstance(sample(loc='Remote India',desc='Canada only. 1 year of experience'),str)
    assert isinstance(sample(loc='Remote Worldwide',desc='Except India. 1 year of experience'),str)
    assert sample(loc='Remote',desc='Hiring worldwide. 1 year of experience')['city']=='Worldwide'
    test_jobs = [dict(sample(),company=str(i)) for i in range(40)]
    at = NOW.replace(hour=20,minute=15)
    assert list(map(len,plan_batches(test_jobs,[],at)))==[5]*8
    assert not plan_batches(test_jobs,[],at.replace(hour=6))
    assert not plan_batches(test_jobs,[],at.replace(hour=21,minute=30))
    assert sum(map(len,plan_batches(test_jobs,[dict(slot=8,count=50)],at)))==40
    same = [dict(sample(),id=str(i)) for i in range(107)]
    assert [j['id'] for b in plan_batches(same,[],at) for j in b]==[str(i) for i in range(107)]
    cities = [dict(sample('Associate- Customer Success'),company='Example',loc=city,city=city,
                   id=str(i),url='https://jobs.lever.co/demo/'+str(i))
              for i,city in enumerate(('Pune','Delhi','Kannur, Kerala'))]
    cities[1].update(title='Associate – Customer Success',exp='2 years',degree=['MCA'])
    planned = plan_batches([cities[0],sample(),*cities[1:]],[],at)
    assert len(planned)==2 and planned[0]==cities
    post = message(planned[0])
    assert post.count('Customer Success')==1 and post.count('Example')==1
    assert all(post.count(x['url'])==1 and place(x) in post for x in cities)
    assert post.index('Delhi')<post.index('MCA')<post.index('Kannur')
    assert [b[0]['url'] for b in buttons(cities)]==[x['url'] for x in cities]
    assert all(fits(b) for b in plan_batches(same,[],at))
    assert role_key(sample('C++ Developer'))!=role_key(sample('C# Developer'))
    assert isinstance(sample('Senior Analyst'),str)
    assert isinstance(sample('Team Leader'),str)
    assert isinstance(sample('Payments - DGM - Delhi'),str)
    assert isinstance(sample('Mid Level Developer'),str)
    assert isinstance(sample(desc='5 years of experience'),str)
    assert isinstance(sample('Intern',desc='Unpaid internship'),str)
    assert isinstance(sample('Intern',desc='No stipend. Excel and BCA.'),str)
    assert isinstance(sample('Paid Internship',desc='BCA and Excel'),dict)
    assert isinstance(sample('Internal Systems',desc='Excel'),str)
    assert not trusted('https://jobs.lever.co.bad.example/demo/1')
    assert not trusted('http://localhost/1')
    assert '&lt;' in render(sample('Analyst <Test>'))
    assert len(set(keys(sample())+keys(sample())))==3
    # Simulate a busy day, including jobs past the old 80-link cutoff.
    import contextlib, io, tempfile
    from unittest.mock import patch
    fake_rows = [('gh/demo/'+str(i),'Test Company','Junior Analyst '+str(i),'Pune',
                  'https://jobs.lever.co/demo/'+str(i),'BCA. SQL. 0-2 years of experience',DAY) for i in range(107)]
    with tempfile.TemporaryDirectory() as work, contextlib.redirect_stdout(io.StringIO()), \
         patch(__name__+'.SOURCES',{'gh':['demo:Test']}), \
         patch(__name__+'.read_board',return_value=('gh/demo',fake_rows,len(fake_rows),'')), \
         patch(__name__+'.valid_link',return_value=True) as links, \
         patch(__name__+'.PENDING',Path(work)/'pending.json'), \
         patch(__name__+'.tg') as no_send, patch.dict(os.environ,{},clear=True):
        collect('preview')
        assert links.call_count==107
        no_send.assert_not_called()
        with patch('subprocess.run'):
            save_pending([sample()])
            assert json.loads(PENDING.read_text())[0]['id']=='test/1'
            save_pending([])
            assert json.loads(PENDING.read_text())==[]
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
    print('Pagination, redirects, 30-day duplicate rules, Recruitee, location grouping, 107-job scan, batch, queue, eligibility, duplicate and destination tests passed')

if __name__=='__main__':
    selftest()
    mode = sys.argv[1] if len(sys.argv)>1 else 'preview'
    if mode=='check':
        check()
    elif mode in ('preview','live'):
        collect(mode)
    elif mode!='test':
        raise SystemExit('Unknown command')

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
        accordionindia:Accordion
        acurussolutions:Acurus_Solutions
        adyen:Adyen
        affirm:Affirm
        airbnb:Airbnb
        airtable:Airtable
        algolia:Algolia
        alphagrepsecurities:AlphaGrep
        altevarcm:Alteva_RCM
        anthropic:Anthropic
        appian:Appian_Corporation
        asana:Asana
        avride:Avride
        axon:Axon
        blend:Blend
        bloomreach:Bloomreach
        branch:Branch
        braze:Braze
        brex:Brex
        calendly:Calendly
        canonical:Canonical
        capco:Capco
        careem:Careem
        carta:Carta
        celonis:Celonis
        checkr:Checkr
        chime:Chime
        cloudflare:Cloudflare
        cockroachlabs:Cockroach_Labs
        coherehealth:Cohere_Health
        coinbase:Coinbase
        collectivehealth:Collective_Health
        commercetools:commercetools
        commvault:Commvault
        contentful:Contentful
        customerio:Customer.io
        databricks:Databricks
        datadog:Datadog
        deliveroo:Deliveroo
        discord:Discord
        dropbox:Dropbox
        dunnhumby:dunnhumby
        duolingo:Duolingo
        elastic:Elastic
        energyexemplarllc:Energy_Exemplar
        ethoslife:Ethos
        figma:Figma
        fivetran:Fivetran
        flex:Flex
        flexport:Flexport
        flowtraders:Flow_Traders
        freshprints:Fresh_Prints
        gemini:Gemini
        gitlab:GitLab
        glance:Glance
        gleanwork:Glean
        globalhealthcareexchangeinc:GHX
        gofundme:GoFundMe
        grafanalabs:Grafana_Labs
        groupon:Groupon
        groww:Groww
        gusto:Gusto_Inc.
        hackerrank:HackerRank
        highradius:HighRadius
        imc:IMC
        inmobi:InMobi
        instawork:Instawork
        jumio:Jumio
        justworks:Justworks
        knowbe4:KnowBe4
        launchdarkly:LaunchDarkly
        lyft:Lyft
        machinify-india:Machinify
        mattermost:Mattermost
        mitsogoinc:Mitsogo
        mixpanel:Mixpanel
        mongodb:MongoDB
        mozilla:Mozilla
        natera:Natera
        netlify:Netlify
        newrelic:New_Relic
        nice:NICE
        nutrafol:Nutrafol
        okta:Okta
        okx:OKX
        oliver:OLIVER
        omadahealth:Omada_Health
        onetrust:OneTrust
        opentable:OpenTable
        optiver:Optiver
        pagerduty:PagerDuty
        pinterest:Pinterest
        point72:Point72
        purestorage:Pure_Storage
        questrade:Questrade
        razorpaysoftwareprivatelimited:Razorpay
        reddit:Reddit
        redwoodsoftware:Redwood_Software
        relativity:Relativity_Space
        remotecom:Remote
        robinhood:Robinhood
        rubrik:Rubrik
        rzr:RZR_Global
        scaleai:Scale_AI
        smartbear:SmartBear
        smartsheet:Smartsheet
        sofi:SoFi
        spacex:SpaceX
        spauldingridge:Spaulding_Ridge
        stackadapt:StackAdapt
        starburst:Starburst
        stockx:StockX
        stripe:Stripe
        sumologic:Sumo_Logic
        taketwo:Take-Two
        tanium:Tanium
        thetradedesk:The_Trade_Desk
        towerresearchcapital:Tower_Research_Capital
        tripadvisor:Tripadvisor
        truecaller:Truecaller
        truveta:Truveta
        turing:Turing
        twilio:Twilio
        udacity:Udacity
        upwork:Upwork
        workato:Workato
        worldquant:WorldQuant
        yext:Yext
        yipitdatajobs:YipitData
        yugabyte:Yugabyte
        zenoti:Zenoti
        ziprecruiter:ZipRecruiter
        zocdoc:Zocdoc
        zoominfo:ZoomInfo
        zscaler:Zscaler
    '''.split(),
    'lever': '''
        appen:Appen
        binance:Binance
        brillio-2:Brillio
        coupa:Coupa
        cred:CRED
        crypto:Crypto.com
        dnb:Dun_&_Bradstreet
        dozee:Dozee
        dreamgames:Dream_Games
        drivetrain:Drivetrain
        fampay:Fam
        farfetch:Farfetch
        greenlight:Greenlight_Financial_Technology
        highspot:Highspot
        incorta:Incorta
        ion:ION
        lingarogroup:Lingaro
        matchgroup:Match_Group
        meesho:Meesho
        mindtickle:Mindtickle
        netomi:Netomi
        nielsen:Nielsen
        nium:Nium
        outreach:Outreach
        palantir:Palantir_Technologies
        paytm:Paytm
        paytmpayments:Paytm_Payments_Services
        pditechnologies:PDI_Technologies
        quantummetric:Quantum_Metric
        rackspace:Rackspace
        termgrid:Termgrid
        thinkahead:AHEAD
        toptal:Toptal
        veeva:Veeva
        walkme:WalkMe
        weloglobal:Welo_Data
        zeta:Zeta
    '''.split(),
    'ash': '''
        Abound:Abound
        aiprise:AiPrise
        airbyte:Airbyte
        airwallex:Airwallex
        ashby:Ashby
        betterup:BetterUp
        bolna:Bolna
        certifyos:CertifyOS
        clerk:Clerk
        cohere:Cohere
        composio:Composio
        docker:Docker
        drata:Drata
        duna:Duna
        e2b:E2B
        elevenlabs:ElevenLabs
        exa:Exa
        firecrawl:Firecrawl
        formance:Formance
        gamma:Gamma
        gitbook:GitBook
        hedra:Hedra
        hex:Hex
        jellyfish:Jellyfish
        kalshi:Kalshi
        krea:Krea
        langchain:LangChain
        lemlist:lemlist
        linear:Linear
        livekit:LiveKit
        lovable:Lovable
        magic:Magic
        mercor:Mercor
        mercury:Mercury
        modal:Modal
        notion:Notion
        ontic:Ontic
        opal:Opal_Security
        openai:OpenAI
        openrouter:OpenRouter
        perplexity:Perplexity
        plain:Plain
        polar:Polar
        posthog:PostHog
        primer:Primer
        quora:Quora
        railway:Railway
        ramp:Ramp
        render:Render
        replit:Replit
        resend:Resend
        revenuecat:RevenueCat
        rezolv:Rezolv
        sanity:Sanity
        sarvam:Sarvam_AI
        saturnlabs:Saturn_Labs
        semgrep:Semgrep
        sentilink:SentiLink
        sentry:Sentry
        supabase:Supabase
        synthesia:Synthesia
        temporal:Temporal_Technologies
        uniswap:Uniswap_Labs
        unstructured:Unstructured_Technologies_Inc.
        vanta:Vanta
        vector:Vector
        vercel:Vercel
        verint:Verint
        warp:Warp
        webflow:Webflow
        workos:WorkOS
        zapier:Zapier
    '''.split(),
    'sr': '''
        AECOM2:AECOM
        AECOM:AECOM
        AFRY:AFRY
        AbbVie:AbbVie
        AccorHotel:Accor
        AristaNetworks:Arista_Networks
        Assystem:ASSYSTEM
        AveryDennison:Avery_Dennison
        BoschGroup:Bosch
        Capgemini:Capgemini
        Continental:Continental
        EgisGroup:Egis_Group
        Endava:Endava
        Entain:Entain
        Eurofins:Eurofins
        Expeditors:Expeditors
        Experian:Experian
        FIS:FIS
        Freshworks:Freshworks
        Grab:Grab
        HitachiSolutions:Hitachi_Solutions
        IKEA:IKEA
        Intuitive:Intuitive
        LouisDreyfusCompany:Louis_Dreyfus_Company
        NatixisInIndia:Natixis
        NielsenIQ:NIQ
        PaloAltoNetworks:Palo_Alto_Networks
        PublicisGroupe:Publicis_Groupe
        Ramboll:Ramboll
        RedBull:Red_Bull
        RenesasElectronics:Renesas_Electronics
        SGS:SGS
        ServiceNow:ServiceNow
        SopraSteria:Sopra_Steria
        SpringerNature:SpringerNature
        Sutherland:Sutherland
        Swiggy:SWIGGY
        SyngentaGroup:Syngenta
        TechnicolorGroup:Technicolor_Group
        TurnerTownsend:Turner_and_Townsend
        Ubisoft:Ubisoft
        Unacademy:Unacademy
        Veolia:Veolia
        Version1:Version_1
        Visa:Visa
        WNSGlobalServices:WNS
        WesternDigital:Western_Digital
        Wise:Wise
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

PORTALS = {
    'Deloitte':'https://southasiacareers.deloitte.com/go/Deloitte-India/718244/',
    'EY':'https://careers.ey.com/search/?q=analyst&locationsearch=India',
    'Capgemini':'https://careers.capgemini.com/search/?q=analyst&locationsearch=India',
}
SOURCES['portal'] = [name+':'+name for name in PORTALS]
ALLOWED += ('jobs.smartrecruiters.com', 'careers.smartrecruiters.com', 'canonical.com',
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
    page = public_get(start).text
    links = {}
    for href, title in re.findall(r'''<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>''',page,re.I|re.S):
        url = urljoin(start,html.unescape(href))
        if has(r'/(?:job|jobdetails|jobs/description)/',url) and plain(title) and permitted(url):
            links[url] = plain(title)
    if not links:
        raise ValueError('no public role links')
    rows = []
    checked = 0
    for url,title in links.items():
        if has(SENIOR,title) or not has(ENTRY+'|analyst|associate|executive|consultant|engineer|developer|coder|support',title):
            continue
        if checked >= 6:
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
    jobs = public_get(api,params={'country':'in','limit':50}).json()['content']
    rows = []
    checked = 0
    jobs.sort(key=lambda j: (not bool(has(ENTRY,plain(j.get('name')))),
                             not bool(has(r'analyst|associate|executive|support|medical cod|technician|operations',plain(j.get('name'))))))
    for j in jobs:
        place = j.get('location') or {}
        title = plain(j['name'])
        if str(place.get('country')).lower()!='in' or has(SENIOR,title):
            continue
        if checked>=8:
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
    record = dict(day=DAY,slot=slot,at=int(time.time()),status='reserved',keys=[k for j in batch for k in keys(j)],count=len(batch))
    state.append(record)
    persist(state)
    result = tg('sendMessage',chat_id=CHANNEL,text=message(batch),parse_mode='HTML',
                link_preview_options={'is_disabled':True},
                reply_markup={'inline_keyboard':[[{'text':'Apply · '+j['company'],'url':j['url']}] for j in batch]})
    record.update(status='published',message_id=result['message_id'])
    persist(state)

def message(batch):
    return '\n\n'.join(render(j) for j in batch)+'\n\nCheck eligibility before applying. Never pay a recruitment fee.\n'+CHANNEL

def plan_batches(valid, today, now):
    # Posting hours stay in IST. Neither earlier messages nor the daily total cap new matches.
    if not dt.time(8) <= now.time() < dt.time(21,30):
        return []
    todo = list(valid)
    batches = []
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
    boards = [(k,b) for k,v in SOURCES.items() for b in v]
    results = list(ThreadPoolExecutor(8).map(read_board,boards))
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
    prior = json.loads(PENDING.read_text(encoding='utf8')) if PENDING.exists() else []
    waiting = {j['id']:j.get('queued',DAY) for j in prior}
    active = {k+'/'+s.split(':')[0] for k,s in boards}
    for j in prior:
        if j['id'].rsplit('/',1)[0] not in active or not trusted(j['url']) or set(keys(j)) & seen:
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
        j['queued'] = waiting.get(j['id'],DAY)
    hour = NOW.hour
    slot = (hour-8)*60+NOW.minute
    slot = slot//90
    preferred = ['Graduate','IT','Analytics','Operations','Finance','MedicalCoding','HR','RemoteIndia','InternationalRemote'][slot%9]
    def ranking(j):
        years = re.match(r'\d+',j['exp'])
        minimum = int(years[0]) if years else 0
        return (minimum>1, j['group']!=preferred, minimum)
    valid.sort(key=ranking)
    # Give remote and healthcare roles a place in a mixed batch when available.
    picks = [next((j for j in valid if j['group']==g),None) for g in ('InternationalRemote','RemoteIndia','MedicalCoding')]
    valid = [j for j in picks if j] + [j for j in valid if j not in picks]
    valid.sort(key=lambda j:j['queued'])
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
        'Verified by category · '+str(dict(collections.Counter(j['group'] for j in valid))),
        'Skipped · '+str(dict(rejected)), 'Unavailable · '+', '.join(failed), 'India or worldwide by board · '+', '.join(counts), 'Unconfirmed links · '+', '.join(j['id'] for j in sample if j not in valid)]
    summary.append('Active sources · '+', '.join(x.split('=')[0] for x in counts))
    for j in valid:
        summary.append('- '+html.escape(j['company']+' | '+j['title']+' | '+j['city']+' | '+j['exp']+' | '+str(j['score']))+' '+j['url'])
    if batch:
        summary.extend(['### Scheduled batch' if batches else '### Example selection only (no delivery due)', ' • '.join(html.escape(j['company']+' — '+j['title']+' ('+j['city']+')') for j in batch)])
    print('\n'.join(summary))
    if 'GITHUB_STEP_SUMMARY' in os.environ:
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
            f.write('\n\n'.join(summary)+'\n')
    if not counts:
        raise SystemExit('All sources empty or unavailable')
    if batch:
        print('Preview',message(batch))
    if mode=='live':
        save_pending(valid)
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
        delivered = {key for r in state for key in r['keys']}
        save_pending([j for j in valid if not set(keys(j)) & delivered])
    else:
        print('No publication · preview, quiet hours or no new matches')

def selftest():
    def sample(title='Analyst',loc='Pune',desc='BCA with 0-2 years of experience with SQL'):
        return classify(('test/1','Sample',title,loc,'https://jobs.lever.co/demo/1',desc,DAY+'T00:00:00+05:30'))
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
    print('107-job scan, batch, queue, eligibility, duplicate and destination tests passed')

if __name__=='__main__':
    selftest()
    mode = sys.argv[1] if len(sys.argv)>1 else 'preview'
    if mode=='check':
        check()
    elif mode in ('preview','live'):
        collect(mode)
    elif mode!='test':
        raise SystemExit('Unknown command')

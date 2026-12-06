from bs4 import BeautifulSoup
from urllib.parse import urlparse
from pathlib import Path
from datetime import datetime
import json, re
from .database import connect

RULES = {
 'Programming & Tech': ['python','coding','programming','developer','software','javascript','react','docker','github','ai tools','claude','tech','computer tricks','website','laptop','terminal','leetcode','dsa','pc tricks'],
 'Career & Jobs': ['career','job','interview','resume','linkedin','hiring','salary','remote job','fresher','placement','resignation'],
 'Self Development': ['self improvement','self development','mindset','motivation','discipline','habits','productivity','psychology','confidence','communication','personality'],
 'Fitness & Health': ['fitness','gym','workout','exercise','health','diet','muscle','yoga','nutrition'],
 'Finance & Business': ['finance','money','invest','investment','business','entrepreneur','startup','sip','stock market','credit card'],
 'Travel & Places': ['travel','trip','places to visit','tourism','hotel','flight','traveller'],
 'Food & Cooking': ['food','recipe','cooking','restaurant','cafe','eat'],
 'Entertainment & Memes': ['comedy','funny','meme','movie','song','music','bollywood','web series','gaming'],
 'Relationships & Wedding': ['relationship','love','couple','wedding','shadi','shaadi','marriage','dating','rishta'],
 'Learning & Knowledge': ['learn','knowledge','facts','education','science','english','spoken english','history','book','notes'],
 'Design & Photography': ['photography','photo','design','ui','ux','editing','art','poses'],
 'Shopping & Products': ['buy','shopping','product','amazon','gadgets','mobile','car','bike']
}
COLLECTION_CATEGORY = {
 'self development':'Self Development','exercise':'Fitness & Health','jobs':'Career & Jobs','interview':'Career & Jobs',
 'english':'Learning & Knowledge','movies':'Entertainment & Memes','trip':'Travel & Places','photography':'Design & Photography',
 'poses':'Design & Photography','pc tricks':'Programming & Tech','mobile tricks':'Programming & Tech','useful sites':'Programming & Tech',
 'info':'Learning & Knowledge','daily hacks':'Learning & Knowledge','shadi':'Relationships & Wedding','car / vehicl buy':'Shopping & Products',
 'to buy':'Shopping & Products'
}

def clean(s):
    return re.sub(r'\s+', ' ', s or '').strip()

def canonical(url):
    if not url: return None
    p=urlparse(url.strip())
    m=re.search(r'/(reel|p|tv)/([^/?#]+)', p.path)
    if not m: return None
    return f'https://www.instagram.com/{m.group(1)}/{m.group(2)}/', m.group(1), m.group(2)

def labelled_rows(node):
    out={}
    for tr in node.find_all('tr'):
        cells=tr.find_all(['td','th'],recursive=False)
        if len(cells)>=2:
            key=clean(cells[0].get_text(' ',strip=True)).rstrip(':')
            if key and key not in out:
                out[key]=cells[1].get_text('\n',strip=True)
    return out

def extract_media(card, anchor):
    rows=labelled_rows(card)
    url=anchor.get('href','')
    # In the export the URL is shown in a colspan cell; use the anchor as canonical source.
    caption=rows.get('Caption','')
    owner_name=owner_username=''
    hashtags=[]
    for h in card.find_all('h2'):
        heading=clean(h.get_text(' ',strip=True))
        block=h.parent
        if heading=='Owner':
            # Each owner section has a nested table; the first Name/Username pair is the creator.
            for tr in block.find_all('tr'):
                cells=tr.find_all(['td','th'],recursive=False)
                if len(cells)>=2:
                    k=clean(cells[0].get_text(' ',strip=True)); v=clean(cells[1].get_text(' ',strip=True))
                    if k=='Name' and not owner_name: owner_name=v
                    elif k=='Username' and not owner_username: owner_username=v
        elif heading=='Hashtags':
            # Hashtag values live in nested _a6-p elements under this heading.
            for tag_card in block.find_all('div',class_='_a6-g'):
                direct=[d for d in tag_card.find_all('div',recursive=False) if '_a6-p' in (d.get('class') or [])]
                if direct:
                    v=clean(direct[0].get_text(' ',strip=True))
                    if v and v.lower() not in ('name','hashtags') and not v.startswith('URL'):
                        hashtags.append(v.lstrip('#'))
    # Hashtags are also recoverable from caption text if the export omits the separate section.
    if not hashtags:
        hashtags=re.findall(r'#([\w\u0080-\uffff]+)',caption)
    return {'url':url,'caption':caption,'hashtags':' '.join(dict.fromkeys(hashtags)),
            'creator_name':owner_name,'creator_username':owner_username}

def timestamp_for(card):
    # Timestamp is a sibling in the outer export card, not part of nested media metadata.
    node=card.find('div',class_='_a6-o',recursive=False)
    return clean(node.get_text(' ',strip=True)) if node else ''

def classify(caption, hashtags, creator, collection_names=''):
    text=' '.join([caption or '',hashtags or '',creator or '']).lower()
    scores=[]
    for cat, words in RULES.items():
        score=sum(1 for w in words if w in text)
        if score: scores.append((score,cat))
    # Existing named collections are a useful user-curated signal, but remain lower priority than text.
    for name in (collection_names or '').split(' | '):
        mapped=COLLECTION_CATEGORY.get(name.strip().lower())
        if mapped: scores.append((1,mapped))
    if not scores: return 'Uncategorised','pending',0.0
    scores.sort(key=lambda x:(x[0],x[1]),reverse=True)
    score,cat=scores[0]
    confidence=min(.90,.48+score*.10)
    return cat,'keyword' if text.strip() else 'collection',confidence

def parse_posts(path):
    soup=BeautifulSoup(Path(path).read_text(encoding='utf-8'),'lxml')
    main=soup.find('main')
    out={}
    for outer in main.find_all('div',class_='_a6-g',recursive=False):
        a=outer.find('a',href=re.compile(r'instagram\.com/(reel|p|tv)/'))
        if not a: continue
        card=a.find_parent('div',class_='_a6-g')
        parsed=canonical(a.get('href',''))
        if not parsed: continue
        url,kind,short=parsed
        d=extract_media(card,a); d.update(url=url,media_type=kind,shortcode=short,saved_at=timestamp_for(outer))
        # One canonical record per URL. Preserve the first saved timestamp in this export.
        out.setdefault(url,d)
    return list(out.values())

def parse_collections(path):
    soup=BeautifulSoup(Path(path).read_text(encoding='utf-8'),'lxml')
    main=soup.find('main'); records=[]; collection_meta=[]
    for outer in main.find_all('div',class_='_a6-g',recursive=False):
        # Metadata table is the first table in the collection wrapper.
        meta={}
        first_table=outer.find('table')
        for tr in (first_table.find_all('tr',recursive=False) if first_table else []):
            cells=tr.find_all(['td','th'],recursive=False)
            if len(cells)>=2: meta[clean(cells[0].get_text(' ',strip=True))]=clean(cells[1].get_text(' ',strip=True))
        name=meta.get('Name','').strip()
        if not name: continue
        collection_meta.append({'name':name,'type':meta.get('Type',''),'privacy':meta.get('Privacy',''),'updated_at':meta.get('Update time','')})
        for a in outer.find_all('a',href=re.compile(r'instagram\.com/(reel|p|tv)/')):
            card=a.find_parent('div',class_='_a6-g')
            parsed=canonical(a.get('href',''))
            if not parsed: continue
            url,kind,short=parsed
            d=extract_media(card,a); d.update(url=url,media_type=kind,shortcode=short,collection_name=name)
            records.append(d)
    return collection_meta,records

def import_exports(posts_path, collections_path=None):
    posts=parse_posts(posts_path)
    collection_meta, collection_records=parse_collections(collections_path) if collections_path else ([],[])
    merged={r['url']:r for r in posts}
    memberships=set()
    for r in collection_records:
        url=r['url']; memberships.add((url,r['collection_name']))
        if url not in merged: merged[url]=r.copy()
        else:
            old=merged[url]
            for k in ('caption','hashtags','creator_name','creator_username'):
                if not old.get(k) and r.get(k): old[k]=r[k]
    collection_by_url={}
    for url,name in memberships: collection_by_url.setdefault(url,set()).add(name)
    with connect() as db:
        for c in collection_meta:
            db.execute('''INSERT INTO collections(name,collection_type,privacy,updated_at) VALUES(?,?,?,?)
              ON CONFLICT(name) DO UPDATE SET collection_type=excluded.collection_type,privacy=excluded.privacy,updated_at=excluded.updated_at''',
              (c['name'],c['type'],c['privacy'],c['updated_at']))
        # Clear and rebuild memberships from the export, without touching user notes/favourites/categories.
        db.execute('DELETE FROM media_collections')
        for url,r in merged.items():
            names=sorted(collection_by_url.get(url,set()))
            cat,source,confidence=classify(r.get('caption',''),r.get('hashtags',''),r.get('creator_username',''), ' | '.join(names))
            raw=json.dumps({k:v for k,v in r.items() if k not in ('caption','hashtags')},ensure_ascii=False)
            db.execute('''INSERT INTO media(url,shortcode,media_type,caption,hashtags,creator_name,creator_username,saved_at,category,category_source,category_confidence,raw_json)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET
              shortcode=excluded.shortcode,media_type=excluded.media_type,
              caption=CASE WHEN excluded.caption!='' THEN excluded.caption ELSE media.caption END,
              hashtags=CASE WHEN excluded.hashtags!='' THEN excluded.hashtags ELSE media.hashtags END,
              creator_name=CASE WHEN excluded.creator_name!='' THEN excluded.creator_name ELSE media.creator_name END,
              creator_username=CASE WHEN excluded.creator_username!='' THEN excluded.creator_username ELSE media.creator_username END,
              saved_at=CASE WHEN excluded.saved_at!='' THEN excluded.saved_at ELSE media.saved_at END,
              raw_json=excluded.raw_json,
              category=CASE WHEN media.category_source='manual' THEN media.category ELSE excluded.category END,
              category_source=CASE WHEN media.category_source='manual' THEN 'manual' ELSE excluded.category_source END,
              category_confidence=CASE WHEN media.category_source='manual' THEN media.category_confidence ELSE excluded.category_confidence END''',
              (url,r.get('shortcode'),r.get('media_type','reel'),r.get('caption',''),r.get('hashtags',''),r.get('creator_name',''),r.get('creator_username',''),r.get('saved_at',''),cat,source,confidence,raw))
        for url,name in memberships:
            mid=db.execute('SELECT id FROM media WHERE url=?',(url,)).fetchone()['id']
            cid=db.execute('SELECT id FROM collections WHERE name=?',(name,)).fetchone()['id']
            db.execute('INSERT OR IGNORE INTO media_collections(media_id,collection_id) VALUES(?,?)',(mid,cid))
        db.commit()
        total=db.execute('SELECT count(*) FROM media').fetchone()[0]
        reels=db.execute("SELECT count(*) FROM media WHERE media_type='reel'").fetchone()[0]
        posts_count=db.execute("SELECT count(*) FROM media WHERE media_type='p'").fetchone()[0]
        memberships_count=db.execute('SELECT count(*) FROM media_collections').fetchone()[0]
        uncat=db.execute("SELECT count(*) FROM media WHERE category='Uncategorised'").fetchone()[0]
    return {'posts_unique':len(posts),'collection_media_occurrences':len(collection_records),'collections':len(collection_meta),
            'unique_media_in_collections':len({r['url'] for r in collection_records}),'memberships':memberships_count,
            'total_unique':total,'reels':reels,'posts':posts_count,'uncategorised':uncat}

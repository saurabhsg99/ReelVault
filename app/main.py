from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from .database import connect, init_db
from .importer import import_exports
import csv, io

ROOT=Path(__file__).resolve().parents[1]
app=FastAPI(title='ReelVault',version='1.1.0',description='Private local library for your Instagram saved posts')
app.mount('/static',StaticFiles(directory=ROOT/'app'/'static'),name='static')

@app.on_event('startup')
def startup(): init_db()

@app.get('/')
def home(): return FileResponse(ROOT/'app'/'static'/'index.html')

@app.get('/api/health')
def health(): return {'ok':True,'storage':'local SQLite'}

@app.get('/api/stats')
def stats():
    with connect() as db:
        total=db.execute('select count(*) from media').fetchone()[0]
        reels=db.execute("select count(*) from media where media_type='reel'").fetchone()[0]
        posts=db.execute("select count(*) from media where media_type='p'").fetchone()[0]
        fav=db.execute('select count(*) from media where is_favorite=1').fetchone()[0]
        archived=db.execute('select count(*) from media where is_archived=1').fetchone()[0]
        uncat=db.execute("select count(*) from media where category='Uncategorised'").fetchone()[0]
        collections=db.execute('select count(*) from collections').fetchone()[0]
        cats=db.execute('select category name,count(*) count from media where is_archived=0 group by category order by count desc').fetchall()
    return {'total':total,'reels':reels,'posts':posts,'favorites':fav,'archived':archived,'uncategorised':uncat,'collections':collections,'categories':[dict(x) for x in cats]}

@app.get('/api/categories')
def categories():
    with connect() as db: return [dict(x) for x in db.execute('select category name,count(*) count from media where is_archived=0 group by category order by count desc')]

@app.get('/api/collections')
def collections():
    with connect() as db:
        rows=db.execute('''SELECT c.id,c.name,c.collection_type,c.privacy,c.updated_at,COUNT(mc.media_id) count
          FROM collections c LEFT JOIN media_collections mc ON mc.collection_id=c.id
          GROUP BY c.id ORDER BY c.name COLLATE NOCASE''').fetchall()
    return [dict(x) for x in rows]

@app.get('/api/media')
def media(q:str='',category:str='',kind:str='',collection:str='',favorite:bool=False,archived:bool=False,limit:int=48,offset:int=0,sort:str='recent'):
    where=[]; args=[]
    if archived: where.append('m.is_archived=1')
    else: where.append('m.is_archived=0')
    if q:
        where.append("(m.caption LIKE ? OR m.hashtags LIKE ? OR m.creator_name LIKE ? OR m.creator_username LIKE ? OR m.notes LIKE ? OR m.shortcode LIKE ? OR m.url LIKE ?)")
        args += [f'%{q}%']*7
    if category: where.append('m.category=?'); args.append(category)
    if kind in ('reel','p'): where.append('m.media_type=?'); args.append(kind)
    if favorite: where.append('m.is_favorite=1')
    if collection:
        where.append('EXISTS (SELECT 1 FROM media_collections mc JOIN collections c ON c.id=mc.collection_id WHERE mc.media_id=m.id AND c.name=?)'); args.append(collection)
    clause=' WHERE '+' AND '.join(where)
    orders={
        'added_desc':'m.created_at DESC,m.id DESC',
        'added_asc':'m.created_at ASC,m.id ASC',
        'saved_desc':'CASE WHEN saved_order(m.saved_at) IS NULL THEN 1 ELSE 0 END,saved_order(m.saved_at) DESC,m.id DESC',
        'saved_asc':'CASE WHEN saved_order(m.saved_at) IS NULL THEN 1 ELSE 0 END,saved_order(m.saved_at) ASC,m.id ASC',
        'creator_asc':'COALESCE(NULLIF(m.creator_username,\'\'),NULLIF(m.creator_name,\'\'),\'\') COLLATE NOCASE ASC,m.id ASC',
        'creator_desc':'COALESCE(NULLIF(m.creator_username,\'\'),NULLIF(m.creator_name,\'\'),\'\') COLLATE NOCASE DESC,m.id DESC',
        # Keep older UI links working.
        'recent':'CASE WHEN saved_order(m.saved_at) IS NULL THEN 1 ELSE 0 END,saved_order(m.saved_at) DESC,m.id DESC',
        'creator':'COALESCE(NULLIF(m.creator_username,\'\'),NULLIF(m.creator_name,\'\'),\'\') COLLATE NOCASE ASC,m.id ASC',
    }
    order=orders.get(sort,orders['saved_desc'])
    with connect() as db:
        total=db.execute('select count(*) from media m'+clause,args).fetchone()[0]
        rows=db.execute('''SELECT m.*, (SELECT group_concat(c.name,' | ') FROM media_collections mc JOIN collections c ON c.id=mc.collection_id WHERE mc.media_id=m.id) collection_names
          FROM media m'''+clause+f' ORDER BY {order} LIMIT ? OFFSET ?',args+[min(max(limit,1),100),max(offset,0)]).fetchall()
    return {'total':total,'items':[dict(x) for x in rows],'limit':min(max(limit,1),100),'offset':max(offset,0)}

class Update(BaseModel):
    value: str | bool

@app.patch('/api/media/{media_id}/favorite')
def favorite(media_id:int):
    with connect() as db:
        row=db.execute('select is_favorite from media where id=?',(media_id,)).fetchone()
        if not row: raise HTTPException(404,'Reel not found')
        val=0 if row['is_favorite'] else 1
        db.execute('update media set is_favorite=? where id=?',(val,media_id))
    return {'is_favorite':bool(val)}

@app.patch('/api/media/{media_id}/archive')
def archive(media_id:int):
    with connect() as db:
        row=db.execute('select is_archived from media where id=?',(media_id,)).fetchone()
        if not row: raise HTTPException(404,'Reel not found')
        val=0 if row['is_archived'] else 1
        db.execute('update media set is_archived=? where id=?',(val,media_id))
    return {'is_archived':bool(val)}

@app.patch('/api/media/{media_id}/notes')
def notes(media_id:int, body:Update):
    with connect() as db:
        if not db.execute('select id from media where id=?',(media_id,)).fetchone(): raise HTTPException(404,'Reel not found')
        db.execute('update media set notes=? where id=?',(str(body.value),media_id))
    return {'ok':True}

@app.patch('/api/media/{media_id}/category')
def set_category(media_id:int,body:Update):
    value=str(body.value).strip()
    if not value: raise HTTPException(400,'Category cannot be empty')
    with connect() as db:
        if not db.execute('select id from media where id=?',(media_id,)).fetchone(): raise HTTPException(404,'Reel not found')
        db.execute("update media set category=?,category_source='manual',category_confidence=1 where id=?",(value,media_id))
    return {'category':value}

@app.post('/api/import')
def import_again():
    posts=ROOT/'imports'/'saved_posts.html'; collections_file=ROOT/'imports'/'saved_collections.html'
    if not posts.exists(): raise HTTPException(400,'Put saved_posts.html in the imports folder first.')
    return import_exports(str(posts),str(collections_file) if collections_file.exists() else None)

@app.get('/api/export.csv')
def export_csv():
    out=io.StringIO(); w=csv.writer(out)
    w.writerow(['url','type','caption','creator_name','creator_username','saved_at','category','hashtags','collections','notes','favorite','archived'])
    with connect() as db:
        rows=db.execute('''SELECT m.*,(SELECT group_concat(c.name,' | ') FROM media_collections mc JOIN collections c ON c.id=mc.collection_id WHERE mc.media_id=m.id) collection_names FROM media m ORDER BY m.id''')
        for r in rows:
            w.writerow([r['url'],r['media_type'],r['caption'],r['creator_name'],r['creator_username'],r['saved_at'],r['category'],r['hashtags'],r['collection_names'],r['notes'],r['is_favorite'],r['is_archived']])
    return StreamingResponse(iter([out.getvalue()]),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename=reelvault-export.csv'})

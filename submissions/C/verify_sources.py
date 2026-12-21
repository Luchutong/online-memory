from pathlib import Path
import requests,tarfile,csv,re,unicodedata,hashlib
q=list(csv.DictReader(open('submissions/C/queue.csv',encoding='utf8')))
for f in Path('data/meta').glob('*.commit'):
 name,sha=f.stem,f.read_text().strip()
 if not name.startswith(('weibo-','zhihu-')):continue
 subset=[r for r in q if name.startswith(r['platform']+'-')]
 dates={r['date'] for r in subset}
 dest=Path('scratch')/name
 dest.mkdir(exist_ok=True)
 if not all((dest/(d+'.md')).exists() for d in dates):
  with requests.get('https://codeload.github.com/justjavac/'+name+'/tar.gz/'+sha,stream=True,timeout=70) as resp:
   resp.raise_for_status()
   with tarfile.open(fileobj=resp.raw,mode='r|gz') as tar:
    for m in tar:
     if m.isfile() and m.name.split('/')[-2]=='archives' and Path(m.name).stem in dates and m.name.endswith('.md'):
      (dest/Path(m.name).name).write_bytes(tar.extractfile(m).read())
 print(name,len(dates),flush=True)
 for r in subset:
  u,l=r['source_url'].split('#L')
  assert u==f"https://github.com/justjavac/{name}/blob/{sha}/archives/{r['date']}.md"
  line=(dest/(r['date']+'.md')).read_text(encoding='utf8').splitlines()[int(l)-1]
  t=' '.join(unicodedata.normalize('NFKC',line.split('[',1)[1].split('](')[0]).split())
  assert t==r['title'] and hashlib.sha256(t.casefold().encode()).hexdigest()[:20]==r['item_id'],(t,r)
 print('matched',len(subset),flush=True)

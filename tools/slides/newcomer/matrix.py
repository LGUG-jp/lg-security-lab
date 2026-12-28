from pathlib import Path
from playwright.sync_api import sync_playwright
import os,shutil
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.getenv("CHROMIUM") or shutil.which("chromium"),args=['--no-sandbox'])
 for ver in ['要点版','短縮版','フル版']:
  p=b.new_page(offline=True)
  p.goto(next(f for f in (Path(__file__).resolve().parent/"build"/ver).glob('*.html') if '_view' not in f.name).resolve().as_uri())
  print(ver,p.evaluate("""()=>{
   const C=Course;let count=0;
   for(let code=0;code<162;code++){
    const m=Array.from({length:5},(_,j)=>j===4?['free','off'][Math.floor(code/81)]:['std','free','off'][Math.floor(code/3**j)%3]);
    C.state.modes=m;C.rearrange();const d=C.d;
    const docs=d.files.slice(-3).map(x=>new DOMParser().parseFromString(x.html,'text/html'));
    let next=33;
    const refs=[...docs[2].querySelectorAll('.refrow dt')].map(x=>Number(x.textContent)).filter(x=>x>=33);
    for(let n=33;n<=38;n++){
     const item=d.items.find(it=>it.num==n);
     if(!!item!==(m[n-33]!=='off'))throw Error(m+' item '+n);
     if(!item)continue;
     if(refs.shift()!==next||Number(C.pageNo(item))!==next)throw Error(m+' ref '+n);
     if(n!==next&&item.print)throw Error('stale print image');
     if(n===34&&m[1]==='std'&&m[2]==='std'&&!docs[1].querySelector('.bridge').textContent.includes((next+1)+'ページ'))throw Error('bridge');
     const section=docs[item.source-d.files.length+3].querySelectorAll('section')[item.index];
     if(section.querySelector('header span:last-child').textContent!=next++)throw Error(m+' number '+n);
     if(!!section.querySelector('.localgrid')!==(m[n-33]==='free'))throw Error(m+' template '+n)
    }
    if(refs.length||!d.items[0].notes.includes('まとめ（'+(next-1)+'）'))throw Error(m+' notes');
    count++
   }return count
  }"""));p.close()
 b.close()

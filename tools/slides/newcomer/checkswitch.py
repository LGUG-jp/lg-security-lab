from pathlib import Path
from playwright.sync_api import sync_playwright
import os,fitz,tempfile,shutil
with sync_playwright() as w,tempfile.TemporaryDirectory() as tmp:
 b=w.chromium.launch(executable_path=os.getenv("CHROMIUM") or shutil.which("chromium"),args=['--no-sandbox'])
 for ver,total in [('要点版',28),('短縮版',40),('フル版',54)]:
  errors=[]
  def load(path):
   p=b.new_page(offline=True,viewport={'width':1366,'height':768})
   p.set_default_timeout(9000);p.on('pageerror',lambda e:errors.append(str(e)) or print(str(e)));p.on('dialog',lambda d:d.accept())
   p.goto(path.resolve().as_uri());p.evaluate('!!window.Course');return p
  def frame(p,n):
   p.evaluate('n=>Course.go(Course.d.items.findIndex(it=>it.num===n))',n);p.locator('#loading').wait_for(state='hidden')
   return p.locator('#stage iframe:not([hidden])').element_handle().content_frame()
  def check(p,nums):
   assert p.evaluate('Course.d.items.filter(i=>/^3[3-7]$/.test(i.num)).map(i=>i.num).join()')==nums
   assert p.locator('#printArea article').count()==total-5+len(nums.split(',') if nums else [])
   assert p.locator('#contents').inner_text().count('第8章')==bool(nums),(nums,p.locator('#contents').inner_text()[-380:])
  def save(p,btn,name):
   with p.expect_download() as dl:p.click('#'+btn)
   path=Path(tmp)/name;dl.value.save_as(path);return path
  p=load(next(f for f in (Path(__file__).resolve().parent/"build"/ver).glob('*.html') if '_view' not in f.name))
  p.click('#editBtn')
  def setcases(p,btn,extra={}):
   p.click('#cases');p.click('#'+btn)
   for i,v in extra.items():p.locator('#caseRows select').nth(i).select_option(v)
   p.click('#applyCases')
  check(p,'33,34,35,36,37')
  setcases(p,'caseFree')
  for i in range(33,38):
   f=frame(p,str(i));assert '自団体の事例' in f.locator('body').inner_text()
   assert f.locator('.active .localgrid').evaluate("e=>getComputedStyle(e).display")=='grid'
   p.click('#editList');p.fill('#editText','テスト原稿'+str(i));p.click('#applyText')
  p.click('#editNotes');p.fill('#editText','非表示メモ37');p.click('#applyText')
  setcases(p,'caseOff');check(p,'');frame(p,'32');p.click('#next');assert p.evaluate('Course.d.items[Course.current].num')=='38'
  assert frame(p,'38').locator('.active header span:last-child').inner_text()=='33'
  assert '33　普段からの心構え' in p.locator('#contents').text_content()
  p.click('#undo');check(p,'33,34,35,36,37');p.click('#redo');check(p,'')
  setcases(p,'caseOff',{1:'free',3:'free'});check(p,'34,36')
  editor=save(p,'saveEdit','edit.html');p.close();p=load(editor);check(p,'34,36');p.click('#editBtn')
  out=save(p,'exportView','view.html');raw=out.read_text()
  for token in ['テスト原稿33','テスト原稿35','テスト原稿37','非表示メモ37','同級会の幹事','防災講座に申し込んだ母','名簿を添付しま','data:application/pdf','id="caseDialog"']:
   assert token not in raw,token
  q=load(out);check(q,'34,36')
  labels=q.locator('#contents').text_content()
  assert all(s in labels for s in ['33　テスト原稿34','34　テスト原稿36','35　普段からの心構え']),labels[-330:]
  with q.expect_download() as dl:q.evaluate("document.getElementById('notesSave').click()")
  txt=dl.value.path().read_text()
  assert '利用者による改変あり' in txt and 'CC BY 4.0' in txt and 'v0.1' in txt
  with q.expect_download() as dl:q.evaluate("document.getElementById('sourceBtn').click()")
  saved=dl.value.path().read_text()
  assert '利用者による改変あり' in saved and 'MIT License' in saved and 'Bitstream Vera' in saved
  assert '33 テスト原稿34' in txt and '35 普段からの心構え' in txt and 'まとめ（35）' in txt
  for n in ['34','36']:
   f=frame(q,n);assert 'テスト原稿'+n in f.locator('body').inner_text()
  q.click('#mode');assert q.locator('#study article').count()==q.evaluate('Course.d.items.length');q.click('#mode')
  q.click('#printBtn');q.evaluate('window.print=()=>{}');q.click('#printWide');q.wait_for_timeout(450)
  pdf=fitz.open(stream=q.pdf(prefer_css_page_size=True,print_background=True),filetype='pdf')
  print(ver,'PDF',len(pdf),[p.get_text()[:38] for p in pdf if 'テスト' in p.get_text()])
  assert len(pdf)==total-3
  for n in ['34','36']:assert any('テスト原稿'+n in pg.get_text() for pg in pdf),n
  for n,title in [(33,'テスト原稿34'),(34,'テスト原稿36'),(35,'普段からの心構え')]:
   assert any(str(n)+title in ''.join(pg.get_text().split()) for pg in pdf),n
  q.close()
  setcases(p,'caseDefault',{2:'off'});assert '35ページ' not in frame(p,'34').locator('body').inner_text()
  setcases(p,'caseDefault');assert '同級会' in frame(p,'33').locator('body').inner_text()
  setcases(p,'caseFree');assert 'テスト原稿37' in frame(p,'37').locator('body').inner_text()
  assert not errors,errors
  print(ver,'OK');p.close()
 b.close()

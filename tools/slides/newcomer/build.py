"""全国共通版のオフラインビルド。公開・配信操作は行わない。"""
import base64
import io
import json
import os
import re
import shutil
from html import escape
from pathlib import Path

import fitz
import pikepdf
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'build'
VERSION = '全国共通版 v0.1（レビュー版）｜2026-12-28'
NOTICE = (
    'Copyright (c) 2026 LGUG-jp and contributors　'
    '本文・講師ノート・図解・画像のうち、LGUG-jpと寄稿者が許諾できる部分は '
    'CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ で利用できます。'
    '再利用時は著作者・出典・ライセンスへのリンク・変更の有無を示し、既存の変更表示を残してください。'
    '第三者の資料・商標・フォント、各団体が追加した内容にはそれぞれの条件が適用されます。'
)
PROJECT = '初版企画・制作：@yu-k5　配布元　LGUG-jp「LG-Security-Lab」 https://github.com/LGUG-jp/lg-security-lab'
OFFICE = '20の執務室は生成AIで作成した架空の場面です。'
FICTION = '標準事例は複数の公表資料を基に業務・人数・会話等を組み替えています。団体の特定を避けるため個別の出典は非掲載です。各事例を原資料と直接照合することはできません。'


def read(name):
    return (ROOT / name).read_text(encoding='utf-8')


def write(path, content):
    path.write_text(content, encoding='utf-8', newline='\n')


def uri(kind, raw):
    return 'data:' + kind + ';base64,' + base64.b64encode(raw).decode('ascii')


def fill(template, fields):
    return re.sub(r'{{([\w:]+)}}', lambda m: fields[m[1]], template)


def references():
    fields = {}
    parts = re.split(r'^## (\d\d)　.*$', read('SOURCES.md'), flags=re.M)
    if parts[1::2] != [f'{i:02}' for i in range(1, 39)]:
        raise ValueError('出典台帳の番号を確認してください')
    for n, body in zip(parts[1::2], parts[2::2]):
        links = []
        for j, (text, url) in enumerate(re.findall(r'\[([^\]]+)\]\((https://[^)]+)\)', body)):
            fields[f'url:{n}:{j}'] = escape(url)
            fields[f'raw:{n}:{j}'] = url
            fields[f'name:{n}:{j}'] = escape(text)
            links.append(f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(text)}</a>')
        fields['links:' + n] = ' ／ '.join(links)
        fields['refs:' + n] = body.strip()
    fields['tableSource'] = (
        '19の表は総務省『地方公共団体における情報セキュリティポリシーに関するガイドライン』令和8年3月版'
        '（PDF 56・132〜133頁、図表22・注1）を基に、本教材の作成者が要約し、研修用の例を加えました。'
        '重要性Ⅲの「微妙な影響」は同133頁の表現です。 ' + fields['raw:19:1'])
    fields.update(checked='2026年12月28日', office=OFFICE, fiction=FICTION, project=PROJECT)
    # 表の出典はHTML本文とMarkdownノートの両方に差し込む。
    fields['rawTableSource'] = fields['tableSource']
    fields['tableSource'] = escape(fields['rawTableSource'])
    return fields


def render(browser, html, supplement=False):
    page = browser.new_page(offline=True, viewport={'width': 1280, 'height': 720})
    try:
        page.emulate_media(media='print')
        page.set_content(html)
        if supplement:
            page.wait_for_function('window.__supplementReady === true')
        page.evaluate('document.fonts.ready')
        page.evaluate('Promise.all([...document.images].map(i=>i.decode()))')
        raw = page.pdf(print_background=True, prefer_css_page_size=True)
        pdf = fitz.open(stream=raw, filetype='pdf')
        if supplement and len(pdf) != 1:
            raise ValueError('補足が1頁に収まりません')
        return pdf
    finally:
        page.close()


def notice_page(browser, heading, body):
    html = f"""<!doctype html><html lang="ja"><meta charset="utf-8">
    <style>@page{{size:960pt 540pt;margin:0}}
    body{{margin:0;border-top:6pt solid #007c75;padding:24pt 34pt;color:#17354a;
    font:14pt/1.55 'Noto Sans CJK JP',sans-serif}}
    h1{{font-size:20pt;margin:0 0 12pt;color:#00665e}}
    .fonts{{display:grid;grid-template-columns:1fr 1fr;gap:25pt;font:9.8pt/1.16 'Liberation Sans',sans-serif}}
    .fonts p{{margin:3pt 0 0}} p{{margin:0 0 12pt}}</style>
    <h1>{escape(heading)}</h1>{body}</html>"""
    doc = render(browser, html)
    if len(doc) != 1:
        raise ValueError(heading + 'の改ページを確認してください')
    return doc


def font_page(browser):
    # 原通知は別途保持し、印刷時は改行・段落だけを整える。
    vera, arev = read('licenses/DejaVu.txt').split('Arev Fonts Copyright')
    vera = vera.replace('\n .\n', '\n\n')
    columns = [''.join('<p>'+escape(block)+'</p>' for block in s.strip().split('\n\n'))
               for s in (vera, arev)]
    return notice_page(browser, 'DejaVu Sans Mono　フォントの権利表示',
        '<p style="font-size:11pt">DejaVu の変更部分はパブリックドメインです。右欄は Arev 由来の字形に限って適用されます。</p>'
        '<div class="fonts" lang="en">' +
        ''.join(f'<div><b>{name}</b>{col}</div>'
                for name, col in zip(('Bitstream Vera', 'Arev Fonts Copyright'), columns)) + '</div>')


def share_font_streams(raw):
    # 辞書とデータがともに同じフォントストリームだけを共有する。
    out = io.BytesIO()
    with pikepdf.open(io.BytesIO(raw)) as doc:
        cache = {}

        def share(d, key):
            stream = d.get(key)
            if not isinstance(stream, pikepdf.Stream):
                return
            signature = (stream.stream_dict.unparse(resolved=True), stream.read_raw_bytes())
            if signature in cache:
                d[key] = cache[signature]
            else:
                cache[signature] = stream

        for obj in doc.objects:
            if not isinstance(obj, pikepdf.Dictionary):
                continue
            if obj.get('/Type') == pikepdf.Name.Font:
                share(obj, '/ToUnicode')
                glyphs = obj.get('/CharProcs', {})
                for key in list(glyphs.keys()):
                    share(glyphs, key)
            if obj.get('/Type') == pikepdf.Name.FontDescriptor:
                for key in ('/FontFile', '/FontFile2', '/FontFile3'):
                    share(obj, key)
        doc.save(out, object_stream_mode=pikepdf.ObjectStreamMode.generate)
    return out.getvalue()


def print_pages(browser, data, template, folder, credit, fields):
    # 分冊独自の巻末は収録せず、画面IDに対応するページだけを選ぶ。
    docs = [render(browser, f['html']) for f in data['files']]
    for source, doc in zip(data['files'], docs):
        source['usesDejaVu'] = any('DejaVu' in f[3] for pg in doc for f in pg.get_fonts())
    helper = browser.new_page(offline=True)
    helper.add_script_tag(content=template.split('id="print-supplement-script">')[1].split('</script>')[0])
    result = fitz.open()
    extra = fitz.open()
    mapping = []

    def append(doc, idx, item, **info):
        page = doc[idx]
        if page.rect.width != 960 or page.rect.height != 540 or not page.get_text().strip():
            raise ValueError(item['title'])
        result.insert_pdf(doc, from_page=idx, to_page=idx, final=0)
        # 通常の画面は編集時と同じHTML印刷を使い、補足・権利表示だけ画像を保持する。
        if info['kind'] != 'screen':
            item['print'] = uri('image/png', page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5)).tobytes())
        mapping.append(dict(**info, title=item['title'], pdf_page=len(result)))

    for i, item in enumerate(data['items']):
        append(docs[item['source']], item['index'], item, kind='screen', num=item['num'], screen=i+1)
        for s in data['supplements']:
            if s['itemIndex'] != i:
                continue
            source = data['files'][item['source']]['html']
            html = helper.evaluate("""([raw,s])=>s.kind==='network'
                ?networkAppendixSource(raw,s.model):deskMailSupplementSource(raw,s.after_num)""", [source,s])
            doc = render(browser, html, True)
            append(doc, 0, s, kind='supplement', id=s['id'], num=s['label'], after_screen=i+1)
            extra.insert_pdf(doc)
    helper.close()
    if any(source['usesDejaVu'] for source in data['files']):
        sheet = data['fontSheet'] = {'title': 'フォントの権利表示'}
        append(font_page(browser), 0, sheet, kind='notice', id='font')
    meta = {'title': data['title'], 'subject': credit}
    if len(extra):
        included = sorted({s['after_num'] for s in data['supplements']})
        paragraphs = [data['title'], credit, PROJECT,
                      '本教材の作成者が総務省ガイドライン（令和8年3月版）等を基に構成した研修用の図解です。'
                      '掲載した配置や手順は一例です。各団体の規程に従ってください。',
                      '総務省『地方公共団体における情報セキュリティポリシーに関するガイドライン』',
                      fields['raw:19:1'].split('#')[0]]
        for n in included:
            pages = re.findall(r'001068239.pdf#page=(\d+)', fields['refs:'+n])
            paragraphs.append('本編' + n + '　総務省 PDF ' + '・'.join(pages) + '頁')
        if '16' in included:
            paragraphs.extend(['統計センター「入札説明書」（2024年12月4日）PDF 89・91頁　添付ファイルの取扱例',
                               fields['raw:16:2']])
        extra.insert_pdf(notice_page(browser, '印刷補足の出典・利用条件',
                         ''.join('<p style="font-size:13pt;line-height:1.45;margin-bottom:8pt">'+escape(s)+'</p>' for s in paragraphs)))
        extra.set_metadata(dict(meta, title=data['title']+'｜印刷補足'))
        (folder/'印刷補足.pdf').write_bytes(extra.tobytes(garbage=1, deflate=True))
    result.set_metadata(meta)
    raw = share_font_streams(result.tobytes(garbage=1, deflate=True))
    name = data['title'] + '.pdf'
    (folder/name).write_bytes(raw)
    data['pdf'] = dict(name=name, data=uri('application/pdf', raw))
    write(folder/'印刷ページ対応表.json', json.dumps(mapping, ensure_ascii=False, indent=2))
    return len(result)


def render_guide(title, credit, fields):
    guide = fill(read('guide.txt'), dict(author=PROJECT.split('　')[0], credit=credit,
                                         source=fields['rawTableSource'],
                                         office=OFFICE, fiction=FICTION))
    return f'{title}\n\n{guide}'


def build(browser, course, notes, label, profile):
    folder = OUT / label
    folder.mkdir(parents=True, exist_ok=True)
    title = course['title'] + '｜' + label
    credit = f'LG-Security-Lab　{label}　{VERSION}　{NOTICE}'
    fields = references()
    attribution = '\n'.join([title, credit, PROJECT, fields['rawTableSource'], OFFICE, FICTION])
    fields.update(attribution=escape(attribution), dejavu=escape(read('licenses/DejaVu.txt')),
                  label=label, title=escape(title), credit=escape(credit),
                  subtitle=escape(profile['subtitle']), duration=escape(profile['duration']),
                  mit=escape(read('licenses/共通基盤_MIT_LICENSE.txt')),
                  skip='' if label=='フル版' else f'<br>{label}はフル版の本編・章番号を共通で使います。省略した番号は飛びます。巻末出典はフル版共通です。')
    selected = [i for i in course['items'] if not i['num'].isdigit() or i['num'] in profile['include']]
    ids = [i['num'] for i in selected]
    if [n for n in ids if n.isdigit()] != profile['include']:
        raise ValueError(label + 'の収録順または番号が不正です')
    names = list(dict.fromkeys(i['file'] for i in selected))
    files = [dict(name=name, html=fill(read('slides/'+name), fields)) for name in names]
    items = []
    for i in selected:
        n = i['num']
        note = fill(notes[n].get(label, notes[n]['共通']), fields)
        if n in ('15','16','19','20','29','32','33','34'):
            note += '\n\n**参考資料**\n' + fields['refs:'+n]
        items.append(dict(num=n, title=i['title'], index=i['index'], source=names.index(i['file']), notes=note))
    supplements = [dict(s, itemIndex=ids.index(s['after_num'])) for s in course['supplements'] if s['after_num'] in ids]
    data = dict(title=title, material_version=VERSION, editable=True, items=items, files=files,
                supplements=supplements, **{k:profile[k] for k in ('chapters','profile') if k in profile})
    template = read('viewer.html')
    total = print_pages(browser, data, template, folder, credit, fields)
    fields.update(total=str(total), extra=f'印刷用補足は{len(supplements)}頁です。' if supplements else 'この版には印刷用補足がありません。')
    if 'fontSheet' in data:
        fields['extra'] += '印刷時は末尾にフォントの権利表示が1頁付きます。'
    fields['data'] = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    editor = folder/'R8_newcomer_security.html'
    write(editor, fill(template, fields))
    # 編集画面からの配布用出力と同じ経路で閲覧版を生成する。
    page = browser.new_page(offline=True)
    page.goto(editor.as_uri())
    write(folder/'R8_newcomer_security_view.html', page.evaluate('Course.exportHtml(false)'))
    page.close()
    write(folder/'講師用ノート.md', '# '+title+'\n\n'+
          '\n\n'.join('## '+i['num']+'　'+i['title']+'\n\n'+i['notes'] for i in items)+'\n\n'+attribution+'\n')
    write(folder/'README_JA.txt', render_guide(title, credit, fields))
    csv = folder/'CSV講師補足.md'
    if '03' in ids:
        item = items[ids.index('03')]
        write(csv, '# 本編03　CSV講師補足\n\n' + item['notes'] + '\n\n' + title + '\n' + credit + '\n' + PROJECT + '\n')
    else:
        csv.unlink(missing_ok=True)
    for name in ['SOURCES.md','CHANGELOG.md']:
        shutil.copyfile(ROOT/name, folder/name)
    shutil.copytree(ROOT/'licenses', folder/'ライセンス', dirs_exist_ok=True)
    print(label, len(profile['include']), len(items), total, flush=True)


if __name__ == '__main__':
    course = json.loads(read('course.json'))
    notes = json.loads(read('notes.json'))
    if list(notes) != [i['num'] for i in course['items']]:
        raise ValueError('受講者原稿と講師ノートの番号が一致しません')
    with sync_playwright() as w:
        browser = w.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'))
        for label, profile in course['profiles'].items():
            build(browser, course, notes, label, profile)
        browser.close()

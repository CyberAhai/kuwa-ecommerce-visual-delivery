"""python 生成审片台.py 工单.json 审片台.html"""
import argparse
import base64
import json
import mimetypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def render(data, output):
    items = data['rows']
    if not items or len({item['id'] for item in items}) != len(items):
        raise ValueError('至少需要一个图位，且图位 ID 必须唯一')
    if not data['project']['id'] or not data['project']['title']:
        raise ValueError('项目 ID 和标题不能为空')
    for item in items:
        for ref in item['refs'] + ([item['out']] if item['out'] else []):
            if ref not in data['images']:
                raise ValueError(f'缺少图片 {ref}')
    template = (ROOT / '审片台模板.html').read_text('utf8')
    js = '\n'.join((ROOT / name).read_text('utf8') for name in ['离线打包.js','附件与交接.js'])
    serialized = json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    html = template.replace('/*__NAVIGATION__*/',(ROOT/'图库导航.js').read_text('utf8')).replace('/*__MODULES__*/',js).replace('__CATALOG__',serialized)
    # Keep the previous HTML usable if writing the replacement fails.
    from tempfile import NamedTemporaryFile
    output=Path(output)
    with NamedTemporaryFile('w',dir=output.parent,encoding='utf8',delete=False) as f:
        temp=Path(f.name)
        try:
            f.write(html)
        except BaseException:
            f.close();temp.unlink(missing_ok=True);raise
    try: temp.replace(output)
    finally: temp.unlink(missing_ok=True)

def build(manifest, output):
    spec=json.loads(manifest.read_text('utf-8-sig'))
    images={}
    for key,filename in spec['images'].items():
        path=manifest.parent/filename
        images[key]={'name':path.name,'mime':mimetypes.guess_type(path.name)[0] or 'application/octet-stream',
                     'data':base64.b64encode(path.read_bytes()).decode()}
    try:
        from PIL import Image
        import io
        for key, filename in spec['images'].items():
            with Image.open(manifest.parent/filename) as im:
                images[key]['w'],images[key]['h']=im.size
                im.thumbnail((110,110))
                thumb=io.BytesIO();im.convert('RGB').save(thumb,'JPEG',quality=75)
                images[key]['thumb']='data:image/jpeg;base64,'+base64.b64encode(thumb.getvalue()).decode()
    except ImportError:
        pass
    render({'project':spec['project'],'rows':spec['rows'],'images':images},output)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('manifest',type=Path);cli.add_argument('output',type=Path)
    args=cli.parse_args();build(args.manifest,args.output)


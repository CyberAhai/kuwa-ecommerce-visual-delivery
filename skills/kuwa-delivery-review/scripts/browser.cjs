const {chromium}=require(require('path').resolve(process.argv[3]));
const path=require('path'),fs=require('fs'),url=require('url'),crypto=require('crypto');
async function verify(){
  const dir=path.resolve(process.argv[2]),spec=JSON.parse(fs.readFileSync(path.join(dir,'审片输入.json'),'utf8'));
  const browser=await chromium.launch({executablePath:process.argv[4],headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1600,height:980}});
    await page.goto(url.pathToFileURL(path.join(dir,'整单审片台.html')).href);
    const result=[];
    for(const row of spec.rows){
      await page.locator('#tabs button').filter({hasText:row.group}).first().click();
      const title=row.group==='主图'?'主图 '+row.setId+' · 整套':row.title;
      await page.locator('#railList button').filter({hasText:title}).first().click();
      if(row.group==='主图')await page.locator('#ratioTabs button').filter({hasText:row.title.split(' · ')[1]}).click();
      if(row.group==='详情' && spec.rows.filter(r=>r.group==='详情').length>1){
        const mode=page.locator('#readMode');if((await mode.textContent()).includes('逐片'))await mode.click();
      }
      const imgs=page.locator(row.group==='主图'?'#setGrid img:visible':'#left img:visible,#right img:visible');
      const displayed=await imgs.evaluateAll(async els=>Promise.all(els.map(async im=>{
        await im.decode();const bytes=await(await fetch(im.src)).arrayBuffer();
        return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('');
      })));
      const expected=[...row.refs,...(row.out?[row.out]:[])].map(k=>crypto.createHash('sha256').update(fs.readFileSync(path.resolve(dir,spec.images[k]))).digest('hex'));
      if(JSON.stringify(displayed)!==JSON.stringify(expected))throw Error('双栏配对失败 '+row.id);
      result.push({id:row.id,displayed});
    }
    const fingerprint = name => crypto.createHash('sha256').update(fs.readFileSync(path.join(dir,name))).digest('hex');
    fs.writeFileSync(path.join(dir,'审片版本.json'),JSON.stringify({
      html:fingerprint('整单审片台.html'),input:fingerprint('审片输入.json')
    }));
    fs.writeFileSync(path.join(dir,'浏览器读回.json'),JSON.stringify(result,null,2));console.log('双栏配对',result.length);
  }finally{await browser.close();}
}
verify().catch(e=>{console.error(e.message);process.exitCode=2;});

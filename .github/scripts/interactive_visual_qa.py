#!/usr/bin/env python3
"""Read-only browser QA on a checked-out static site, not the production host."""
from functools import partial
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT)))
Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}'
errors=[]
def require(ok,msg):
    print(('PASS: ' if ok else 'FAIL: ')+msg,flush=True)
    if not ok: errors.append(msg)
def hover_check(page,selector,label,edge=True,caption=False):
    loc=page.locator(selector).first
    if not loc.count() or not loc.is_visible():
        require(False,'missing visible '+label);return
    loc.scroll_into_view_if_needed();page.mouse.move(4,4);page.wait_for_timeout(250)
    box=loc.bounding_box(); y=box['y']+box['height']-2 if edge else box['y']+box['height']/2
    x=box['x']+box['width']/2
    if not 0 <= y < page.viewport_size['height']:
        y=box['y']+min(box['height']/2,36)
    page.mouse.move(x,y)
    samples=[]
    for n in range(13):
        samples.append(loc.evaluate('''(e, p)=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e),at=document.elementFromPoint(p.x,p.y),caption=e.querySelector('figcaption');return{hover:e.matches(':hover'),hit:!!at&&(e===at||e.contains(at)),x:r.x,y:r.y,w:r.width,h:r.height,anim:s.animationName,shadow:s.getPropertyValue('--qily-feedback-sway').trim(),color:s.color,bg:s.backgroundColor,caption:caption?getComputedStyle(caption).backgroundColor:null}}''',{'x':x,'y':y}))
        page.wait_for_timeout(50)
    stable=all(s['hover'] and s['hit'] and abs(s['x']-box['x'])<0.5 and abs(s['y']-box['y'])<0.5 and abs(s['w']-box['width'])<0.5 and abs(s['h']-box['height'])<0.5 for s in samples)
    require(stable,label+' hit area does not move (13 samples)')
    last=samples[-1];require(last['bg']=='rgb(255, 227, 155)' and last['color']=='rgb(18, 52, 59)',label+' light gold with dark text')
    require(any(s['anim']=='qilyComVisualSway' for s in samples) and len(set(s['shadow'] for s in samples))>1,label+' visible non-geometric sway')
    if caption:require(last['caption']=='rgb(255, 227, 155)',label+' caption gold on hover')
    page.mouse.move(4,4);page.wait_for_timeout(420)
    require(loc.evaluate("e=>!e.matches(':hover')&&getComputedStyle(e).animationName!=='qilyComVisualSway'"),label+' feedback stops when pointer leaves')
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page(viewport={'width':1363,'height':936},reduced_motion='no-preference')
    page.route('**/*',lambda route: route.continue_() if route.request.url.startswith(base) else route.abort())
    page.goto(base+'/',wait_until='domcontentloaded')
    hover_check(page,'#qilyCnPrimaryNavigation a[href="/archive/profile/tools/"]','header nav entry')
    hover_check(page,'#qily-project-stack .qily-home-project-visual>a:nth-child(1)','home image entry',caption=True)
    hover_check(page,'#qily-project-stack .qily-home-project-visual>a:nth-child(2)','home second image entry',caption=True)
    hover_check(page,'#qily-project-stack .qily-home-project-visual>a:nth-child(3)','home third image entry',caption=True)
    # Owner portrait and resource pair: fixed layout and approved destinations.
    def owner_layout():
        return page.evaluate("""()=>{const q=s=>document.querySelector(s),box=e=>e.getBoundingClientRect(),l=box(q('.qily-home-collaboration__left')),r=box(q('.qily-home-collaboration__roles')),i=box(q('.qily-home-collaboration__portrait')),g=box(q('#qily-secondary-assets')),a=[...q('#qily-secondary-assets').querySelectorAll('a')];return {count:document.querySelectorAll('#qily-secondary-assets').length,links:a.map(e=>e.getAttribute('href')),left:{x:l.x,w:l.width,b:l.bottom},right:{x:r.x,y:r.y,b:r.bottom},portrait:{x:i.x,w:i.width,b:i.bottom},group:{x:g.x,w:g.width,y:g.y,b:g.bottom},cards:a.map(e=>({x:box(e).x,w:box(e).width,y:box(e).y,b:box(e).bottom,overflow:e.scrollWidth>e.clientWidth+2}))}}""")
    v=owner_layout()
    require(v['count']==1 and v['links']==['/archive/records/','/resources/#companyDirectory'],'resource summaries moved once; walking records and precise company directory destinations retained')
    require(abs(v['left']['b']-v['right']['b'])<=2 and abs(v['group']['b']-v['right']['b'])<=2,'desktop resource cards and adjacent roles share bottom axis')
    require(v['group']['y']>=v['portrait']['b'] and abs(v['group']['x']-v['portrait']['x'])<=2 and abs(v['group']['w']-v['portrait']['w'])<=2 and not any(c['overflow'] for c in v['cards']),'desktop resource cards under portrait and no label clipping')
    hover_check(page,'#qily-secondary-assets a[href="/archive/records/"]','walking records entry')
    hover_check(page,'#qily-secondary-assets a[href="/resources/#companyDirectory"]','industry directory entry')
    for width in (390,320):
        page.set_viewport_size({'width':width,'height':844})
        page.goto(base+'/',wait_until='domcontentloaded')
        v=owner_layout()
        require(v['group']['y']>=v['portrait']['b'] and v['right']['y']>=v['group']['b'] and not any(c['overflow'] for c in v['cards']),f'mobile {width}: portrait, resources and role cards stack without clipping')
    # Preserve the distinct page-level menu and the owner-profile directory shortcut.
    for width,height in ((1363,936),(390,844),(320,740)):
        page.set_viewport_size({'width':width,'height':height})
        page.goto(base+'/',wait_until='domcontentloaded')
        page.locator('#qily-secondary-assets a[href="/resources/#companyDirectory"]').click()
        page.wait_for_url(base+'/resources/#companyDirectory')
        page.wait_for_function("""()=>{const t=document.querySelector('#companyDirectory'),h=document.querySelector('header.site-header');if(!t||!h||document.querySelector('#companyGrid')?.children.length!==100)return false;const gap=t.getBoundingClientRect().top-h.getBoundingClientRect().bottom;return gap>=-1&&gap<=45}""",timeout=15000)
        actual=page.evaluate("""()=>{const toolbar=document.querySelector('#companyDirectory'),header=document.querySelector('header.site-header'),search=document.querySelector('#searchInput'),filters=document.querySelector('#filters'),grid=document.querySelector('#companyGrid');const t=toolbar.getBoundingClientRect(),h=header.getBoundingClientRect(),s=search.getBoundingClientRect(),f=filters.getBoundingClientRect();return {count:document.querySelectorAll('#companyDirectory').length,hash:location.hash,clearance:t.top-h.bottom,searchVisible:s.top>=h.bottom&&s.bottom<=innerHeight,filtersVisible:f.top>=h.bottom&&f.bottom<=innerHeight,firstVisible:grid.firstElementChild.getBoundingClientRect().top<innerHeight,cards:grid.children.length,overflow:document.documentElement.scrollWidth>innerWidth+2}}""")
        require(actual['count']==1 and actual['hash']=='#companyDirectory' and -1<=actual['clearance']<=45 and actual['searchVisible'] and actual['filtersVisible'] and actual['firstVisible'] and actual['cards']==100 and not actual['overflow'],f'width {width}: shortcut reaches unobscured directory, search, filters and 100 companies: {actual}')
        page.goto(base+'/',wait_until='domcontentloaded')
        page.locator('#qilyCnPrimaryNavigation a[data-qily-nav-key="resources"][href="/resources/"]').click()
        page.wait_for_url(base+'/resources/')
        require(page.evaluate('location.hash === "" && window.scrollY <= 2'),f'width {width}: main Resources menu remains page-top entrance')
    # Talent resume cards follow the adjacent industry resources on narrow screens.
    for width,columns in ((320,1),(390,1),(560,1),(561,2),(768,2),(1000,2),(1363,4)):
        page.set_viewport_size({'width':width,'height':936})
        page.goto(base+'/resources/',wait_until='domcontentloaded')
        grid=page.evaluate("""()=>{const a=document.querySelector('#industryCollaboration .qily-electrical-recommendations__grid'),b=document.querySelector('#qilyHumanResources .qily-hr-grid'),as=getComputedStyle(a),bs=getComputedStyle(b),ar=a.getBoundingClientRect(),br=b.getBoundingClientRect(),c=[...b.children],last=c[c.length-1],pdf=b.querySelector('a.qily-hr-pdf'),pending=[...b.querySelectorAll('.qily-hr-placeholder-content span')];return {columns:bs.gridTemplateColumns.split(' ').length,sharedGrid:as.gridTemplateColumns===bs.gridTemplateColumns&&as.gap===bs.gap&&Math.abs(ar.x-br.x)<1&&Math.abs(ar.width-br.width)<1,sharedPlaceholderHeight:Math.abs(a.lastElementChild.getBoundingClientRect().height-last.getBoundingClientRect().height)<1,cards:c.length,overflow:c.some(e=>e.scrollWidth>e.clientWidth+2),pdfSolid:getComputedStyle(pdf).borderStyle==='solid'&&pdf.getAttribute('href').includes('.pdf'),pending:pending.length,pendingDashed:pending.every(e=>getComputedStyle(e).borderStyle==='dashed'&&!e.closest('a,button'))}}""")
        require(grid['columns']==columns and grid['cards']==4 and not grid['overflow'] and grid['pdfSolid'] and grid['pending']==3 and grid['pendingDashed'] and (width>1000 or grid['sharedGrid'] and grid['sharedPlaceholderHeight']),f'width {width}: HR responsive columns, aligned narrow cards, unchanged PDF and dashed placeholders: {grid}')
        # Typography and visible controls must match the adjacent resource-card model,
        # not just nominal font tokens. Keep the HR eyebrow's approved gold color.
        parity=page.evaluate("""()=>{const a='#industryCollaboration ',b='#qilyHumanResources ',q=s=>document.querySelector(s),eq=(x,y,k)=>k.every(p=>getComputedStyle(q(x))[p]===getComputedStyle(q(y))[p]),dim=(x,y)=>{let r=q(x).getBoundingClientRect(),s=q(y).getBoundingClientRect();return Math.abs(r.height-s.height)<1&&Math.abs(r.width-s.width)<(x.includes('__link')?26:1)};let text=['fontSize','fontWeight','lineHeight'];let button=[...text,'color','webkitTextFillColor','backgroundColor','border','borderRadius','padding'];let ct=a+'.qily-electrical-recommendation__link',pdf=b+'a.qily-hr-pdf',soon=a+'.qily-industry-collaboration__soon',pending=b+'.qily-hr-placeholder-content span';return {head:eq(a+'h2',b+'h2',text),intro:eq(a+'.qily-electrical-recommendations__note',b+'.qily-hr-heading>p',text),title:eq(a+'h3',b+'.qily-hr-slot h3',text),body:eq(a+'.qily-electrical-recommendation__overview',b+'.qily-hr-sample>p',text),eyebrow:eq(a+'.qily-electrical-recommendation__brand',b+'.qily-hr-eyebrow',[...text,'letterSpacing']),tag:eq(a+'.qily-electrical-recommendation__overview',b+'.qily-hr-tags li',['fontSize','lineHeight']),cta:eq(ct,pdf,button)&&dim(ct,pdf),pending:eq(soon,pending,button)&&dim(soon,pending),unclipped:[q(pdf),...document.querySelectorAll(pending)].every(e=>e.scrollWidth<=e.clientWidth+2)}}""")
        if not parity['cta'] or not parity['pending']:
            print(page.evaluate("""()=>{const a='#industryCollaboration ',b='#qilyHumanResources ';return [a+'.qily-electrical-recommendation__link',b+'a.qily-hr-pdf',a+'.qily-industry-collaboration__soon',b+'.qily-hr-placeholder-content span'].map(x=>{let e=document.querySelector(x),s=getComputedStyle(e),r=e.getBoundingClientRect();return {selector:x,width:r.width,height:r.height,font:s.fontSize,weight:s.fontWeight,line:s.lineHeight,color:s.color,fill:s.webkitTextFillColor,bg:s.backgroundColor,border:s.border,radius:s.borderRadius,pad:s.padding}})}"""),flush=True)
        require(all(parity.values()),f'width {width}: talent typography and CTA/placeholder match resource VI: {parity}')
        if width==1363:
            hover_check(page,'#qilyHumanResources a.qily-hr-pdf','HR PDF entry')
    page.set_viewport_size({'width':1363,'height':936})
    page.goto(base+'/archive/profile/tools/',wait_until='domcontentloaded')
    toc=page.locator('.hero-inner>.toc>a');require(toc.count()==7,'seven method entries present')
    require(len(set(toc.evaluate_all('els=>els.map(e=>Math.round(e.getBoundingClientRect().y))')))==1,'seven method entries one desktop row')
    hover_check(page,'.hero-inner>.toc>a','method menu entry')
    page.goto(base+'/archive/profile/capabilities/#lecture-directory',wait_until='domcontentloaded')
    hover_check(page,'#lecture-directory .module-actions>a','voice lecture CTA')
    hover_check(page,'#project-evidence .module-actions>a','project evidence resume CTA')
    page.goto(base+'/archive/knowledge/terminology/',wait_until='domcontentloaded')
    hover_check(page,'.term-card a.term-opl-open','OPL entry')
    page.set_viewport_size({'width':390,'height':844});page.goto(base+'/archive/profile/tools/',wait_until='domcontentloaded')
    require(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 2'),'mobile tool page has no new horizontal overflow')
    page.set_viewport_size({'width':1363,'height':936});page.emulate_media(reduced_motion='reduce');page.goto(base+'/',wait_until='domcontentloaded')
    nav=page.locator('#qilyCnPrimaryNavigation a[href="/archive/profile/tools/"]');nav.scroll_into_view_if_needed();nav.hover();require(nav.evaluate('e=>getComputedStyle(e).animationName')=='none','reduced motion preference respected')
    # Aircraft: an automatic full fetch must expose controls only after the
    # original asset is locally playable. Test the real 24-second clip offline.
    if page.locator('#qily-flight-prebuffer-script-20261226').count():
        import hashlib
        media=ROOT/'QilyLean-Flight-V2-Web.mp4'
        require(media.is_file() and media.stat().st_size==24548400 and hashlib.sha256(media.read_bytes()).hexdigest()=='46584cabe5821fdc604da4a1dccb9fd6ee2c01a190ab432c92c6cd3838e149cf','aircraft original MP4 bytes, size and digest unchanged')
        flight_browser=p.chromium.launch(channel='chrome',headless=True)
        flight=flight_browser.new_page(viewport={'width':390,'height':844})
        flight.route('**/*',lambda route: route.continue_() if route.request.url.startswith((base,'blob:','data:')) else route.abort())
        flight.on('pageerror',lambda error: print('flight page error:',error,flush=True))
        flight.on('response',lambda response: print('flight media HTTP:',response.status,flush=True) if 'QilyLean-Flight-V2-Web.mp4' in response.url else None)
        flight.on('requestfailed',lambda request: print('flight media request failed:',request.failure,flush=True) if 'QilyLean-Flight-V2-Web.mp4' in request.url else None)
        flight.goto(base+'/',wait_until='domcontentloaded')
        try:
            flight.wait_for_function("['ready','error'].includes(document.querySelector('.qily-flight-buffer').dataset.state)",timeout=60000)
        finally:
            print('flight readiness diagnostic:',flight.evaluate('''()=>{const b=document.querySelector('.qily-flight-buffer'),v=document.querySelector('#qily-home-brand-extension video');return {state:b.dataset.state,progress:b.querySelector('progress').value,label:b.querySelector('[role=status]').textContent,srcType:v.currentSrc.split(':')[0],readiness:v.readyState,network:v.networkState,mediaError:v.error?.message,h264:v.canPlayType('video/mp4; codecs="avc1.640028, mp4a.40.2"')}}'''),flush=True)
        assert flight.locator('.qily-flight-buffer').get_attribute('data-state')=='ready','original MP4 was not ready for playback'
        player=flight.locator('#qily-home-brand-extension video.qily-plane-video')
        require(player.evaluate("v=>v.paused && v.currentTime===0 && v.controls && v.currentSrc.startsWith('blob:') && v.readyState>=3 && v.videoWidth===1920 && v.videoHeight===1080"),'automatic prefetch ready without autoplay, original 1080p local blob')
        require(flight.locator('.qily-flight-buffer').evaluate("e=>e.hidden && e.querySelector('progress').value===24548400"),'buffer completion verified before controls exposed')
        flight.evaluate("""()=>{const v=document.querySelector('#qily-home-brand-extension video'); window.flightQA={waiting:0,stalled:0,error:0};for(const event of ['waiting','stalled','error'])v.addEventListener(event,()=>window.flightQA[event]++);}""")
        flight.context.set_offline(True)
        try:
            player.evaluate("v=>{v.muted=true;return v.play()}")
            flight.wait_for_function("document.querySelector('#qily-home-brand-extension video').ended",timeout=40000)
            result=flight.evaluate("""()=>({...window.flightQA,ended:document.querySelector('#qily-home-brand-extension video').ended,current:document.querySelector('#qily-home-brand-extension video').currentTime,duration:document.querySelector('#qily-home-brand-extension video').duration})""")
            require(result['ended'] and result['duration']==24 and result['current']==24 and not any(result[k] for k in ('waiting','stalled','error')),'unchanged full 24-second offline playback with zero stalls: '+str(result))
        finally:
            flight.context.set_offline(False)
            flight.close()
            flight_browser.close()
    # Review-approved 2026-12-30 edition: verify the actual new page, not only generic navigation.
    brief='/briefs/archive/2026-12-30/'
    for width,height in [(1363,936),(390,844),(320,800)]:
        page.set_viewport_size({'width':width,'height':height})
        page.goto(base+brief,wait_until='domcontentloaded')
        page.wait_for_selector('#qily-brief-20261230 .qlb-sheet')
        page.evaluate("""async()=>{for(const im of document.querySelectorAll('.qlb-brief img'))im.loading='eager';await Promise.all([...document.querySelectorAll('.qlb-brief img')].map(im=>im.decode().catch(()=>{})));}""")
        page.add_style_tag(content='#qily-brief-20261230 .qlb-sheet{content-visibility:visible!important}')
        result=page.evaluate("""()=>{const a=document.querySelector('#qily-brief-20261230'),logos=[...a.querySelectorAll('.qlb-brand-logo')],imgs=[...a.querySelectorAll('img:not(.qlb-brand-logo)')],s=[...a.querySelectorAll('section.qlb-sheet')];return{width:innerWidth,scroll:document.documentElement.scrollWidth,sheets:s.length,logos:logos.length,logosDecoded:logos.filter(i=>i.complete&&i.naturalWidth===2048&&i.naturalHeight===368).length,imgs:imgs.length,decoded:imgs.filter(i=>i.complete&&i.naturalWidth>0).length,overflow:s.filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>e.id),inside:imgs.every(i=>{const r=i.getBoundingClientRect();return r.left>=-2&&r.right<=innerWidth+2&&r.width>0&&r.height>0;}),sample:a.textContent.includes('94.8%'),planning:a.textContent.includes('并非已实现的人力节省'),review:a.textContent.includes('审阅稿')}}""")
        print('brief 2026-12-30 visual metrics:',result,flush=True)
        require(result['sheets']==16 and result['logos']==0 and result['logosDecoded']==0 and result['imgs']==19 and result['decoded']==19 and result['sample'] and result['planning'] and not result['review'],f'new briefing {width}px: 16 sections, all images decoded, evidence and forecast remain distinct')
        require(page.locator('#qily-brief-20261230 .qlb-footer').count()==1 and page.locator('#qily-brief-20261230 .qlb-rule').count()==0 and page.locator('.knowledge-brief-hero').count()==1 and page.locator('#qily-brief-20261230-toc a').count()==16 and page.locator('#qily-brief-20261230 .module-heading').count()==16,'native web article has one header and attribution, no repeated PDF pagination')
        require(page.locator('#qily-brief-20261230 .qlb-sheet').evaluate_all("(els)=>els.every(e=>parseFloat(getComputedStyle(e).minHeight)===0 && parseFloat(getComputedStyle(e).marginBottom)===0)"),'native web sections flow with content, no paper height')
        require(result['scroll']<=width+2 and result['inside'] and not result['overflow'],f'new briefing {width}px: no page or sheet horizontal overflow')
        for filename in ['offset-finished.png','overlap-outside-v8.svg']:
            im=page.locator('#s3 .qlb-defect .qlb-drawing img[src="media/'+filename+'"]')
            require(im.count()==1 and im.evaluate('(i)=>i.complete&&i.naturalWidth>0&&i.getAttribute("data-full")===i.getAttribute("src")&&i.getAttribute("width")==="1448"&&i.getAttribute("height")==="1086"'),f'approved finished-carton illustration {filename} {width}px decoded; original retained')
        page.locator('#s3').scroll_into_view_if_needed()
        process=page.evaluate("""()=>[...document.querySelectorAll('#s3 .qlb-process-grid')].map(g=>[...g.querySelectorAll('.qlb-card')].map(c=>({src:c.querySelector('img').getAttribute('src'),label:c.querySelector('.qlb-label').innerText,y:c.querySelector('.qlb-drawing').getBoundingClientRect().top,note:c.querySelector('.qlb-note').getBoundingClientRect().top})))""")
        require([len(g) for g in process]==[3,2] and [e['src'] for g in process for e in g]==['media/before-track-v8.svg','media/tape-thumb.png','media/offset-finished.png','media/overlap-outside-v8.svg','media/flip-outside-v8.svg'],'V8 five diagrams in approved process order')
        require('箱内俯视' in process[0][0]['label'] and '箱内俯视' in process[0][2]['label'] and all('箱外仰视' in e['label'] for e in process[1]),'V8 correct inside/outside viewpoints')
        direction=page.locator('#s3 .qlb-logistics-direction')
        require(direction.count()==5 and direction.evaluate_all("(es)=>es.every(e=>e.innerText.includes('工艺物流方向')&&parseFloat(getComputedStyle(e).fontSize)>=16&&e.scrollWidth<=e.clientWidth+1)"),f'V8 all five diagrams have readable logistics direction {width}px')
        require('A盖局部覆盖B盖' in page.locator('#s3 .qlb-process-grid2 .qlb-card').first.inner_text(),'V8 A outside overlaps B inside')
        if width==1363:
            require(all(max(e['y'] for e in g)-min(e['y'] for e in g)<1 and max(e['note'] for e in g)-min(e['note'] for e in g)<1 for g in process),'V8 process image and note axes aligned')
        page.locator('#s5').scroll_into_view_if_needed()
        evidence=page.evaluate("""()=>{const cs=[...document.querySelectorAll('#s5 .qlb-evidence-grid .qlb-card')];return cs.map(c=>{const h=c.querySelector('h3'),v=[...h.querySelectorAll('span')],i=c.querySelector('img');return{size:h.getBoundingClientRect().height,y:i.getBoundingClientRect().top,spans:v.length,fit:v.every(s=>s.scrollWidth<=s.clientWidth+2),decoded:i.complete&&i.naturalWidth>0,orig:i.getAttribute('data-full')===i.getAttribute('src')}})}""")
        require(len(evidence)==3 and all(e['spans']==2 and e['fit'] and e['decoded'] and e['orig'] for e in evidence),f'C/D/E evidence headings and responsive images {width}px')
        if width==1363:
            require(max(e['size'] for e in evidence)-min(e['size'] for e in evidence)<1 and max(e['y'] for e in evidence)-min(e['y'] for e in evidence)<1,'desktop C/D/E image top axes match')
        labels=page.locator('#qily-brief-20261230 :is(.qlb-label,.qlb-mini,.qlb-caption,.qlb-fine,.qlb-note,.qlb-key,.qlb-explain,.qlb-name,.qlb-footer)')
        require(labels.evaluate_all("els=>els.every(e=>parseFloat(getComputedStyle(e).fontSize)>=16 && (e.scrollWidth<=e.clientWidth+2 || getComputedStyle(e).display==='inline'))"),f'all brief labels and annotations readable with no overflow {width}px')
        require(page.locator('#qily-brief-20261230 .qlb-label').evaluate_all(f"els=>els.every(e=>parseFloat(getComputedStyle(e).fontSize)>={18 if width>720 else 16})"),f'card labels conform to desktop/mobile typography {width}px')
        if width>720:
            metadata=page.locator('.knowledge-brief-hero .lean-brief-date')
            require(metadata.text_content().strip()=='2026-12-30｜2026年第53周 · 本周精选 · 制造运营与生产系统改善' and metadata.evaluate("e=>e.getBoundingClientRect().height<=parseFloat(getComputedStyle(e).lineHeight)+2 && e.scrollWidth<=e.clientWidth+2"),'desktop standard date/week/category metadata on one line')
        if width<=720:
            mobile_vi=page.evaluate("""()=>{const a=document.querySelector('#qily-brief-20261230'),tags=[...a.querySelectorAll('.qlb-label,.qlb-mini,.qlb-caption,.qlb-fine,.qlb-note,.qlb-key,.qlb-explain,.qlb-name')],d=document.querySelector('.knowledge-brief-hero .lean-brief-date'),r=d.getBoundingClientRect(),f=getComputedStyle(d);return{minimum:Math.min(...tags.map(e=>parseFloat(getComputedStyle(e).fontSize))),date:d.textContent.trim(),dateText:d.querySelector('time').textContent.trim(),dateSingle:d.querySelector('time').getClientRects().length===1,fit:d.scrollWidth<=d.clientWidth+2,lines:Math.round(r.height/parseFloat(f.lineHeight)),font:parseFloat(f.fontSize)}}""")
            require(mobile_vi['minimum']>=16 and mobile_vi['dateSingle'] and mobile_vi['fit'] and 1<=mobile_vi['lines']<=3 and mobile_vi['font']>=15 and mobile_vi['dateText']=='2026-12-30' and mobile_vi['date']=='2026-12-30｜2026年第53周 · 本周精选 · 制造运营与生产系统改善',f'mobile brief readable labels and standard date/week/category metadata without clipping {width}px')

        expected_photo_labels = ['A｜错位 · 箱外仰视','B｜错位 · 箱外仰视','C｜错位、翻边 · 箱外仰视','D｜错位、翻边 · 箱外局部斜视','E｜翻边 · 箱外局部斜视','F｜重叠 · 箱外斜仰视','G｜重叠 · 箱外斜仰视']
        actual_photo_labels = [' '.join(x.split()) for x in page.locator('#s4 h3,#s5 h3,#s7 h3').all_text_contents()]
        require(actual_photo_labels==expected_photo_labels, f'V11 physical evidence viewpoint labels retained {width}px')
        for section,filename,meaning in [('s8','offset-diagram-v11.svg','异常观察'),('s9','improvement-diagram-v11.svg','改善构思')]:
            diagram=page.locator('#'+section+' img')
            require(diagram.count()==1 and diagram.get_attribute('src')=='media/'+filename and diagram.get_attribute('data-full')=='media/'+filename and meaning in page.locator('#'+section).inner_text(),f'V11 {section} observation vs proposal and original image reference retained')
        if width==390:
            page.locator('#qily-brief-20261230-toc a[href="#s4"]').click()
            require(page.evaluate("location.hash")=="#s4","shared directory jumps to selected chapter")
            photo=page.locator('#s5 img[data-full="media/flip-c.jpeg"]')
            photo.scroll_into_view_if_needed();photo.click()
            require(page.locator('.qily-lightbox img').get_attribute('src')=='media/flip-c.jpeg','evidence lightbox uses original photo')
            require(page.locator('.qily-lightbox img').evaluate('async(i)=>{await i.decode();return i.naturalWidth===1536&&i.naturalHeight===2048;}'),'full-resolution original photo decodes')
            page.keyboard.press('Escape')
            require(page.locator('.qily-lightbox').count()==0,'evidence original photo viewer closes')
        if width==390:
            im=page.locator('#s2 .qlb-cad-view img')
            im.scroll_into_view_if_needed();im.click()
            require(page.locator('.qily-lightbox').is_visible(),'mobile CAD original-image preview opens')
            page.keyboard.press('Escape')
            require(page.locator('.qily-lightbox').count()==0,'mobile original-image preview closes')
    page.set_viewport_size({'width':1363,'height':936})
    latest=json.loads((ROOT/'qilylean/site-data.json').read_text())['briefings']['latest']['url']
    for route,selector in [('/', '.qily-home-brief1208'),('/briefs/', '[data-latest-brief-link]'),('/knowledge/', '[data-latest-brief-link]')]:
        # Test static fallback independently of the metadata fetch.
        page.route('**/qilylean/site-data.json',lambda route:route.abort())
        page.goto(base+route,wait_until='domcontentloaded')
        links=page.locator(selector).evaluate_all("els=>els.map(e=>e.getAttribute('href'))")
        require(bool(links) and all(link==latest for link in links),'latest static fallback matches site-data on '+route)
        page.unroute('**/qilylean/site-data.json')
        page.goto(base+route,wait_until='domcontentloaded')
        require(page.locator(selector).count()>0 and all(x==latest for x in page.locator(selector).evaluate_all("els=>els.map(e=>e.getAttribute('href'))")),'latest dynamic entry matches site-data on '+route)
    # 2027-01-02 is a second fixed fixture; keep all earlier edition checks above.
    edition='/briefs/archive/2027-01-02/'
    for width,height in [(1920,1000),(1363,936),(768,1000),(390,844),(375,812)]:
        page.set_viewport_size({'width':width,'height':height})
        page.goto(base+edition,wait_until='domcontentloaded')
        page.wait_for_selector('#qily-brief-20270102')
        metrics=page.evaluate('''()=>{let a=document.querySelector('#qily-brief-20270102'),e=document.querySelector('.qlc-eyebrow'),s=getComputedStyle(e),g=document.querySelector('.qlc-scenes'),c=[...g.children],flo=[...a.querySelectorAll('.qlc-flow')],bar=document.querySelector('.qlc-stack'),w=bar.getBoundingClientRect().width,parts=[...bar.children].map(x=>x.getBoundingClientRect().width/w),texts=[...a.querySelectorAll('p,li,td,th,h2,h3,strong,a,figcaption')].filter(x=>x.getBoundingClientRect().width>0&&x.getBoundingClientRect().height>0);return{sections:a.querySelectorAll(':scope>.qlc-section').length,toc:document.querySelectorAll('#qily-brief-20270102-toc a').length,overflow:document.documentElement.scrollWidth>innerWidth+2,articleOverflow:a.scrollWidth>a.clientWidth+2,labels:Math.min(...texts.map(x=>parseFloat(getComputedStyle(x).fontSize))),eyebrow:[parseFloat(s.fontSize),s.fontWeight,parseFloat(s.letterSpacing)],columns:getComputedStyle(g).gridTemplateColumns.split(' ').length,sceneCount:c.length,equalCards:Math.max(...c.map(x=>x.getBoundingClientRect().height))-Math.min(...c.map(x=>x.getBoundingClientRect().height))<2,skills:a.querySelectorAll('.qlc-skills .qlc-card').length,flow:flo.map(x=>x.children.length),parts,cycle:[...a.querySelectorAll('.qlc-pdca h3')].map(x=>x.innerText),cover:document.querySelector('meta[property="og:image"]').content,previous:[...document.querySelectorAll('.brief-adjacent a')].filter(x=>x.innerText.includes('上一期')).map(x=>x.getAttribute('href')),source:a.querySelector(".qlc-source").innerText.includes("本期构思源自一则短视频")&&!a.querySelector(".qlc-source a")&&!/tiktok|limuzsfmqus/i.test(a.innerHTML)}}''')
        print('brief 2027-01-02 metrics:',metrics,flush=True)
        require(metrics['sections']==8 and metrics['toc']==8 and metrics['labels']>=16 and not metrics['overflow'] and not metrics['articleOverflow'],f'2027 briefing {width}px all eight chapters, readable text and no overflow')
        require(page.locator('#briefTitle').evaluate("e=>getComputedStyle(e).webkitTextFillColor!=='rgb(255, 255, 255)' && e.getBoundingClientRect().height>0") and page.locator('.lean-brief-date .qlc-meta-chunk').evaluate_all("els=>els.length===3&&els.every(e=>getComputedStyle(e).webkitTextFillColor==='rgb(53, 86, 94)'&&e.getBoundingClientRect().height>0)"),'2027 headline and metadata contrast against white surface')
        require(metrics['eyebrow'][0]==21 and metrics['eyebrow'][1]=='400' and abs(metrics['eyebrow'][2]-.735)<.02,'2027 VI English eyebrow')
        require(metrics['sceneCount']==metrics['skills']==6 and metrics['columns']==(3 if width>800 else 1) and (metrics['equalCards'] or width<=800) and metrics['flow']==[5,5],'2027 responsive card and parallel flow structure')
        require(all(abs(x-y)<.005 for x,y in zip(metrics['parts'],[52/58,3/58,3/58])) and metrics['cycle']==['P｜计划','D｜执行','C｜检查','A｜处置'],'2027 exact sample ratios and PDCA direction')
        require(metrics['source'] and metrics['cover'].endswith('/2027-01-02/cover.png') and metrics['previous']==[brief,brief],'2027 generic source credit without platform link, cover, previous-edition navigation')
    page.goto(base+brief,wait_until='domcontentloaded')
    require(page.locator('.brief-adjacent a[href="'+edition+'"]').count()==2,'2026-12-30 top and bottom point forward to 2027 edition')
    page.goto(base+'/briefs/?year=2027#brief-directory',wait_until='domcontentloaded')
    page.wait_for_function("document.querySelector('#briefFilterStatus').innerText.includes('2027年')")
    require(page.locator('#briefCuratedGrid article:visible').count()==1 and page.locator('#briefCuratedGrid article:visible h2 a').get_attribute('href')==edition,'2027 filter shows exactly new edition')
    page.locator('#briefSearch').fill('5Why')
    require(page.locator('#briefCuratedGrid article:visible').count()==1,'search finds new 2027 article')
    page.locator('#briefSearch').fill('ZZZ-NO-MATCH-2027')
    require(page.locator('#briefCuratedGrid article:visible').count()==0,'no-match search is empty')
    browser.close()
server.shutdown()
print('FAIL' if errors else 'PASS',len(errors),'errors')
raise SystemExit(bool(errors))

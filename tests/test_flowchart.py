import asyncio, json, subprocess
from playwright.async_api import async_playwright
import pathlib, os
F=(pathlib.Path(__file__).resolve().parent.parent/'index.html').as_uri()
R=[]
def ok(name,cond,info=''):
    R.append((name,bool(cond),info)); print(('PASS ' if cond else 'FAIL ')+name+(' :: '+str(info) if info and not cond else ''))
ALIGN_JS='''()=>{const bad=[];const w=document.getElementById('world');
 const box=id=>{const el=w.querySelector('.node[data-id="'+id+'"]');return {x:el.offsetLeft,y:el.offsetTop,r:el.offsetLeft+el.offsetWidth,b:el.offsetTop+el.offsetHeight};};
 const on=(p,b)=>{const t=2.5;const inX=p.x>=b.x-t&&p.x<=b.r+t, inY=p.y>=b.y-t&&p.y<=b.b+t;
   return inX&&inY&&(Math.abs(p.x-b.x)<t||Math.abs(p.x-b.r)<t||Math.abs(p.y-b.y)<t||Math.abs(p.y-b.b)<t);};
 document.querySelectorAll('#gEdges path').forEach(p=>{const L=p.getTotalLength();const a=p.getPointAtLength(0),z=p.getPointAtLength(L);
   const f=box(p.dataset.f),t=box(p.dataset.t); if(!on(a,f)||!on(z,t)) bad.push(p.dataset.f+'>'+p.dataset.t+' '+[a.x,a.y,z.x,z.y].map(Math.round));});
 return {n:document.querySelectorAll('#gEdges path').length,bad};}'''
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or None)
        ctx=await b.new_context(viewport={'width':1440,'height':900})
        pg=await ctx.new_page(); errs=[]
        pg.on('console', lambda m: errs.append(m.type+': '+m.text) if m.type in ('error','warning') else None)
        pg.on('pageerror', lambda e: errs.append('pageerror: '+str(e)))
        reqs=[]; pg.on('request', lambda r: reqs.append(r.url) if not r.url.startswith('file:') and not r.url.startswith('data:') else None)
        await pg.goto(F); await pg.wait_for_timeout(700)
        await pg.screenshot(path='desktop.png')
        # structure
        st=await pg.evaluate('''()=>{const N=__fc.NODES,E=__fc.EDGES;const out={};N.forEach(n=>out[n.id]=E.filter(e=>e.f===n.id).length);
          return {stages:N.filter(n=>n.type==='stage').length,gates:N.filter(n=>n.type==='gate').length,
          dead:N.filter(n=>out[n.id]===0).map(n=>n.id),
          missing:N.filter(n=>n.type==='stage'&&!(n.purpose&&n.activities.length&&n.inputs.length&&n.deliverables.length&&n.owner&&n.checklist.length&&n.next)).map(n=>n.id),
          gateKinds:N.filter(n=>n.type==='gate').map(n=>E.filter(e=>e.f===n.id).map(e=>e.k).sort().join(','))}}''')
        ok('12 stages, 7 gates',st['stages']==12 and st['gates']==7,st)
        ok('every stage has all 7 fields',not st['missing'],st['missing'])
        ok('only explained terminal "end" has no outgoing path',st['dead']==['end'],st['dead'])
        ok('every gate has yes and no paths',all('yes' in g and 'no' in g for g in st['gateKinds']),st['gateKinds'])
        t=await pg.inner_text('h1'); ok('title',t.replace('\n','').upper().startswith('48PEGASUS|FROM IDEA TO REVENUE') or '48PEGASUS' in t, t)
        al=await pg.evaluate(ALIGN_JS); ok(f'connectors aligned at load ({al["n"]} edges)',not al['bad'],al['bad'])
        # every node opens panel (click)
        ids=await pg.evaluate("__fc.NODES.map(n=>n.id)")
        failed=[]
        for i in ids:
            await pg.evaluate(f"document.querySelector('#world .node[data-id=\"{i}\"]').click()")
            await pg.wait_for_timeout(60)
            r=await pg.evaluate(f'''()=>{{const n=__fc.NODES.find(x=>x.id==="{i}");const p=document.getElementById('panel');
              const txt=document.getElementById('pBody').innerText; return {{open:p.classList.contains('open'),title:document.getElementById('pTitle').textContent===n.title,
              secs:n.type!=='stage'||['Purpose','Key activities','Required inputs','Deliverables','Suggested owner','Completion checklist','Next step'].every(s=>txt.toUpperCase().includes(s.toUpperCase())),
              focus:document.activeElement.id}}}}''')
            if not (r['open'] and r['title'] and r['secs'] and r['focus']=='pTitle'): failed.append((i,r))
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(30)
        ok(f'all {len(ids)} nodes open their detail panel with required sections',not failed,failed)
        r=await pg.evaluate("[document.getElementById('panel').classList.contains('open'), document.activeElement.dataset.id]")
        ok('Esc closes panel and returns focus to node',(not r[0]) and r[1]==ids[-1],r)
        # panel path navigation & checklist persistence
        await pg.evaluate("__fc.openPanel('s10')"); await pg.wait_for_timeout(400)
        txt=await pg.inner_text('#pBody')
        ok('Stage 10 states trusted payment verification',('server-side' in txt and 'success page' in txt),'')
        await pg.screenshot(path='detail.png')
        await pg.click('#pBody input[data-ck="s10:0"]'); await pg.wait_for_timeout(50)
        prog=await pg.evaluate("document.querySelector('#world .node[data-id=\"s10\"] .pt').textContent")
        ls=await pg.evaluate("localStorage.getItem('48pegasus-checklists-v1')")
        ok('checklist updates card progress and saves',prog=='1/5' and 's10:0' in (ls or ''),(prog,ls))
        await pg.click('#pBody .path[data-go="g6"]'); await pg.wait_for_timeout(300)
        ok('panel path button navigates to Gate 6',(await pg.text_content('#pTitle'))=='Are sales, access and support ready?')
        await pg.click('#pClose'); await pg.wait_for_timeout(350)
        await pg.click('#pBody') if False else None
        # reset checklist state
        await pg.evaluate("localStorage.clear()")
        # filters
        phases=await pg.evaluate("[...document.querySelectorAll('.chip-f')].map(b=>b.dataset.phase)")
        fbad=[]
        for ph in phases:
            await pg.click(f'.chip-f[data-phase="{ph}"]'); await pg.wait_for_timeout(550)
            r=await pg.evaluate(f'''()=>{{const ph="{ph}"||null;const N=__fc.NODES,E=__fc.EDGES;
              const nd=N.filter(n=>document.querySelector('#world .node[data-id="'+n.id+'"]').classList.contains('dim')!==(!!ph&&n.phase!==ph)).map(n=>n.id);
              const ctxEdges=E.filter(e=>!ph||N.find(n=>n.id===e.f).phase===ph||N.find(n=>n.id===e.t).phase===ph).length;
              const vis=[...document.querySelectorAll('#gEdges path')].filter(p=>!p.classList.contains('dim')).length;
              const pressed=document.querySelector('.chip-f[aria-pressed="true"]').dataset.phase;
              return {{nd,ctxEdges,vis,pressed,t:document.getElementById('world').style.transform}}}}''')
            al=await pg.evaluate(ALIGN_JS)
            if r['nd'] or r['vis']!=r['ctxEdges'] or r['pressed']!=ph or al['bad'] or (ph and r['vis']==0): fbad.append((ph,r,al['bad']))
            if ph=='build': await pg.screenshot(path='/tmp/filter_build.png')
        ok(f'all {len(phases)} filters dim correctly, keep connected edges, connectors aligned',not fbad,fbad)
        await pg.click('.chip-f[data-phase=""]'); await pg.wait_for_timeout(500)
        # zoom
        s0=await pg.evaluate("__fc.view.s")
        await pg.click('#zIn'); await pg.wait_for_timeout(500); s1=await pg.evaluate("__fc.view.s")
        await pg.click('#zOut'); await pg.click('#zOut'); await pg.wait_for_timeout(500); s2=await pg.evaluate("__fc.view.s")
        ok('zoom in/out buttons',s1>s0*1.2 and s2<s1,(s0,s1,s2))
        await pg.mouse.move(700,500); await pg.mouse.wheel(0,-400); await pg.wait_for_timeout(200); s3=await pg.evaluate("__fc.view.s")
        ok('mouse wheel zoom',s3>s2,(s2,s3))
        await pg.click('#zoomPct'); await pg.wait_for_timeout(500); ok('100% button',abs(await pg.evaluate("__fc.view.s")-1)<1e-3)
        await pg.click('#zFit'); await pg.wait_for_timeout(500); s4=await pg.evaluate("__fc.view.s")
        ok('reset to fit returns to fit scale',abs(s4-s0)<1e-3,(s0,s4))
        # keyboard zoom
        await pg.evaluate("document.body.focus()")
        await pg.keyboard.press('+'); await pg.wait_for_timeout(100); k1=await pg.evaluate("__fc.view.s")
        await pg.keyboard.press('-'); await pg.keyboard.press('-'); await pg.wait_for_timeout(100); k2=await pg.evaluate("__fc.view.s")
        await pg.keyboard.press('0'); await pg.wait_for_timeout(100); k3=await pg.evaluate("__fc.view.s")
        ok('keyboard + - 0',k1>s4 and k2<k1 and abs(k3-s0)<1e-3,(k1,k2,k3))
        # drag pan (start on empty canvas area)
        t0=await pg.evaluate("[__fc.view.tx,__fc.view.ty]")
        await pg.mouse.move(1380,180); await pg.mouse.down(); await pg.mouse.move(1300,240,steps=6); await pg.mouse.move(1200,300,steps=6); await pg.mouse.up()
        t1=await pg.evaluate("[__fc.view.tx,__fc.view.ty]")
        ok('mouse drag pans',abs(t1[0]-t0[0]-(-180))<2 and abs(t1[1]-t0[1]-120)<2,(t0,t1))
        # drag that starts on a node must not open panel
        await pg.click('#zFit'); await pg.wait_for_timeout(500)
        bb=await pg.locator('#world .node[data-id="s8"]').bounding_box()
        cx,cy=bb['x']+bb['width']/2,bb['y']+bb['height']/2
        await pg.mouse.move(cx,cy); await pg.mouse.down(); await pg.mouse.move(cx+60,cy+30,steps=8); await pg.mouse.up(); await pg.wait_for_timeout(100)
        ok('drag starting on a node pans without opening it',not await pg.evaluate("document.getElementById('panel').classList.contains('open')"))
        await pg.mouse.click(cx+60,cy+30); await pg.wait_for_timeout(200)
        ok('plain click on node opens it',await pg.evaluate("document.getElementById('panel').classList.contains('open')&&document.getElementById('pTitle').textContent==='Test and secure'"))
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
        # pinch (synthetic touch pointers)
        await pg.click('#zFit'); await pg.wait_for_timeout(500)
        pin=await pg.evaluate('''()=>{const v=document.getElementById('viewport');const s0=__fc.view.s;
          const ev=(t,id,x,y)=>v.dispatchEvent(new PointerEvent(t,{pointerId:id,pointerType:'touch',clientX:x,clientY:y,bubbles:true,isPrimary:id===11}));
          ev('pointerdown',11,600,500);ev('pointerdown',12,700,500);
          for(let i=1;i<=10;i++){ev('pointermove',11,600-i*10,500);ev('pointermove',12,700+i*10,500);}
          ev('pointerup',11,500,500);ev('pointerup',12,800,500);return [s0,__fc.view.s];}''')
        ok('two-finger pinch zooms',pin[1]>pin[0]*2.5,pin)
        tp=await pg.evaluate('''()=>{const v=document.getElementById('viewport');const t0=__fc.view.tx;
          const ev=(t,x,y)=>v.dispatchEvent(new PointerEvent(t,{pointerId:21,pointerType:'touch',clientX:x,clientY:y,bubbles:true,isPrimary:true}));
          ev('pointerdown',900,300);for(let i=1;i<=8;i++)ev('pointermove',900-i*15,300);ev('pointerup',780,300);return [t0,__fc.view.tx];}''')
        ok('one-finger touch drag pans',abs(tp[1]-tp[0]+120)<2,tp)
        await pg.click('#zFit'); await pg.wait_for_timeout(500)
        # keyboard navigation
        await pg.evaluate("document.getElementById('zFit').focus()")
        seen=[]
        for _ in range(40):
            await pg.keyboard.press('Tab')
            idd=await pg.evaluate("document.activeElement&&document.activeElement.dataset&&document.activeElement.dataset.id||document.activeElement.id||document.activeElement.tagName")
            seen.append(idd)
            if idd=='start': break
        ok('Tab reaches first node (start)',seen[-1]=='start',seen)
        order=['start']
        for _ in range(len(ids)-1):
            await pg.keyboard.press('Tab'); order.append(await pg.evaluate("document.activeElement.dataset.id"))
        ok('Tab order follows the workflow through every node',order==ids,order)
        fr=await pg.evaluate("(()=>{const cs=getComputedStyle(document.activeElement);return cs.outlineStyle+' '+cs.outlineWidth})()")
        sc=await pg.evaluate("[document.getElementById('viewport').scrollLeft,document.getElementById('viewport').scrollTop]")
        ok('viewport never scrolls (transform-based pan keeps alignment)',sc==[0,0],sc)
        await pg.evaluate("document.querySelector('#world .node[data-id=\"s1\"]').focus()")
        fr=await pg.evaluate("(()=>{const cs=getComputedStyle(document.activeElement);return [cs.outlineStyle,cs.outlineWidth,document.activeElement.matches(':focus-visible')]})()")
        ok('visible focus ring on focused stage',fr[0]=='solid' and fr[1]=='3px',fr)
        seq=[]
        for key in ['ArrowRight','ArrowDown','ArrowRight','ArrowRight','ArrowRight','ArrowDown','ArrowLeft']:
            await pg.keyboard.press(key); await pg.wait_for_timeout(60); seq.append(await pg.evaluate("document.activeElement.dataset.id"))
        ok('arrow keys move between connected nodes',seq==['g1','park','s1','g1','s2','bC','s2'] or seq[:5]==['g1','park','s1','g1','s2'],seq)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
        ok("Enter opens focused node",await pg.evaluate("document.getElementById('panel').classList.contains('open')"),await pg.evaluate("[document.activeElement.id,document.activeElement.dataset.id,document.getElementById('panel').className]"))
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
        await pg.keyboard.press(' '); await pg.wait_for_timeout(300)
        ok('Space opens focused node',await pg.evaluate("document.getElementById('panel').classList.contains('open')"))
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
        # gate focus ring
        await pg.evaluate("document.querySelector('#world .node[data-id=\"g4\"]').focus()")
        # resize + detailed alignment
        await pg.set_viewport_size({'width':1180,'height':760}); await pg.wait_for_timeout(500)
        al=await pg.evaluate(ALIGN_JS); ok('connectors aligned after resize',not al['bad'],al['bad'])
        await pg.click('#btnDetail'); await pg.wait_for_timeout(600)
        al=await pg.evaluate(ALIGN_JS); h=await pg.evaluate("document.getElementById('world').offsetHeight")
        ok('connectors aligned after expanding cards',not al['bad'] and h>2200,(al['bad'],h))
        await pg.screenshot(path='/tmp/detailed.png')
        await pg.click('#btnDetail'); await pg.wait_for_timeout(500)
        # list view desktop
        await pg.click('#btnList'); await pg.wait_for_timeout(300)
        ok('desktop list view toggle',await pg.evaluate("getComputedStyle(document.getElementById('listView')).display==='block'&&getComputedStyle(document.getElementById('canvasView')).display==='none'"))
        await pg.click('#btnCanvas'); await pg.wait_for_timeout(400)
        al=await pg.evaluate(ALIGN_JS); ok('back to flowchart, connectors aligned',not al['bad'],al['bad'])
        await pg.set_viewport_size({'width':1440,'height':900}); await pg.wait_for_timeout(500)
        # legend toggle
        await pg.click('#legendToggle'); c=await pg.evaluate("document.getElementById('legend').dataset.collapsed")
        await pg.click('#legendToggle'); c2=await pg.evaluate("document.getElementById('legend').dataset.collapsed")
        ok('legend hide/show',c=='true' and c2=='false')
        # reduced motion
        await pg.emulate_media(reduced_motion='reduce'); await pg.click('#zIn')
        td=await pg.evaluate("getComputedStyle(document.getElementById('world')).transitionDuration")
        ok('reduced motion disables transform animation',td in ('0s',''),td)
        await pg.emulate_media(reduced_motion='no-preference'); await pg.click('#zFit'); await pg.wait_for_timeout(500)
        # print
        await pg.emulate_media(media='print'); await pg.wait_for_timeout(300)
        await pg.screenshot(path='/tmp/print_screen.png',full_page=True)
        await pg.pdf(path='print.pdf',prefer_css_page_size=True,print_background=True)
        await pg.emulate_media(media='screen')
        ok('no console errors (desktop)',not errs,errs)
        ok('no network requests',not reqs,reqs)
        # mobile
        m=await b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=2)
        mp=await m.new_page(); merrs=[]
        mp.on('console', lambda x: merrs.append(x.text) if x.type=='error' else None); mp.on('pageerror', lambda e: merrs.append(str(e)))
        await mp.goto(F); await mp.wait_for_timeout(500)
        await mp.screenshot(path='mobile.png')
        r=await mp.evaluate("[getComputedStyle(document.getElementById('listView')).display,getComputedStyle(document.getElementById('canvasView')).display,document.documentElement.scrollWidth,document.querySelectorAll('#listView .lv-item, #listView .lv-branches > div').length]")
        ok('phone: vertical workflow shown, canvas hidden, no horizontal overflow',r[0]=='block' and r[1]=='none' and r[2]<=390,r)
        small=await mp.evaluate("[...document.querySelectorAll('#listView .pur, #listView .chip')].filter(e=>parseFloat(getComputedStyle(e).fontSize)<15).length")
        ok('phone body text >= 15px',small==0,small)
        await mp.tap('#listView button[data-id="s4"]'); await mp.wait_for_timeout(450)
        r=await mp.evaluate("[document.getElementById('panel').classList.contains('open'),document.getElementById('panel').getBoundingClientRect().width,document.getElementById('pTitle').textContent]")
        ok('phone: tapping a card opens full-width details',r[0] and r[1]>=389 and r[2]=='Plan the data and permissions',r)
        await mp.screenshot(path='/tmp/mobile_panel.png')
        txt=await mp.inner_text('#pBody'); ok('Stage 4 includes customer-data separation','separation' in txt)
        await mp.tap('#pClose'); await mp.wait_for_timeout(400)
        await mp.tap('#listView button.chip[data-go="s5"]'); await mp.wait_for_timeout(900)
        ok('phone: route chip jumps to target step',await mp.evaluate("document.activeElement.dataset.id==='s5'"))
        await mp.tap('.chip-f[data-phase="market"]'); await mp.wait_for_timeout(900)
        r=await mp.evaluate("[...document.querySelectorAll('.lv-phase')].map(s=>s.classList.contains('dim'))")
        ok('phone: phase filter dims other phases',r==[True,True,True,True,False,True],r)
        await mp.evaluate("window.scrollTo(0,0)"); await mp.tap('.chip-f[data-phase=""]'); await mp.wait_for_timeout(300)
        await mp.evaluate("window.scrollTo(0,0)"); await mp.wait_for_timeout(200)
        await mp.screenshot(path='mobile.png')
        await mp.screenshot(path='/tmp/mobile_full.png',full_page=True)
        ok('no console errors (mobile)',not merrs,merrs)
        await b.close()
    out=subprocess.run(['pdftotext','print.pdf','-'],capture_output=True,text=True).stdout
    pages=subprocess.run(['pdfinfo','print.pdf'],capture_output=True,text=True).stdout
    titles=["Identify the customer and problem","Choose the product model","Define the first release","Plan the data and permissions","Design the experience","Choose technology and estimate costs","Build the functional product","Test and secure","Run a customer pilot","Prepare sales and onboarding","Launch and sell","Maintain, improve or retire"]
    norm=' '.join(out.split()).lower()
    miss=[t for t in titles if t.lower() not in norm]
    ok('print PDF contains all 12 stages',not miss,miss)
    gates=["evidence of demand","financially workable","design approved","critical tests passed","main workflow","support ready","delivering value"]
    ok('print PDF contains all 7 gates',all(g in norm for g in gates),[g for g in gates if g not in norm])
    ok('print PDF contains checklists & owners',norm.count('completion checklist')>=12 and norm.count('suggested owner')>=12)
    print([l for l in pages.splitlines() if 'Pages' in l or 'Page size' in l])
    print('SUMMARY',sum(1 for r in R if r[1]),'/',len(R))
asyncio.run(main())

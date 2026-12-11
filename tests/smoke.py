import asyncio, json, os, sys
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL='file://'+os.path.join(ROOT,'index.html')
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width':390,'height':844}, device_scale_factor=2)
        pg = await ctx.new_page(); errs=[]; r={}
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept('Paper City')))
        await pg.goto(URL); await pg.wait_for_timeout(1800)
        await pg.click('text=I have a job'); await pg.click('text=Start'); await pg.click('nav >> text=Today')
        r['mode_paycheck']= await pg.evaluate("S.mode==='paycheck' && S.taxPct===0")
        await pg.click('.schip >> nth=0')
        await pg.fill('#inAmt','1200'); await pg.click('.btn:has-text("Add")')
        a=await pg.evaluate("(()=>{const d=computeAll().byDay[todayKey()];return Object.fromEntries(S.piles.map(p=>[p.name,Math.round(d.alloc[p.id])]))})()")
        r['paycheck_split']=a
        r['rent_900_bills_300']= a['Rent or mortgage']==900 and a['Bills']==300
        txt=await pg.inner_text('#app')
        r['no_build_number']= 'BUILD' not in txt.upper()
        r['no_yours']= 'yours' not in txt.lower()
        r['no_tag_or_debt_in_moneyout']= 'tag' not in txt.lower() and 'debt' not in txt.lower()
        r['spending_money_row']= 'SPENDING MONEY' in txt.upper()
        r['still_needed']= 'still needed this month' in txt
        # tap today's entry to edit
        await pg.click('.chip:has-text("✎")')
        r['tap_goes_to_log_edit']= await pg.evaluate("tab==='history' && editing!==null") and await pg.locator('#edAmt').count()==1
        await pg.fill('#edAmt','1250'); await pg.click('text=Save'); 
        r['edit_saved']= await pg.evaluate("S.income[0].amount===1250")
        # add a job source
        await pg.click('nav >> text=Today'); await pg.click('text=+ New')
        r['source_added']= await pg.evaluate("S.sources.includes('Paper City')")
        # plan: Friday, check items, edit
        await pg.click('nav >> text=Plan'); await pg.click('.daychips .chip >> nth=5')
        await pg.click('.blk >> nth=0'); await pg.click('.blk >> nth=1')
        r['friday_checkable']= await pg.evaluate("(S.checks[addDays(weekStart(todayKey()),5)]||[]).length===2")
        await pg.click('text=Edit'); 
        r['friday_edit_rows']= await pg.locator('.planrow').count()>5
        await pg.fill('.planrow input >> nth=1','Gym'); await pg.press('.planrow input >> nth=1','Tab')
        await pg.click('text=Done')
        r['friday_still_there']= await pg.locator('.blk').count()>5 and 'Gym' in await pg.inner_text('#app')
        await pg.click('.daychips .chip >> nth=4'); r['thursday_ok']= await pg.locator('.blk').count()>5
        await pg.click('.daychips .chip >> nth=5'); r['friday_checks_persist']= await pg.locator('.blk.done').count()==2
        # setup: tax toggle & state
        await pg.click('nav >> text=Setup')
        r['setup_has_monthly']= 'PER MONTH' in (await pg.inner_text('#app')).upper()
        await pg.click('text=Set aside for taxes'); await pg.select_option('select >> nth=0','CT') if False else None
        await pg.evaluate("setState('CT')")
        r['ct_17']= await pg.evaluate("S.taxPct===17")
        r['tax_est_text']= 'About 17%' in await pg.inner_text('#app')
        await pg.evaluate("setState('TX')"); r['tx_12']= await pg.evaluate("S.taxPct===12")
        await pg.click('text=No taxes'); r['tax_off']= await pg.evaluate("S.taxPct===0")
        # daily mode switch
        await pg.click('text=Day to day'); r['daily_targets_back']= await pg.evaluate("S.mode==='daily' && S.dayTargets[1]===100")
        # gig daily flow
        await pg.evaluate("localStorage.clear();S=structuredClone(DEFAULTS);tab='setup';render();applyTpl('gig');S.setupDone=true;save();tab='today';render()")
        await pg.fill('#inAmt','200'); await pg.click('.btn:has-text("Add")')
        g=await pg.evaluate("(()=>{const d=computeAll().byDay[todayKey()];return Object.fromEntries(S.piles.map(p=>[p.name,Math.round(d.alloc[p.id]*100)/100]))})()")
        r['gig_daily_split']=g
        r['gig_spending_gets_leftover']= g['Spending money']>100
        # week tab named Totals, month works
        r['nav_totals']= 'TOTALS' in (await pg.inner_text('nav')).upper()
        await pg.screenshot(path='/tmp/g.png')
        await pg.evaluate("tab='setup';render();scrollTo(0,0)"); await pg.wait_for_timeout(100); await pg.screenshot(path='/tmp/setup6.png')
        # Dec 11 fixes: bad-date edit keeps debt, goal undo, plan delete keeps checks, old backup restore
        r['bad_date_edit_keeps_debt']= await pg.evaluate("""(()=>{ S.debt={name:'Harry',owed:500}; tab='today'; render();
          document.getElementById('outAmt').value='100'; document.getElementById('outDebt').checked=true; addOut();
          const id=S.out[S.out.length-1].id; editing={kind:'out',id}; tab='history'; render();
          document.getElementById('edAmt').value='150'; document.getElementById('edDate').value='2099-01-01'; saveEdit();
          const ok=S.debt.owed===400; editing=null; tab='today'; render(); return ok; })()""")
        r['goal_undo']= await pg.evaluate("""(()=>{ if(!S.goals.length) S.goals.push({id:'gx',name:'Test',target:100,saved:0}); tab='today'; render();
          const g=S.goals[0], before=g.saved; document.getElementById('g_'+g.id).value='50'; putGoal(g.id);
          undoGoal(S.goalLog[S.goalLog.length-1].id); return S.goals[0].saved===before; })()""")
        r['plan_delete_keeps_checks']= await pg.evaluate("""(()=>{ tab='plan'; planDow=parseKey(todayKey()).getDay(); render();
          const k=todayKey(); S.checks[k]=[1,3]; planDel(planDow,0); return JSON.stringify(S.checks[k].slice().sort())==='[0,2]'; })()""")
        r['edit_switch_fresh_values']= await pg.evaluate("""(()=>{ tab='today'; render(); document.getElementById('inAmt').value='100'; addIncome(); document.getElementById('inAmt').value='40'; addIncome();
          const n=S.income.length; tab='history'; editing={kind:'income',id:S.income[n-2].id}; render(); const a=document.getElementById('edAmt').value;
          editing={kind:'income',id:S.income[n-1].id}; render(); const b=document.getElementById('edAmt').value; editing=null; tab='today'; render(); return a==='100'&&b==='40'; })()""")
        r['old_backup_restore_picked']= await pg.evaluate("""(()=>{ const keep=JSON.stringify(S); const d={v:1,setupDone:true,piles:[{id:'p1',name:'Rent',daily:30},{id:'yours',name:'Yours',daily:0}],dayTargets:[100,100,100,100,100,100,0],income:[],out:[],off:[]};
          S=Object.assign(structuredClone(DEFAULTS),d); S.v=d.v||1; migrate(); const ok=S.picked===true&&S.v===3&&S.piles[0].monthly===912;
          S=JSON.parse(keep); save(); render(); return ok; })()""")
        # Dec 11 second pass: unreadable data is kept, tappable chips work for keyboards/screen readers, restore cleans a backup
        r['broken_storage_kept']= await pg.evaluate("""(()=>{ const keep=localStorage.getItem(KEY); localStorage.removeItem(KEY+'_broken'); localStorage.setItem(KEY,'{"piles":[bad');
          load(); const ok=localStorage.getItem(KEY+'_broken')==='{"piles":[bad'; localStorage.setItem(KEY,keep); localStorage.removeItem(KEY+'_broken'); return ok; })()""")
        r['chips_are_buttons']= await pg.evaluate("""(()=>{ tab='today'; render(); const c=document.querySelector('.schip');
          return c.getAttribute('role')==='button' && c.tabIndex===0 && !!document.getElementById('inAmt').getAttribute('aria-label') && document.getElementById('toast').getAttribute('aria-live')==='polite'; })()""")
        r['restore_cleans_backup']= await pg.evaluate("""new Promise(done=>{ const keep=JSON.stringify(S);
          const d={v:3,setupDone:true,picked:true,piles:[{id:"p1');x('",name:'Rent',monthly:'900'},{id:'yours',name:'Spending money',monthly:0}],
            income:[{id:'a',date:todayKey(),amount:'100',source:'X'},{id:'b',date:'nope',amount:5}],out:[],taxPct:'<b>',plan:{1:[['7:00','Gym'],'junk']}};
          const inp={files:[new File([JSON.stringify(d)],'b.json')],value:'x'}; importData(inp);
          setTimeout(()=>{ const ok=S.piles[0].id==='p1x'&&S.piles[0].monthly===900&&S.income.length===1&&S.income[0].amount===100&&S.taxPct===0&&S.plan[1].length===1&&inp.value==='';
            S=JSON.parse(keep); save(); render(); done(ok); },300); })""")
        r['share_card_week_stats']= await pg.evaluate("""(()=>{ const keep=JSON.stringify(S);
          S.income=[{id:'s1',date:todayKey(),amount:120,source:'X'}]; S.out=[]; S.off=[]; const st=weekStats();
          const ok=st.days===1&&st.earned===120&&st.streak===1&&st.pct>=0&&st.pct<=100&&st.nBadges===7;
          S=JSON.parse(keep); save(); render(); return ok; })()""")
        r['share_card_png_amounts_off']= await pg.evaluate("""(async()=>{ tab='week'; render();
          const sw=document.getElementById('shAmt'); if(!sw||sw.checked) return false;
          await makeCard(); const ok=!!cardBlob&&cardBlob.type==='image/png'&&cardBlob.size>5000&&!!document.querySelector('#cardBox img')&&!!document.querySelector('[onclick="shareCardNow()"]');
          const said=[]; const c=document.createElement('canvas'); const ctx=c.getContext('2d'); const f=ctx.fillText; CanvasRenderingContext2D.prototype.fillText=function(t,...a){ said.push(String(t)); return f.call(this,t,...a); };
          drawCard(document.createElement('canvas'),weekStats()); CanvasRenderingContext2D.prototype.fillText=f;
          return ok&&said.length>5&&!said.some(t=>t.includes('$')); })()""")
        r['share_card_switch_keeps_page']= await pg.evaluate("""(()=>{ const sw=document.getElementById('shAmt'); sw.checked=true; sw.dispatchEvent(new Event('change'));
          const ok=document.getElementById('shAmt')===sw&&shareAmts===true&&cardBlob===null&&!document.querySelector('#cardBox img');
          sw.checked=false; sw.dispatchEvent(new Event('change')); return ok&&shareAmts===false; })()""")
        r['share_card_both_languages']= await pg.evaluate("['shareCardT','showAmts','makeCard','shareCardB','cardWeek','cardStreak','cardStreak1','cardStart','cardLevel','cardDays','cardBills','cardBillsM','cardBadges','cardOf','cardEarned','cardFoot','cardFail','cardAlt'].every(k=>T.en[k]&&T.es[k])")
        r['share_card_switch_easy_to_tap']= await pg.evaluate("(()=>{ tab='week'; render(); const l=document.getElementById('shAmt').closest('label'); return parseInt(l.style.minHeight)>=44; })()")
        r['install_tip_both_languages']= await pg.evaluate("T.en.installTxt.includes('own copy') && T.es.installTxt.includes('propia copia')")
        await pg.evaluate("setLang('es');tab='today';render()")
        for t in ['plan','week','history','setup']: await pg.evaluate(f"tab='{t}';render()")
        r['errors']=errs
        print(json.dumps(r,indent=1)); await b.close()
        bad=[k for k,v in r.items() if v is False]
        print('FAILED:',bad) if bad or errs else print('ALL PASS')
        sys.exit(1 if bad or errs else 0)
asyncio.run(main())

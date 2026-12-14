// 驗證：110 年 228 則逐字比對預期文字；其他年度 A 與 11/30 基準逐卡相同
const fs=require('fs'),vm=require('vm');
const A_DIR='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/exam-en/';
const ctx={window:{}};vm.createContext(ctx);for(const f of ['data.js','explain.js','detail.js'])vm.runInContext(fs.readFileSync(A_DIR+f,'utf8'),ctx);
const W=ctx.window;const changedQ=new Set();
const st=JSON.parse(fs.readFileSync('/tmp/claude-0/s/760847939579/scratchpad/rec/r110a.json'));
for(const r of st){const m=r[1].match(/(?:explain|detail)[^0-9]*(\d+)/);if(m)changedQ.add(+m[1]);if(/passage\/(\d+)|passage\/53/.test(r[1]))changedQ.add('tr')}
const wl=(y,n)=>(y>=111&&y<=115&&n>=35&&n<=46)||(y===115&&n>=11&&n<=34)||(y===110&&n>=16&&n<=56);
const report={};
for(const vp of ['desktop','phone']){
  const A=JSON.parse(fs.readFileSync(`accout/A-${vp}.json`)),B=JSON.parse(fs.readFileSync(`accout/B-${vp}.json`));
  let ok110=0,bad110=[],visible={},sameOther=0,diffOther=[],diff110=[];
  for(const k in A.res){const [y,rest]=k.split('-');const n=+rest.slice(0,-1),o=rest.slice(-1);const a=A.res[k],b=B.res[k];
    const vis=a.mine.length>0;visible[y]=(visible[y]||0)+(vis?1:0);
    if(a.mine.length>1)(y==='110'?bad110:diffOther).push(k+' 多於一行你選擇');
    if(y==='110'){
      const d=W.DETAIL['110'].q[n],x=W.EXPLAIN['110'][n];let exp='';
      if(d){const t=(d.traps||[]).find(t=>t.opt===o);exp=t?t.say:'';if(!exp&&wl(110,n)&&x&&x.opts)exp=x.opts[o]||''}else exp=x&&x.opts&&x.opts[o]||'';
      const want=`你選擇 (${o}):${exp}`;
      if(exp&&a.mine.length===1&&a.mine[0].replace(/\s+/g,' ')===want.replace(/\s+/g,' '))ok110++;else bad110.push(k+' | got '+JSON.stringify(a.mine).slice(0,80)+' | want '+want.slice(0,60));
      if(a.cardSha!==b.cardSha||JSON.stringify(a.mine)!==JSON.stringify(b.mine))diff110.push(n);
    }else{
      if(a.cardSha===b.cardSha&&JSON.stringify(a.mine)===JSON.stringify(b.mine))sameOther++;else diffOther.push(k);
    }}
  const unexpected110=[...new Set(diff110)].filter(n=>!changedQ.has(n)&&!(n>=16&&n<=56));
  report[vp]={'110逐字吻合':ok110+'/228','110不符':bad110,'各年可見':visible,'其他年度與基準相同卡片':sameOther,'其他年度差異':diffOther.length,diffSample:diffOther.slice(0,5),'110有變動的題號':[...new Set(diff110)].sort((a,b)=>a-b),'110非預期變動':unexpected110,errorsA:A.meta.errors.length,errorsB:B.meta.errors.length,hscrollA:A.meta.hscroll.length};
}
console.log(JSON.stringify(report,null,1));

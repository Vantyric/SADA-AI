export async function renderDashboard(panel,ar){
  const t=(a,b)=>ar?a:b
  const add=(parent,name,txt,cls='')=>{
    const element=document.createElement(name)
    element.textContent=txt
    element.className=cls
    parent.append(element)
    return element
  }
  const res=await fetch('/api/v2/results',{cache:'no-store'})
  if(!res.ok) throw Error()
  const data=await res.json()
  const pct=n=>n==null?'—':(100*n).toFixed(2)+'%'
  const intro=data['asr-balanced']||data['asr-legacy']
  add(panel,'p',t('بيانات تطوير اصطناعية. لم تُقَس دقة الكلام العراقي الطبيعي أو الإشارات.','Synthetic development data. Natural Iraqi speech and signs remain unmeasured.'),'lead')
  function section(title){
    const box=add(panel,'section','','card panel detail')
    add(box,'h2',title)
    return box
  }
  function grid(parent,headers,rows){
    const container=add(parent,'div','','viewport')
    container.tabIndex=0
    const table=add(container,'table','')
    for(const [i,values] of [headers,...rows].entries()){
      const tr=add(table,'tr','')
      for(const val of values){
        const cell=add(tr,i?'td':'th',val)
        cell.dir='auto'
        if(!i)cell.scope='col'
      }
    }
  }
  if(intro){
    const box=section(t('التفريغ الصوتي','Speech recognition'))
    add(box,'p',intro.date+'   /   v'+intro.version+'   /   '+intro.n+t(' مقطعًا لكل إعداد. احتُسبت الأزمنة بالمللي ثانية بعد التهيئة.',' clips per profile. Warm inference in milliseconds.'))
    grid(box,[t('الإعداد','Profile'),'WER','CER','Raw WER','Norm WER','P50','P95','RTF','MiB','CPU¹',t('المعنى²','Intent²')],Object.keys(data).filter(x=>x.startsWith('asr-')).map(x=>{
      const d=data[x]
      return [d.model+' / '+d.profile,pct(d.scores.legacy.wer),pct(d.scores.legacy.cer),pct(d.scores.raw.wer),pct(d.scores.normalized.wer),d.p50,d.p95,d.rtf,d.peak_mib,d.mean_cpu_cores,d.intent.join('/')]
    }))
    add(box,'p',t('¹ متوسط أنوية المعالج المستخدمة. ² تطابق قاعدة العبارة الأصلية. القياسان الأولان بطريقة الإصدار السابق. الأقل أفضل لمعدلات الخطأ.','¹ Average CPU cores. ² Reference intent matches. First two error rates use legacy scoring. Lower is better.'))
    if(data.transfer){
      add(box,'h3',t('اختبار منفصل بعبارات أطول','Separate longer prompts'))
      grid(box,[t('الإعداد','Profile'),'WER',t('النفي','Negation'),t('الأعداد','Numbers'),t('الأسماء','Names')],Object.entries(data.transfer).map(([k,v])=>[k,pct(v.legacy.wer),v.negation.join('/'),v.word_numbers.join('/'),v.entity_substring.join('/')]))
    }
  }
  for(const [d,label] of [[data.language,t('تطوير اللهجة','Text development')],[data["language-final"],t("بعد إصلاح حالة معروفة على نفس البيانات","After fixing a known regression on the same inputs")],[data.frozen,t('عبارات إضافية بعد استبعاد التكرار','Additional prompts after deduplication')]]){
    if(!d) continue
    const box=section(label)
    add(box,'p',String(d.rows||d.evaluated)+t(' حالة اصطناعية. تقيس المصفوفة قرار الإجابة أو الامتناع.',' synthetic cases. Confusion counts measure the decision to answer.'))
    grid(box,[t('الطريقة','Method'),t('المطابقة','Match'),'Precision','Recall','Macro F1','TP / FP / TN / FN'],Object.entries(d.systems).map(([name,v])=>[name,v.exact+'/'+v.answerable,pct(v.emit_precision),pct(v.emit_recall),v.decision_macro_f1,Object.values(v.decision_matrix).join(' / ')]))
  }
  const box=section(t('نطاق التحقق','Validation scope'))
  if(data.sound) add(box,'p',t('إنذارات خاطئة في محاكاة مخبرية ','False positives on artificial sounds ')+data.sound.false+'/'+data.sound.negative_windows+t('، وفشل الكشف أو التصنيف في ',' · Missed or mistaken ')+data.sound.missed_or_wrong+'/'+data.sound.positive_proxies)
  if(data.quality) add(box,'p',ar?data.quality.ar:data.quality.en)
  add(box,'p',t('لم يُقَس استخدام المعالج الرسومي أو رفض الإشارات المجهولة لدى أشخاص حقيقيين.','GPU utilization and unknown sign rejection with real signers are unmeasured.'))
}

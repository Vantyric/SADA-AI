const labels={local:['محلي دون إنترنت','Local AI'],openai:['OpenAI','OpenAI'],
  gemini:['Google Gemini','Google Gemini'],hybrid:['هجين تلقائي','Hybrid Auto']}
const name=provider=>labels[provider]?.[1]||provider
const newSession=()=>crypto.randomUUID().replaceAll('-','')
let session=newSession(), current='local', state=null
let loading=null, generation=0

export function clearCloudSession(){
  session=newSession()
  current='local'
  state=null
  loading=null
  generation++
}
export const cloudReady=()=>current!=='local' && !!state?.enabled && choices().length>0
export const currentMode=()=>current
const chosen=()=>current==='hybrid'?['openai','gemini']:[current]
const choices=()=>chosen().filter(p=>state?.providers?.[p]?.configured)
const header=()=>({'X-Sada-Session':session})
const dollars=value=>'$'+((value||0)/1_000_000).toFixed(4)

export async function refreshEngines(){
  if(loading) return loading
  const version=++generation
  loading=(async()=>{
    try {
      const result=await fetch('/api/v3/engines',{cache:'no-store',headers:header(),signal:AbortSignal.timeout(4500)})
      if(!result.ok) throw Error('status')
      const data=await result.json()
      if(version===generation) state=data
    } catch {
      if(version===generation) state=null
    } finally {
      if(version===generation) loading=null
    }
    return state
  })()
  return loading
}

const el=(tag,text,id)=>{
  const n=document.createElement(tag)
  if(text) n.textContent=text
  if(id) n.id=id
  return n
}

const reasons={
  disabled:['الاتصال السحابي معطّل','Cloud disabled'],
  consent_required:['يلزم إذن لهذه العملية','Consent needed for this operation'],
  unconfigured:['المفتاح غير معدّ','Key not configured'],
  credentials:['تعذّر تفويض هذا المفتاح','Credential rejected'],
  billing_required:['الفوترة أو الرصيد غير متاح','Billing or credit balance unavailable'],
  quota_or_billing:['الحصة أو الفوترة تحتاج مراجعة','Quota or billing needs review'],
  spend_limit:['بلغ الحساب حد الإنفاق','Provider spending limit reached'],
  endpoint_permission:['المفتاح لا يملك صلاحية هذه الوظيفة','Key lacks permission for this operation'],
  upstream_validation:['رفض المزود إعداد الطلب','Provider rejected the request configuration'],
  cooldown:['المزود أوقف الاستقبال مؤقتًا · استُخدم المسار المحلي','Provider cooldown · local fallback used'],
  model_unavailable:['النموذج غير متاح للحساب','Model unavailable'],
  unavailable:['تعذّر الاتصال بالمزود','Provider unavailable'],
  timeout:['انتهت مهلة الخدمة','Provider timed out'],
  rate_limited:['وصل المزود إلى حد الطلبات','Provider rate limit reached'],
  limit:['بلغ حد الإنفاق أو الطلبات','Spending or request limit reached'],
  ledger_unavailable:['تعذّر التحقق من حد الإنفاق','Could not verify spending limit'],
  local_preferred:['اختار صدى المسار المحلي','SADA chose local processing'],
  fallback:['استُخدم البديل المحلي','Local fallback used'],
  zero_cost:['وضع التكلفة الصفرية','Zero Cost Mode'],
  local_review:['الاقتراح بحاجة إلى مراجعة','Proposal held for review'],
  speech_changed:['تغيّر النص أثناء توليد الصوت','Generated speech differed from the input'],
  bad_response:['تعذّر قبول نتيجة المزود','Provider result could not be accepted'],
  gemini_nonpersonal_required:['مواد Gemini المجانية يجب أن تخلو من المعلومات الشخصية','Gemini free-tier input must be non-personal'],
  sensitive:['احتُفظ بالبيانات محلياً','Data kept local'],
  invalid_settings:['إعدادات الخادم غير صالحة','Invalid server configuration'],
  unsafe_file_permissions:['صلاحيات ملف المفاتيح غير آمنة','Unsafe key-file permissions'],
  model_without_pricing:['الإعداد يحدد نموذجاً دون تسعير مدعوم','Model lacks a supported price']
}

export function routeLabel(route,t){
  if(!route) return ''
  const selected=route.selected==='local'?t('صدى المحلي','Local SADA'):name(route.selected)
  const failure=route.attempts?.find(a=>a.status!=='ok')
  const reason=reasons[failure?.status||route.reason]
  return selected+(reason?' · '+t(...reason):'')
}

export async function consentHeaders(action,t,signal){
  if(current==='local' || signal?.aborted) return {}
  if(!cloudReady()) await refreshEngines()
  const available=choices()
  if(!cloudReady() || signal?.aborted) return {'X-Sada-Mode':current}
  const mode=current
  const dialog=el('dialog','','cloudConsent')
  const title=el('h2',t('إذن الإرسال لهذه العملية','Allow transfer for this operation?'),'cloudTitle')
  const data=action==='asr'?t('المقطع الصوتي الكامل','the complete audio clip'):
    action==='tts'?t('النص المؤكّد للنطق','the confirmed text for speech'):
    t('العبارة والسياق الذي أضفته','the phrase and any context you entered')
  const destinations=available.map(name).join(' / ')
  const body=el('p',t(
    'يمكن إرسال '+data+' إلى '+destinations+'. السياق الآخر والمحادثة الكاملة يبقيان على جهازك. قد يتقاضى المزود رسوماً ويعالج البيانات وفق شروطه.',
    'This may send '+data+' to '+destinations+'. The rest of the conversation stays on the device. The provider may charge and process data under its terms.'
  ),'cloudDetail')
  dialog.setAttribute('aria-labelledby',title.id)
  dialog.setAttribute('aria-describedby',body.id)
  dialog.append(title,body)
  const nonpersonal=el('input','','geminiNonpersonal')
  nonpersonal.type='checkbox'
  const restricted=available.includes('gemini') && !state.gemini_paid_project
  if(restricted){
    const label=el('label',t('أؤكد أن ما سيرسل إلى Gemini مادة غير شخصية أو حساسة أو سرية.',
      'I confirm the input sent to Gemini contains no personal, sensitive or confidential material.'))
    label.prepend(nonpersonal)
    dialog.append(label)
  }
  const compare=el('input','','compareCloud')
  compare.type='checkbox'
  if(available.length===2 && mode==='hybrid' && action!=='tts'){
    const label=el('label',t('أسمح بإرسال نسخة إلى المزود الآخر عند وجود التباس','Allow a second provider only if the first result is uncertain'))
    label.prepend(compare)
    dialog.append(label)
  }
  const controls=el('div')
  controls.className='row'
  const stay=el('button',t('ابقَ محلياً','Keep local'),'cloudStay')
  stay.autofocus=true
  const send=el('button',t('أوافق لهذه العملية','Allow once'),'cloudAllow')
  const destinationsAllowed=()=>available.filter(p=>p!=='gemini' || !restricted || nonpersonal.checked)
  nonpersonal.onchange=()=>{
    send.disabled=!destinationsAllowed().length
    compare.disabled=restricted && !nonpersonal.checked
    if(compare.disabled) compare.checked=false
  }
  nonpersonal.onchange()
  controls.append(stay,send)
  dialog.append(controls)
  document.body.append(dialog)
  return new Promise(resolve=>{
    let approved=false
    const abort=()=>dialog.close()
    stay.onclick=()=>dialog.close()
    send.onclick=()=>{approved=true;dialog.close()}
    dialog.onclose=()=>{
      dialog.remove()
      signal?.removeEventListener('abort',abort)
      resolve(approved && !signal?.aborted ? {
        ...header(),'X-Sada-Mode':mode,'X-Sada-Cloud':destinationsAllowed().join(','),
        'X-Sada-Gemini-Nonpersonal':nonpersonal.checked?'1':'0',
        'X-Sada-Compare':compare.checked?'1':'0'
      } : {})
    }
    dialog.showModal()
    if(signal?.aborted) abort()
    else signal?.addEventListener('abort',abort,{once:true})
  })
}

export async function cloudAudio(value,headers,signal){
  const response=await fetch('/api/v3/tts',{
    method:'POST',cache:'no-store',signal,headers:{...headers,'Content-Type':'application/json','X-Sada':'1'},
    body:JSON.stringify({text:value})
  })
  if(!response.ok || !response.headers.get('Content-Type')?.startsWith('audio/wav')) throw Error('audio')
  return response.blob()
}

export function renderEngines(panel,t){
  const intro=el('p',t('تبدأ كل جلسة في الوضع المحلي. موافقة السحابة تخص عملية واحدة.','Every session starts locally. Cloud consent covers a single operation.'))
  intro.className='lead'
  const form=el('section')
  form.className='card panel detail'
  const label=el('label',t('محرك صدى','SADA engine'))
  label.htmlFor='engineMode'
  const select=el('select','','engineMode')
  for(const [key,pair] of Object.entries(labels)) select.add(new Option(t(...pair),key))
  select.value=current
  select.onchange=()=>{current=select.value}
  const refresh=el('button',t('تحديث الحالة المحلية','Refresh local status'),'refreshEngines')
  const reset=el('button',t('جلسة استخدام جديدة','New usage session'),'resetEngineSession')
  reset.onclick=()=>{
    clearCloudSession()
    select.value='local'
    update()
  }
  const actions=el('div')
  actions.className='row'
  actions.append(refresh,reset)
  form.append(label,select,actions,el('p',t(
    'يختار الوضع الهجين المعالجة المحلية أولاً. تبقى أمثلة العرض واللقطات المؤقتة من الميكروفون محلية.',
    'Hybrid tries local processing first. Demo clips and microphone drafts stay local.'
  )))
  const status=el('section','','engineStats')
  status.className='card panel detail'
  status.setAttribute('aria-live','polite')
  panel.append(intro,form,status)
  async function update(){
    refresh.disabled=true
    status.replaceChildren(el('p',t('جارٍ الفحص…','Checking…')))
    const data=await refreshEngines()
    if(!panel.isConnected) return
    refresh.disabled=false
    status.replaceChildren(el('h2',t('حالة المحركات','Engine status')))
    if(data?.zero_cost){
      current='local'
      select.replaceChildren(new Option(t(...labels.local),'local',true,true))
      select.disabled=true
      reset.hidden=true
      intro.textContent=t('وضع التكلفة الصفرية يعمل دائماً في هذا الإصدار. لا يرسل صدى مواد إلى خدمات خارجية.',
         'Zero Cost Mode is enforced in this release. SADA sends no material to external providers.')
      status.append(el('p',t('النطق العربي المحلي','Local Arabic voice')+' · '+(data.local_voice?t('جاهز','Ready'):t('حسب صوت النظام المثبت','Depends on installed system voice'))))
      status.append(el('p',t('تكامل OpenAI وGemini محفوظ في المصدر ومعطّل في هذا الإصدار.',
        'OpenAI and Gemini integration is preserved in source and disabled for this release.')))
    }
    status.append(el('p',t('Whisper المحلي','Local Whisper')+' · '+(data?.local_ready?t('جاهز','Ready'):t('الصوت غير متاح','Audio unavailable'))))
    for(const p of data?.zero_cost?[]:['openai','gemini']){
      const a=data?.providers?.[p]
      const line=el('p',name(p)+' · '+(!a?.configured?t('المفتاح غير معدّ','Key not configured'):
        !data?.enabled?t('الإرسال معطّل','Cloud disabled'):
        !a.last?t('مُعدّ · لم يُختبر الاتصال','Configured · connection untested'):
        a.last.outcome==='ok'?t('نجح آخر طلب','Last request succeeded'):
        t('آخر طلب تعثّر','Last request failed')+' · '+(reasons[a.last.outcome]?t(...reasons[a.last.outcome]):'')))
      status.append(line)
      if(a) status.append(el('p',Object.values(a.models).filter((x,i,all)=>all.indexOf(x)===i).join(' / ')))
    }
    if(!data) status.append(el('p',t('تعذّر الوصول إلى الخادم المحلي.','The local server is offline.')))
    if(data?.issue && reasons[data.issue]) status.append(el('p',t(...reasons[data.issue])))
    if(data && !data.ledger_ok) status.append(el('p',t(...reasons.ledger_unavailable)))
    status.append(el('h2',t('الاستهلاك التقديري بالدولار','Estimated usage in USD')))
    for(const [key,title,limit,count] of [
      ['session',t('هذه المحادثة','This conversation'),'chat','chat_calls'],
      ['day',t('اليوم بتوقيت UTC','Today (UTC)'),'daily','daily_calls']
    ]){
      const usage=data?.usage?.[key]
      if(!usage) continue
      status.append(el('p',title+' · '+dollars(usage.estimated_micro_usd)+' / '+dollars(data.limits[limit])
        +' · '+usage.calls+' / '+data.limits[count]+' '+t('طلب','requests')))
      status.append(el('small',t('المحتسب للحد ','Counted toward cap ')+dollars(usage.reserved_micro_usd)))
    }
    status.append(el('p',t(
      'الأرقام تقديرية حسب أسعار المزود؛ راجع فاتورة الخدمة. لا يحفظ صدى النص أو الصوت في سجل الاستهلاك.',
      'Figures are estimates; check your provider invoice. The usage ledger contains no audio or text.'
    )))
    status.append(el('h2',t('مقارنة النماذج','Model comparison')))
    const comp=data?.comparison
    if(comp){
      for(const [model,row] of Object.entries(comp.models)){
        const rate=x=>x==null?'—':(100*x).toFixed(2)+'%'
        status.append(el('h3',model==='local'?t(...labels.local):model==='hybrid'?t(...labels.hybrid):name(model)))
        status.append(el('p','WER '+rate(row.wer)+' · CER '+rate(row.cer)+' · '+row.clips+' '+t('مقطع','clips')))
        status.append(el('p',t('تطابق المعنى المقيد ','Supported-meaning match ')+rate(row.semantic_accuracy)
          +' · '+t('الأعداد ','Numbers ')+rate(row.number_preservation)
          +' · '+t('النفي ','Negation ')+rate(row.negation_preservation)))
        status.append(el('p','P50 '+row.p50_ms+' ms · P95 '+row.p95_ms+' ms · '
          +t('الفشل ','Failures ')+rate(row.failure_rate)+' · '+dollars(row.cost_micro_usd)))
      }
      status.append(el('p',t('زمن وتكلفة الهجين من إعادة تطبيق التوجيه على الاستجابات المقاسة.','Hybrid timing and cost replay the measured responses under the routing policy.')))
    } else {
      status.append(el('p',t('خط الأساس المنشور 87.65% WER على 36 مقطعاً اصطناعياً. لم تُنفّذ المقارنة السحابية المأذونة بعد.','Published benchmark: 87.65% WER on 36 synthetic clips. The approved cloud comparison is pending.')))
    }
  }
  refresh.onclick=update
  update()
}

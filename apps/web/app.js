import {clearCloudSession, cloudAudio, cloudReady, consentHeaders, currentMode, refreshEngines, renderEngines, routeLabel} from './cloud.js'
import {chat,quick,append,needsCheck,review,wipeSession} from './communication.js'
import { icon, wave } from './icons.js'
import { capture, readWav, encode } from './audio.js'
import { renderVisual } from './visual.js'

const $ = id => document.getElementById(id)
const t = (ar,en) => arabic ? ar : en
const click = (id,fn) => $(id).onclick = fn
const set = (id,text) => { $(id).textContent = text }
const button = (id,shape,label,cls='') => `<button type="button" id="${id}" title="${label}" aria-label="${label}" class="symbol ${cls}">${icon(shape)}</button>`
const el = (name,str,cls='') => {
  const node=document.createElement(name)
  node.textContent=str
  node.className=cls
  return node
}
let arabic=true, page='visual', dark=false, zoom=100
let draft='', analysis=null, samples=[], health=null, busy=null
let utterance=null, announcement, timing=null, voiceRequest=null, cloudPlayback=null
let releaseVisual=null, releaseSound=null, healthVersion=0, context='', syntheticDraft=false
const offline=()=>health?.offline===true
const pages = () => ({
  visual:['hand',t('المترجم المرئي','Visual translator')],
  home:['home',t('الرئيسية','Home')],
  speech:['sound',t('الترجمة الصوتية','Speech translation')],
  chat:['chat',t('المحادثة','Conversation')],
  quick:['grid',t('تواصل سريع','Quick phrases')],
  dictionary:['book',t('قاموس اللهجة','Dialect dictionary')],
  signs:['hand',t('تعلم لغة الإشارة','Sign language learning')],
  avatar:['access',t('مختبر الشخصية','Avatar lab')],
  sound:['bell',t('تنبيهات الأصوات','Sound awareness')],
  dashboard:['chart',t('نتائج التجارب','Benchmarks')],
  engines:['monitor',t('محركات الذكاء الاصطناعي','AI Engines')],
  diagnostics:['monitor',t('فحص النظام','Diagnostics')],
  access:['access',t('إعدادات الوصول','Accessibility')],
  privacy:['protect',t('الخصوصية','Privacy')],
  research:['info',t('عن المشروع','About SADA')]
})

// Keep the original diagnostic if a newer server sends an unknown message.
const englishMessages=new Map([
  ['أدخل عبارة واضحة لمراجعة معناها.','Enter a complete phrase to check its meaning.'],
  ['راجِع ترتيب النص واكتب عبارة واحدة في كل مرة.','Check text direction and enter one phrase at a time.'],
  ['قد تكون العبارة سؤالاً أو خبراً. وضّح المقصود قبل المتابعة.','This could be a question or a statement. Please clarify.'],
  ['تحقّق من الوقت أو التاريخ المكتوب.','Check the time or date.'],
  ['لم نتمكن من تأكيد حفظ المعنى. راجع النص الأصلي.','Meaning preservation could not be verified. Check the original.'],
  ['الجملة تتضمن نفياً أو نهياً. راجع النص الأصلي قبل اعتماده.','Negation or prohibition detected. Review the original before confirming.'],
  ['تحتوي العبارة أرقاماً لم نتحقق من سياقها. تأكّد منها.','The context of the numbers could not be verified. Check them first.'],
  ['المعنى يعتمد على السياق. أضف تفاصيل أو صحّح العبارة.','Meaning depends on context. Add detail or edit the phrase.'],
  ['هذه العبارة خارج القاموس الحالي. احتفظنا بالنص كما هو.','No dictionary match. The original text has been preserved.'],
  ['شغّل make setup لتوليد عينة الاختبار.','Run make setup to generate the test audio.'],
  ['أدخل عبارة من ١ إلى ٤٠٠ محرف.','Enter between 1 and 400 characters.'],
  ['المحرك مشغول حالياً. أعد المحاولة.','The model is busy. Try again.'],
  ['تعذّر تشغيل المحرك المحلي. استخدم الكتابة أو تحقّق من ملفات النموذج.','Cannot run local inference. Try typing or check model files.'],
  ['لم نحصل على عبارة واضحة. حاول مرة ثانية أو اكتب النص.','No clear phrase detected. Retry or enter the text manually.'],
  ['مدة الصوت بين ربع ثانية و٣٠ ثانية.','Audio must be between 0.25 and 30 seconds.'],
  ['الصوت خافت أو صامت. أعد المحاولة.','The sound was too quiet. Try again.']
])
const message=text=>arabic ? text : (englishMessages.get(text)||text)

function notify(text) {
  clearTimeout(announcement)
  set('notice',text)
  announcement = setTimeout(()=>set('notice',''), 6500)
}

async function api(path,body,signal,final=false,routing={}) {
  const options = body === undefined ? {} : {method:'POST',body,headers:{
    'Content-Type': body instanceof ArrayBuffer ? 'audio/wav' : 'application/json',
    'X-Sada':'1', 'X-Sada-Review': final?'1':'0', ...routing
  }}
  const controller = new AbortController()
  const abort=()=>controller.abort()
  if(signal?.aborted) throw Error('aborted')
  signal?.addEventListener('abort',abort,{once:true})
  const clock = setTimeout(abort,path==='health'?4000:90000)
  try {
    const response=await fetch('/api/'+path,{...options,cache:'no-store',signal:controller.signal})
    if(path.startsWith('sample.wav') && response.ok) return readWav(await response.blob())
    const result=await response.json()
    if(!response.ok) {
      const error=Error('server')
      if(typeof result.detail==='string') error.reason=message(result.detail)
      throw error
    }
    return result
  } finally {
    signal?.removeEventListener('abort',abort)
    clearTimeout(clock)
  }
}

async function checkHealth() {
  const version=++healthVersion
  let result
  try {result=await api('health')} catch {result={ready:false,offline:true}}
  if(version!==healthVersion) return
  health=result
  if(!offline() && currentMode()!=='local') {
    refreshEngines().then(()=>{if(page==='speech' && !busy) enable()})
  }
  $('local').classList.toggle('offline',!health.ready)
  set('localLabel',offline()?t('دون خادم','Server offline'):health.ready?t('النموذج جاهز محليًا','Local model ready'):t('الصوت غير متاح','Speech unavailable'))
  $('local').title=health.model||''
  if(page==='speech' && !busy) enable()
  if(page==='diagnostics') diagnostics()
  if($('probe')) $('probe').disabled=!health.ready
  if(!offline() && !samples.length) loadExamples()
}
async function loadExamples() {
  try { samples=await api('examples') }
  catch { return }
  if(page==='speech') drawExamples()
  if(page==='dictionary') drawDictionary()
}
window.addEventListener('online',checkHealth)
window.addEventListener('offline',checkHealth)
window.addEventListener('focus',()=>{if(offline()) checkHealth()})

function shell() {
  document.documentElement.lang=arabic?'ar':'en'
  document.documentElement.dir=arabic?'rtl':'ltr'
  const nav = Object.entries(pages()).map(([key,[shape,name]])=>
    (key==='dashboard'?'<hr>':'')+`<button data-page="${key}" id="${key}">${icon(shape)}${name}</button>`).join('')
  $('app').innerHTML=`
    <a class="skip" href="#title">${t('انتقل للمحتوى','Skip to content')}</a>
    <aside id="rail">
      <div class="brand"><img src="/mark.svg" width="47" height="47" alt=""><div><b>صدى</b><small dir="ltr">SADA AI</small></div>
      ${button('closeMenu','close',t('إغلاق','Close'),'mobile')}</div>
      <nav id="nav" aria-label="${t('التنقّل','Navigation')}">${nav}</nav>
      <footer>${icon('lock',19)}<div><strong>${t('التواصل حق للجميع','Communication for all')}</strong>
      <span>${t('معالجة محلية دون رسوم API','Local inference without API fees')}</span></div></footer>
    </aside>
    <div id="shade" hidden></div>
    <main id="main">
      <header>
        ${button('menu','menu',t('القائمة','Menu'),'mobile')}
        <div id="local" role="status">${icon('monitor',18)}<span id="localLabel">${t('فحص النموذج…','Checking model…')}</span></div>
        <div class="tools">
        ${button('theme',dark?'sun':'moon',dark?t('المظهر الفاتح','Light theme'):t('المظهر الداكن','Dark theme'))}
        <button id="language" lang="${arabic?'en':'ar'}">${icon('globe',18)}${t('English','العربية')}</button>
        </div>
      </header>
      <div class="wrap">
        <h1 id="title" tabindex="-1"></h1>
        <div id="view"></div>
      </div>
    </main>
    <div role="alert" id="notice"></div>`
  document.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>navigate(b.dataset.page))
  click('theme',()=>{
    dark=!dark
    document.documentElement.classList.toggle('dark',dark)
    const label=dark?t('المظهر الفاتح','Light theme'):t('المظهر الداكن','Dark theme')
    $('theme').title=label
    $('theme').setAttribute('aria-label',label)
    $('theme').innerHTML=icon(dark?'sun':'moon')
  })
  $('menu').setAttribute('aria-controls','rail')
  $('menu').setAttribute('aria-expanded','false')
  click('menu',()=>menu(true))
  click('closeMenu',()=>menu(false))
  click('shade',()=>menu(false))
  click('language',()=>{stopSound(); clearVisual(); arabic=!arabic; shell(); $('language').focus()})
  navigate(page,false)
  checkHealth()
}

function menu(open) {
  $('menu').setAttribute('aria-expanded',String(open))
  $('rail').classList.toggle('open',open)
  $('main').inert=open
  $('shade').hidden=!open
  if(open) $('closeMenu').focus()
  else $('menu').focus()
}
document.addEventListener('keydown',event=>{
  if(event.key==='Escape' && !$('shade').hidden) menu(false)
})
matchMedia('(max-width: 900px)').addEventListener('change',()=>menu(false))

function clearVisual() {
  releaseVisual?.()
  releaseVisual=null
}

function navigate(next,focus=true) {
  if(busy) return
  if(!$('shade').hidden) menu(false)
  stopSound()
  stopVoice()
  clearVisual()
  page=next
  for(const b of document.querySelectorAll('[data-page]')) {
    if(b.dataset.page===next) b.setAttribute('aria-current','page')
    else b.removeAttribute('aria-current')
  }
  set('title',pages()[next][1])
  document.title=pages()[next][1]+' · SADA AI'
  set('notice','')
  if(next==='visual') releaseVisual=renderVisual($('view'),{t,api,read,stopVoice,navigate})
  else if(next==='avatar') openAvatar()
  else if(next==='speech') speech()
  else if(next==='dictionary') dictionary()
  else if(next==='chat') chat({t,navigate,read})
  else if(next==='quick') quick({t,navigate})
  else if(next==='home') home()
  else if(next==='diagnostics') diagnostics()
  else if(next==='engines') {
    $('view').replaceChildren()
    renderEngines($('view'),t)
  }
  else if(next==='dashboard'||next==='sound') loadPanel(next)
  else info()
  if(focus) { $('title').focus(); window.scrollTo(0,0) }
}

function openAvatar() {
  const target=$('view')
  target.replaceChildren(el('p',t('جارٍ فتح المختبر…','Opening lab…')))
  import('./avatar.js').then(({renderAvatar})=>{
    if(page==='avatar' && target=== $('view')) releaseVisual=renderAvatar(target,t)
  }).catch(()=>{
    if(page==='avatar' && target=== $('view')) target.replaceChildren(el('p',t('تعذّر تشغيل مختبر الشخصية.','Avatar lab is unavailable.')))
  })
}

const waveMarkup=wave()
function speech() {
  $('view').innerHTML=`
    <p class="lead">${t('تحدّث باللهجة العراقية أو اكتب عبارتك لعرض معناها بالعربية المبسّطة.','Speak or type in Iraqi Arabic to see the meaning in simpler Arabic.')}</p>
    <section class="recorder" aria-label="${t('تسجيل الصوت','Audio recorder')}">
      ${waveMarkup}
      <div class="recTop">
        <span class="dialect">${icon('sound',19)}${t('اللهجة العراقية','Iraqi Arabic')}</span>
        <button id="import">${icon('upload',18)}${t('رفع ملف صوتي','Import WAV')}</button>
        <input id="upload" type="file" accept=".wav,audio/wav" hidden aria-label="WAV">
      </div>
      <button id="record" aria-labelledby="recText">${icon('mic',40)}</button>
      <strong id="recText" role="status"></strong>
      <div id="recSub"></div>
      <button id="cancel" hidden>${t('إلغاء','Cancel')}</button>
    </section>
    <div id="unavailable" class="note" hidden>
      <span id="modelHint">${t('تشغيل الصوت يحتاج إلى النموذج المحلي. يمكنك تجربة النص الآن أو تشغيل make setup من مجلد المشروع.','Speech requires the local model. Try typing or run make setup in the project folder.')}</span>
      <button id="offlineChat" class="secondary">${t('محادثة مكتوبة','Type a message')}</button>
      <button id="retry">${t('تحقّق مجددًا','Check again')}</button>
    </div>
    <div id="alternate" class="note" hidden role="status">
      <span>${t('اقتراح تجريبي قد يخطئ. انسخه للتحرير إذا وافق قصدك.','Experimental alternative. Select only if intended, then edit.')}</span>
      <button class="secondary" lang="ar" dir="rtl" id="candidate"></button>
    </div>
    <section class="editor card">
      <div class="pane">
        <div class="row"><h2><label for="phrase">${icon('edit')}${t('النص العراقي','Iraqi Arabic')}</label></h2>
        ${button('clear','trash',t('مسح النص','Clear text'))}</div>
        <textarea dir="rtl" lang="ar" id="phrase" rows="3" maxlength="400" spellcheck="false" autocorrect="off" autocomplete="off"
          placeholder="${t('ابدأ التحدّث أو اكتب هنا…','Speak or type in Iraqi Arabic…')}"></textarea>
        <div class="row">
          <button class="primary" id="translate">${t('تبسيط النص','Simplify')}${icon('arrow',18)}</button>
          <span id="length" dir="auto"></span>
        </div>
      </div>
      <div class="pane target">
        <div class="row"><h2>${icon('text')}${t('العربية المبسّطة','Simplified Arabic')}</h2>
          <div class="tools">${button('copy','copy',t('نسخ النص المبسّط','Copy simplified text'))}
          ${button('speak','volume',t('نطق النص المبسّط','Read simplified text'))}</div></div>
        <div dir="rtl" lang="ar" id="result" role="status" aria-atomic="true"></div>
        <div id="warnings" role="status" dir="auto"></div>
        <div id="fragments"></div>
        <p id="sourceEngine" role="status"></p>
        <div id="cloudAlternatives"></div>
        <div class="row"><span id="state" role="status"></span>
        <button id="add" class="secondary">${icon('chat',18)}${t('تأكيد وإرسال للمحادثة','Confirm and add to chat')}</button></div>
      </div>
    </section>
    <details id="contextBox">
      <summary>${t('إضافة سياق اختياري لتبسيط النص','Optional context for simplification')}</summary>
      <label for="context">${t('العبارة السابقة، إذا كانت تساعد على فهم النص. لا نرسل سجل المحادثة.','Previous phrase, if relevant. Chat history is never included.')}</label>
      <input dir="auto" maxlength="400" id="context" autocomplete="off" spellcheck="false" placeholder="${t('مثال: شكد الحساب؟','For example, شكد الحساب؟')}">
    </details>
    <div class="suggestions"><strong>${icon('idea',19)}${t('جرّب عبارة','Try a phrase')}</strong>
      <div id="examples"></div>
      <button id="sample" class="secondary">${icon('sound',18)}${t('جرّب صوتًا اصطناعيًا','Try synthetic audio')}</button>
    </div>
    <dialog id="confirmation" aria-labelledby="readTitle" aria-describedby="beforeRead">
      <h2 id="readTitle">${t('هل هذا ما تقصده؟','Is this what you mean?')}</h2>
      <p id="beforeRead" dir="rtl" lang="ar"></p>
      <div class="row">
        <button id="revise" class="secondary" autofocus>${t('تصحيح النص','Edit text')}</button>
        <button id="approveRead" class="primary">${icon('volume',18)}${t('تأكيد ونطق','Confirm and read')}</button>
      </div>
    </dialog>
    <p class="hint">${icon('info',17)}${t('راجع النص والمعنى قبل استخدامهما. ترجمة الإشارات غير متاحة بعد.','Check both texts before using them. Sign translation is not available yet.')}</p>`
  $('context').value=context
  $('contextBox').open=!!context
  $('context').oninput=()=>{
    context=$('context').value
    analysis=null
    update()
  }
  click('offlineChat',()=>navigate('chat'))
  $('phrase').value=draft
  $('phrase').oninput=()=>{draft=$('phrase').value; analysis=null; update()}
  $('phrase').onkeydown=e=>{if(e.key==='Enter' && (e.ctrlKey||e.metaKey)) simplify()}
  click('clear',()=>{resetDraft(); $('phrase').focus()})
  click('retry',checkHealth)
  click('candidate',()=>{
    if(!analysis?.suggestion || busy) return
    draft=analysis.suggestion
    analysis=null
    $('phrase').value=draft
    update()
    $('phrase').focus()
  })
  click('translate',simplify)
  click('record',start)
  click('cancel',cancel)
  click('import',()=>$('upload').click())
  click('sample',()=>{
    if(busy || !health?.ready) return
    const controller=new AbortController()
    transcribe(api('sample.wav',undefined,controller.signal),controller,true)
  })
  $('upload').onchange=e=>{
    const file=e.target.files[0]
    e.target.value=''
    if(file && !busy) transcribe(readWav(file))
  }
  click('copy',async()=>{
    try {await navigator.clipboard.writeText(analysis.simplified); notify(t('نُسخ النص','Copied'))}
    catch {notify(t('تعذّر النسخ التلقائي. حدّد النص وانسخه يدويًا.','Select and copy the text manually.'))}
  })
  click('speak',()=>{
    if(!analysis || busy) return
    if(!requiresReview()) {
      read(analysis.simplified)
      return
    }
    set('beforeRead',analysis.simplified)
    $('confirmation').showModal()
  })
  click('approveRead',()=>{
    $('confirmation').close()
    if(analysis && !busy) read(analysis.simplified)
  })
  click('revise',()=>{
    $('confirmation').close()
    $('phrase').focus()
  })
  click('add',()=>{
    if(!analysis || busy) return
    const send=()=>{
      append(analysis.simplified,analysis.original,!!analysis.synthetic)
      resetDraft()
      navigate('chat')
    }
    if(!requiresReview()) send()
    else review(t,{
      title:t('تأكّد من الرسالة قبل الإرسال','Confirm the message before sending'),
      detail:t('قارن المعنى بالنص الأصلي وراجع الأرقام والنفي. ','Compare against the original. Check numbers and negation. ')+analysis.original,
      value:analysis.simplified,
      approve:t('أؤكد المعنى','Confirm meaning'),onApprove:send,onEdit:()=>$('phrase').focus()
    })
  })
  drawExamples()
  enable()
}

function requiresReview() {
  return analysis.safe===false || analysis.needs_confirmation || analysis.status!=='matched' ||
    analysis.risk==='high' || analysis.risk==='review' ||
    analysis.issues?.length || needsCheck(analysis.original) || needsCheck(analysis.simplified)
}

function resetDraft() {
  syntheticDraft=false
  context=''
  if($('context')) { $('context').value=''; $('contextBox').open=false }
  draft=''
  analysis=null
  if($('phrase')) { $('phrase').value=''; update() }
}

function drawExamples() {
  $('examples').replaceChildren()
  for(const item of samples.slice(0,3)) {
    const b=el('button',item.original)
    b.lang='ar'
    b.dir='rtl'
    b.disabled=!!busy || offline()
    b.onclick=()=>simplify(item.original)
    $('examples').append(b)
  }
}

function update() {
  const done=!!analysis
  $('alternate').hidden=!!busy || !analysis?.suggestion
  set('candidate',analysis?.suggestion||'')
  $('clear').disabled=(!draft && !context) || !!busy
  $('translate').disabled=!!busy || offline() || !draft.trim()
  set('length',draft.length+' / 400')
  set('result',analysis?.simplified || t('سيظهر المعنى هنا…','The meaning will appear here…'))
  $('result').classList.toggle('placeholder',!done)
  $('result').dir=done?'rtl':'auto'
  $('result').lang=done||arabic?'ar':'en'
  $('copy').disabled=$('speak').disabled=!done || !!busy
  $('add').hidden=!done
  $('add').disabled=!!busy
  const state={
    matched:t('عبارة معروفة','Rule match'),
    review:t('تحتاج مراجعة','Review needed'),
    unknown:t('خارج القاموس','Unknown phrase')
  }
  set('state',done ? state[analysis.status]:'')
  $('state').className=done && analysis.status==='matched'?'ok':''
  const flags={
    negation:'Negation',number:'Quantity',money:'Amount or currency',person:'Person',place:'Place',
    time:'Time or date',intent:'Action or intent',content:'Added or missing information',
    unknown:'Unclear phrase',ambiguity:'Ambiguous meaning',question:'Question'
  }
  const issues=arabic || !analysis?.flags?.length ? analysis?.issues||[] :
    analysis.flags.map(flag=>'Check '+(flags[flag]||'meaning')+'.')
  const warningText=[...new Set([...(analysis?.warnings||[]).map(message), ...issues])].join(' ')
  const pieces=$('fragments')
  pieces.replaceChildren()
  if(!busy && analysis?.fragments?.length) {
    pieces.append(el('span',t('راجع','Check')))
    for(const part of analysis.fragments) {
      const mark=el('mark',part)
      mark.dir='auto'
      pieces.append(mark)
    }
  }
  const demoLabel=analysis?.synthetic?t('صوت اختباري اصطناعي. ','Synthetic test audio. '):''
  const risk=analysis?.risk==='high'?t('تعارض محتمل. ','Potential conflict. '):''
  set('warnings',demoLabel+risk+warningText)
  set('sourceEngine',done?routeLabel(analysis.routing,t):'')
  const list=$('cloudAlternatives')
  list.replaceChildren()
  if(!busy) for(const item of analysis?.alternatives||[]){
    const box=el('article')
    const label=el('strong', (item.provider==='openai'?'OpenAI':'Google Gemini')+' · '+
      (item.task==='asr'?t('تفريغ آخر للمقارنة','Alternate transcript'):t('اقتراح ينتظر المراجعة','Proposal awaiting review')))
    const value=el('p',item.text)
    value.dir='auto'
    const edit=el('button',t('انسخ إلى المحرّر للمراجعة','Copy to editor for review'),'secondary')
    edit.onclick=()=>{
      draft=item.text
      analysis=null
      $('phrase').value=draft
      $('phrase').focus()
      update()
    }
    box.append(label,value,edit)
    list.append(box)
  }
}

function lock(value) {
  busy=value
  for(const node of document.querySelectorAll('[data-page], #menu, #language, #examples button, #import, #record, #upload, #sample')) node.disabled=!!value
  $('phrase').readOnly=$('context').readOnly=!!value
  $('cancel').hidden=!value
  update()
}

function enable() {
  lock(null)
  $('phrase').value=draft
  $('record').classList.remove('live')
  $('record').innerHTML=icon('mic',40)
  click('record',start)
  const ready=!!health?.ready || (!offline() && cloudReady())
  $('record').disabled=$('import').disabled=$('upload').disabled=!ready
  $('sample').disabled=!health?.ready
  $('unavailable').hidden=!health || ready
  set('modelHint',offline()?t('الخادم المحلي غير متصل. يمكنك الكتابة واستخدام العبارات السريعة.','Local server unavailable. Typed chat and quick phrases still work.'):t('يتطلب الصوت ملفات النموذج. يمكنك تبسيط النص المكتوب.','Speech needs model files. Text simplification is available.'))
  for(const b of document.querySelectorAll('#examples button')) b.disabled=offline()
  $('context').disabled=offline()
  set('recText',!health?t('فحص النموذج…','Checking model…'):ready?t('اضغط للتحدّث','Tap to speak'):t('جرّب الكتابة أدناه','Try typing below'))
  set('recSub',t('حتى ٣٠ ثانية  ·  يدعم ملفات WAV','Up to 30 seconds  ·  WAV supported'))
}

function cancel() {
  busy?.abort()
  enable()
}

function showError(error) {
  const errors={
    wav:t('اختر ملف WAV بصيغة PCM‏ 16 بت، حتى 30 ثانية و12 ميغابايت.','Choose a PCM16 WAV, up to 30 seconds and 12 MB.'),
    media:t('الميكروفون غير مدعوم هنا. استخدم localhost أو اختر ملف WAV.','Microphone unsupported. Use localhost or choose a WAV file.'),
    mic:t('تعذّر تشغيل الميكروفون. تحقّق من الإذن والجهاز.','Check microphone access and device settings.')
  }
  if(error instanceof TypeError) checkHealth()
  notify(error.reason||errors[error.message]||t('تعذّرت المعالجة. تحقّق من تشغيل الخادم المحلي وأعد المحاولة.','Could not process the request. Check the local server and retry.'))
}

async function simplify(input) {
  if(busy || offline()) return
  if(typeof input==='string') {
    resetDraft()
    draft=input
    $('phrase').value=input
    analysis=null
  }
  if(!draft.trim()) return
  const controller=new AbortController()
  lock(controller)
  try {
    const payload={text:draft.trim()}
    if(context.trim()) payload.context=context.trim()
    const routing=typeof input==='string'?{}:await consentHeaders('text',t,controller.signal)
    const reply=await api('analyze',JSON.stringify(payload),controller.signal,false,routing)
    if(!controller.signal.aborted) analysis={...reply,synthetic:syntheticDraft}
  } catch(error) {
    if(!controller.signal.aborted) showError(error)
  } finally {
    if(!controller.signal.aborted) enable()
  }
}

// Clear both visible panes together when changing audio. Keep the last
// complete pair in memory for restoration on cancellation or an error.
function clearPreview() {
  set('result','')
  set('state','')
  set('warnings','')
  set('length','')
  $('phrase').value=''
  $('add').hidden=true
}

async function transcribe(promise,controller=new AbortController(),synthetic=false) {
  lock(controller)
  clearPreview()
  $('record').classList.remove('live')
  $('record').innerHTML=icon('sound',40)
  set('recText',t('جارٍ تحويل الصوت إلى نص…','Transcribing…'))
  set('recSub',synthetic?t('صوت اختباري اصطناعي','Synthetic test audio'):t('تجري المعالجة على جهازك','Processing on this device'))
  try {
    const audio=await promise
    const routing=synthetic?{}:await consentHeaders('asr',t,controller.signal)
    if(routing['X-Sada-Cloud']) set('recSub',t('قد يُرسل المقطع إلى المزود الذي وافقت عليه','The approved provider may receive this clip'))
    const reply=await api('transcribe',audio,controller.signal,true,routing)
    if(controller.signal.aborted) return
    resetDraft()
    draft=reply.original
    syntheticDraft=synthetic
    analysis={...reply,synthetic}
    timing={model:reply.routing?.selected==='local'?health?.model:reply.routing?.selected,asr:reply.asr_ms,total:reply.total_ms,synthetic}
  } catch(error) {
    if(!controller.signal.aborted) showError(error)
  } finally {
    if(!controller.signal.aborted) enable()
  }
}

async function start() {
  if(busy) return
  stopVoice()
  const controller=new AbortController()
  const {signal}=controller
  lock(controller)
  clearPreview()
  set('recText',t('بانتظار إذن الميكروفون…','Waiting for microphone…'))
  set('recSub',t('يمكنك إلغاء الطلب','You may cancel'))
  let preview=null
  const previewLabel=t('نص مؤقت','Draft')
  try {
    const finish=await capture({
      signal,
      onTick:(elapsed,active)=>{
        const time=String(Math.floor(elapsed)).padStart(2,'0')
        set('recSub','00:'+time+' / 00:30  ·  '+(active?t('يتوقّف عند الصمت','Auto-stop on silence'):t('بانتظار الكلام','Listening')))
      },
      onPartial:async(pcm,rate)=>{
        if(preview) return
        const aborter=new AbortController()
        preview=aborter
        try {
          const partial=await api('transcribe',await encode(pcm,rate),aborter.signal)
          if(!signal.aborted && !aborter.signal.aborted) {
            $('phrase').value=partial.original
            set('length',previewLabel)
            set('state',t('بانتظار انتهاء التسجيل','Waiting for recording to finish'))
          }
        } catch { /* The full recording will be processed on stop. */ }
        finally { preview=null }
      },
      onFinish:(pcm,rate)=>{
        preview?.abort()
        transcribe(encode(pcm,rate),controller)
      }
    })
    if(signal.aborted || !finish) return
    if(document.hidden) { cancel(); return }
    signal.addEventListener('abort',()=>preview?.abort(),{once:true})
    $('record').disabled=false
    $('record').classList.add('live')
    $('record').innerHTML=icon('stop',38)
    click('record',finish)
    $('record').focus()
    set('recText',t('جارٍ التسجيل · اضغط للإيقاف','Recording · Tap to stop'))
    set('recSub','00:00 / 00:30')
  } catch(error) {
    if(signal.aborted) return
    enable()
    showError(error.message==='media'?error:Error('mic'))
  }
}
document.addEventListener('visibilitychange',()=>{if(document.hidden && busy && $('record')?.classList.contains('live')) cancel()})
window.addEventListener('pagehide',()=>{
  clearVisual()
  stopSound()
  if(busy) cancel()
  stopVoice()
})

function stopVoice(){
  voiceRequest?.abort()
  voiceRequest=null
  cloudPlayback?.()
  cloudPlayback=null
  if(utterance) speechSynthesis.cancel()
}

async function read(value){
  stopVoice()
  const hasVoice=window.speechSynthesis?.getVoices().some(v=>v.localService && /^ar([-_]|$)/i.test(v.lang))
  const mode=currentMode()
  if((mode==='local' && hasVoice) || (mode==='hybrid' && hasVoice) || value.length>140 || offline()){
    return readLocal(value)
  }
  const request=new AbortController()
  voiceRequest=request
  const fallback=()=>{if(!request.signal.aborted) readLocal(value)}
  try {
    const headers=mode==='local'?{}:await consentHeaders('tts',t,request.signal)
    if(mode!=='local' && !headers['X-Sada-Cloud']) return fallback()
    const audio=await cloudAudio(value,headers,request.signal)
    if(request.signal.aborted) return
    const source=URL.createObjectURL(audio)
    const player=new Audio(source)
    const cleanup=()=>{
      player.pause()
      URL.revokeObjectURL(source)
      if(cloudPlayback===cleanup) cloudPlayback=null
    }
    cloudPlayback=cleanup
    player.addEventListener('ended',cleanup,{once:true})
    player.addEventListener('error',cleanup,{once:true})
    try {
      notify(mode==='local'?t('صوت عربي اصطناعي محلي.','Local synthetic Arabic voice.'):
        t('هذا الصوت مولّد بالذكاء الاصطناعي.','This voice is AI-generated.'))
      await player.play()
    } catch { cleanup(); fallback() }
  } catch { fallback() }
  finally { if(voiceRequest===request) voiceRequest=null }
}

function readLocal(value) {
  const engine=window.speechSynthesis
  const voices=engine?.getVoices().filter(v=>v.localService && /^ar([-_]|$)/i.test(v.lang)) || []
  const voice=voices.find(v=>/^ar[-_]IQ/i.test(v.lang))||voices[0]
  if(!voice) {
    notify(t('لم نجد صوتًا عربيًا محليًا على هذا الجهاز. يبقى النص متاحًا.','No local Arabic voice found. The text remains available.'))
    return
  }
  if(utterance) engine.cancel()
  const current=new SpeechSynthesisUtterance(value)
  utterance=current
  current.voice=voice
  current.lang=voice.lang
  current.onerror=event=>{
    if(!['interrupted','canceled'].includes(event.error)) notify(t('تعذّر النطق المحلي.','Local playback failed.'))
    if(current===utterance) utterance=null
  }
  current.onend=()=>{if(current===utterance) utterance=null}
  engine.speak(current)
}

function dictionary() {
  $('view').innerHTML=`
    <p class="lead">${t('أمثلة من قاموس صدى التجريبي. اختر عبارة لفتحها في المحرّر.','Examples from SADA’s experimental dictionary. Choose one to open it in the editor.')}</p>
    <label class="search card">${icon('search')}<input type="search" dir="auto" autocomplete="off" id="query" aria-label="${t('بحث في القاموس','Search dictionary')}" placeholder="${t('ابحث في العبارة أو معناها…','Search a phrase or meaning…')}"></label>
    <div id="list"></div>`
  $('query').oninput=drawDictionary
  drawDictionary()
}
function drawDictionary() {
  const list=$('list')
  list.replaceChildren()
  const fold=s=>s.replace(/[ًٌٍَُِّْـ]/g,'').replace(/[إأآ]/g,'ا').replace(/گ/g,'ك').replace(/چ/g,'ج').trim().toLowerCase()
  const query=fold($('query').value)
  for(const {original,simplified} of samples) {
    if(!fold(original+' '+simplified).includes(query)) continue
    const b=el('button','','card pair')
    b.lang='ar'
    b.dir='rtl'
    b.append(el('strong',original),el('span',simplified))
    b.disabled=offline()
    b.onclick=()=>{navigate('speech'); simplify(original)}
    list.append(b)
  }
  if(!list.children.length) list.append(el('p',!samples.length?t('افتح الخادم المحلي لتحميل القاموس.','Connect to the local server to load the dictionary.'):t('لا توجد أمثلة مطابقة.','No matching examples.')))
}

function info() {
  const sections={
    privacy:[
      [t('المعالجة على جهازك','Local processing'),t('صدى محلي افتراضيًا. إذا اخترت مزودًا سحابيًا، تُحدّد البيانات والمزود عند الموافقة لكل عملية. احتفظ بالخادم على هذا الجهاز.','SADA defaults to local processing. When cloud is selected, confirm the data and destination for each operation. Keep the server on this device.')],
      [t('الميكروفون والكاميرا','Microphone and camera'),t('نطلب الميكروفون عند الضغط للتسجيل فقط، ويتوقف بعد صمت أو عند بلوغ 30 ثانية. لا نطلب الكاميرا. الإلغاء يوقف التسجيل ويهمل النتيجة، وقد يكتمل طلب محلي أو سحابي بدأ بالفعل.','Microphone access starts on request, ends on silence or after 30 seconds. The camera is never requested. Cancel discards results, though an in-flight local or cloud request may still finish.')],
      [t('الوضع دون خادم','Without the server'),t('قد يخزّن المتصفح ملفات الواجهة فقط لتفعيل الكتابة والعبارات السريعة دون خادم. لا تُخزّن الاستجابات أو المحادثات بهذا الأسلوب. تبقى أي نسخة صدّرتها في ملف منفصل.','A browser may cache interface files for typed chat and quick phrases without the server. This cache excludes API data and conversations. Exported files remain separate.')],
      [t('محو البيانات','Clear session'),t('تبقى الرسائل في ذاكرة الصفحة. يبقى في الخادم سجلّ التكلفة والأعداد فقط. قد يحتفظ الجهاز بنسخة مما تنسخه إلى الحافظة.','Chat stays in page memory. The server retains usage counts and cost estimates. Your clipboard may retain copied text.')]
    ],
    access:[
      [t('حجم النص','Text size'),t('تُطبَّق الإعدادات خلال الجلسة الحالية فقط.','Settings apply to the current session.')],
      [t('التباين والحركة','Contrast and motion'),t('استخدم زر المظهر أعلى الصفحة لتبديل الوضع الليلي. نحترم إعداد تقليل الحركة في جهازك.','Use the theme button at the top to switch to dark mode. Reduced motion follows your system setting.')],
      [t('لوحة المفاتيح والنطق','Keyboard and speech'),t('استخدم Tab للتنقّل. في محرّر النص اضغط Ctrl أو ⌘ مع Enter لتبسيط العبارة. يستخدم النطق صوتًا عربيًا محليًا إن توفر، أو نطقًا سحابيًا بموافقة لكل رسالة.','Tab moves through controls. In the editor use Ctrl or ⌘ with Enter to simplify text. Playback uses a local Arabic voice if installed, or a cloud voice with per-message consent.')]
    ],
    signs:[
      [t('القاموس والتعليم','Dictionary and learning'),t('مركز تعليم الإشارات والتقييم بالكاميرا متوقفان حتى تتوفر مواد مرخّصة ومراجعة. أدوات جمع بيانات البحث منفصلة عن هذه الواجهة.','Sign lessons and camera evaluation await reviewed, licensed materials. Research data collection is separate from this interface.')],
      [t('بانتظار التوثيق','Awaiting verification'),t('لم نعتمد مقاطع إشارية عراقية بعد. لذلك لا يتوفر حاليًا التعرّف بالكاميرا أو عرض الإشارات. استخدم المحادثة النصية بدلًا من ذلك.','No Iraqi sign clips have been approved yet. Camera recognition and sign playback are unavailable. Text conversation is available.')],
      [t('متى تُتاح الإشارة؟','When will signs become available?'),t('نحتاج إلى إذن استخدام لكل مقطع ومراجعة العبارة والمعنى من أشخاص صم أو مختصين مؤهلين. التعرّف على إشارة منفردة يختلف عن ترجمة محادثة مستمرة.','Each clip needs usage permission and review by Deaf signers or qualified specialists. Recognizing an isolated sign differs from continuous translation.')]
    ],
    research:[
      [t('التواصل حق للجميع','Communication is a right for everyone'),t('صدى مشروع بحثي عراقي لإتاحة التواصل بين الصم وضعاف السمع والأشخاص غير الناطقين وعائلاتهم. هذه نسخة مبكرة للاختبار.','SADA is an Iraqi accessibility research project for Deaf, hard-of-hearing and nonspeaking people and their families. This is an early test release.')],
      [t('مسار الصوت','Speech pipeline'),t('نحوّل الصوت إلى نص محليًا أو بمزود وافقت عليه، ثم نطبّق قواعد صدى على عبارات عراقية محددة. في التسجيل الطويل قد يظهر نص أولي يتغير بعد انتهاء الكلام.','Local or approved cloud transcription feeds SADA’s rules for selected Iraqi expressions. Drafts in longer recordings can change after you stop.')],
      [t('حدود التجربة','Limitations'),t('مطابقة عبارة للقاموس لا تثبت صحة التفريغ أو المعنى. تأكّد من الأسماء والنفي والأرقام، وصحّح النص قبل تأكيد الرسالة.','A rule match cannot guarantee transcription or meaning. Check names, negation and numbers and edit the text before confirming.')]
    ]
  }
  $('view').innerHTML='<section class="card panel" id="infoBox"></section>'
  for(const [heading,description] of sections[page]) {
    const section=el('div','','detail')
    section.append(el('h2',heading),el('p',description))
    $('infoBox').append(section)
  }
  if(page==='research') {
    const lab=el('div','','detail')
    lab.append(el('h2',t('مختبر التجارب','Experiments')))
    const results=el('button',t('عرض القياسات والقيود','View measurements and limitations'),'secondary')
    results.onclick=()=>navigate('dashboard')
    lab.append(results)
    lab.append(el('p',t('جرّب عيّنة اصطناعية أصعب. قد تشير قراءة ثانية إلى نفي محتمل. تحقّق من المعنى بنفسك، فلا يُستبدل النص تلقائيًا.','Try a harder synthetic sample. A second pass may flag a possible negation. Check the meaning yourself. The transcript is never replaced automatically.')))
    const run=el('button',t('جرّب مراجعة عينة اصطناعية','Test review on synthetic audio'),'secondary')
    run.id='probe'
    run.disabled=!health?.ready
    run.onclick=()=>{
      navigate('speech')
      const controller=new AbortController()
      transcribe(api('sample.wav?review=true',undefined,controller.signal),controller,true)
    }
    lab.append(run)
    $('infoBox').append(lab)
  }
  if(page==='research' && timing && Number.isFinite(timing.asr) && Number.isFinite(timing.total)) {
    const section=el('div','','detail')
    const title=timing.synthetic?t('آخر تجربة بصوت اصطناعي','Last synthetic sample'):t('آخر طلب صوتي','Last audio request')
    section.append(el('h2',title))
    const model=el('strong',timing.model)
    model.dir='ltr'
    section.append(model)
    const formatter=new Intl.NumberFormat(arabic?'ar-IQ':'en',{maximumFractionDigits:1})
    const ms=n=>formatter.format(n)+t(' مللي ثانية',' ms')
    section.append(el('p',t('زمن التفريغ ','Transcription ')+ms(timing.asr)+t(' · زمن الخادم الإجمالي ',' · Total server time ')+ms(timing.total)))
    section.append(el('p',t('هذا قياس لطلب واحد وقد يشمل تحميل النموذج. لا يقيس دقّة التعرّف.','One request only, possibly including model load. This does not measure accuracy.')))
    $('infoBox').append(section)
  }
  if(page==='privacy') {
    $('infoBox').insertAdjacentHTML('beforeend',`<button class="secondary" id="wipe">${icon('trash')}${t('مسح النص والمحادثة','Clear draft and chat')}</button>`)
    click('wipe',()=>{
      wipeSession()
      clearCloudSession()
      timing=null
      resetDraft()
      notify(t('تم مسح الجلسة','Session cleared'))
    })
  } else if(page==='access') {
    $('infoBox').firstChild.insertAdjacentHTML('beforeend',`<div class="tools">${button('decrease','minus',t('تصغير','Smaller'))}<output id="zoom"></output>${button('increase','plus',t('تكبير','Larger'))}</div>`)
    const resize=n=>{
      zoom=Math.min(150,Math.max(100,zoom+n))
      document.documentElement.dataset.zoom=zoom
      set('zoom',zoom+'%')
      $('increase').disabled=zoom===150
      $('decrease').disabled=zoom===100
    }
    click('decrease',()=>resize(-10))
    click('increase',()=>resize(10))
    resize(0)
    $('infoBox').children[1].insertAdjacentHTML('beforeend',`<button class="secondary" id="contrast">${t('تباين عالٍ','High contrast')}</button>`)
    const sync=()=>$('contrast').setAttribute('aria-pressed',document.documentElement.classList.contains('contrast'))
    click('contrast',()=>{document.documentElement.classList.toggle('contrast'); sync()})
    sync()
  } else {
    $('infoBox').insertAdjacentHTML('beforeend',`<button class="primary" id="try">${t('ابدأ محادثة','Start a chat')}${icon('arrow')}</button>`)
    click('try',()=>navigate('chat'))
  }
}

shell()
registerShell()

function stopSound() {
  if(typeof releaseSound==='function') releaseSound()
  releaseSound=null
}

async function loadPanel(next) {
  const isSound=next==='sound'
  $('view').innerHTML=isSound?'<div id="soundPanel"></div>':'<div id="metrics"></div>'
  const panel=$(isSound?'soundPanel':'metrics')
  panel.append(el('p',t('جارٍ التحميل…','Loading…'),'lead'))
  try {
    if(isSound){
      const {renderSound}=await import('./sound.js')
      if(!panel.isConnected) return
      panel.replaceChildren()
      releaseSound=renderSound($('soundPanel'),arabic)
    } else {
      const {renderDashboard}=await import('./dashboard.js')
      if(!panel.isConnected) return
      panel.replaceChildren()
      await renderDashboard($('metrics'),arabic)
    }
  } catch {
    panel.replaceChildren(el('p',t('تعذّر تحميل المكوّن. تحقّق من تشغيل خادم صدى وأعد المحاولة.','This component could not load. Check the local SADA server and retry.'),'lead'))
  }
}

function home() {
  $('view').innerHTML=`
    <div class="welcome">
      ${waveMarkup}
      <img src="/mark.svg" width="60" height="60" alt="">
      <h2>${t('صدى · التواصل حق للجميع','SADA · Communication for everyone')}</h2>
      <p>${t('تحدّث، اكتب، أو اختر عبارة لبدء الحوار.','Speak, type, or choose a phrase to begin.')}</p>
    </div>
    <div id="paths"></div>
    <p class="hint">${icon('info',18)}${t('تعمل الكتابة والعبارات السريعة دون الخادم بعد تخزين الواجهة. تحتاج معالجة الصوت واللهجة إلى خادم صدى المحلي.','Typed chat and quick phrases work without the server once cached. Speech and dialect processing require the local SADA server.')}</p>`
  const items=[
    ['speech',t('حوّل الكلام إلى نص وراجع المعنى.','Transcribe speech and review its meaning.')],
    ['chat',t('تبادل الرسائل على جهاز واحد.','Take turns on one device.')],
    ['quick',t('اختر عبارة لموقفك اليومي.','Choose a prompt for your situation.')],
    ['dictionary',t('ابحث عن معاني عبارات عراقية.','Explore Iraqi expressions.')],
    ['access',t('اضبط الحجم والتباين.','Adjust text size and contrast.')],
    ['diagnostics',t('تحقّق من النموذج والصوت.','Check model and audio support.')]
  ]
  for(const [key,hint] of items) {
    const [shape,name]=pages()[key]
    const b=el('button','','card prompt')
    b.innerHTML=icon(shape,24)
    b.append(el('strong',name),el('span',hint))
    b.onclick=()=>navigate(key)
    $('paths').append(b)
  }
}

function diagnostics(){
  const no=t('غير متاح','Unavailable')
  const yes=t('متاح','Available')
  const voices=window.speechSynthesis?.getVoices().filter(v=>v.localService && /^ar([-_]|$)/i.test(v.lang)) || []
  const rows=[
    [t('خادم صدى','SADA server'),!health?t('جارٍ الفحص…','Checking…'):offline()?no:yes],
    [t('إصدار الخادم','Server version'),health?.version||no],
    [t('ملفات تنبيهات الأصوات','Sound model files'),health?.sound?yes:no],
    [t('النموذج المحلي','Configured model'),health?.model||no],
    [t('ملفات النموذج','Model files'),health?.ready?t('جاهزة','Ready'):no],
    [t('تقنية التسجيل في المتصفّح','Browser recording support'),navigator.mediaDevices?.getUserMedia && window.AudioWorkletNode?yes:no],
    [t('أصوات عربية محلية','Local Arabic voices'),voices.map(v=>v.name).join('، ')||t('لم يرصد المتصفح صوتًا محليًا بعد','No local voice detected yet')],
    [t('الواجهة دون خادم','Offline interface'),navigator.serviceWorker?.controller?t('عامل الخدمة نشط','Service worker active'):t('لم تُؤكّد بعد','Not confirmed yet')],
    [t('عرض التطبيق','Display mode'),matchMedia('(display-mode: standalone)').matches?t('مستقل','Standalone'):t('متصفّح','Browser')]
  ]
  $('view').innerHTML=`
    <p class="lead">${t('نفحص الإمكانات المتاحة دون تسجيل صوت أو طلب أذونات.','Check capabilities without recording or requesting permissions.')}</p>
    <section class="card panel">
      <dl id="checks"></dl>
      <button id="recheck" class="primary">${t('إعادة الفحص','Check again')}</button>
    </section>
    <section class="card panel detail">
      <h2>${t('النموذج والتشغيل المحلي','Model and local setup')}</h2>
      <p>${t('تُدار ملفات النموذج من مجلد المشروع. استخدم make doctor لفحص البيئة وmake setup لتجهيز الملفات عند الحاجة. تحتاج المعالجة إلى استمرار تشغيل الخادم.','Manage model files in the project folder. Run make doctor for environment checks and make setup to prepare files when needed. Keep the server running for inference.')}</p>
      <p>${t('يختار أمر التشغيل مسرّع MPS عند دعمه. إذا تعذّر تشغيله، أوقف الخادم واستخدم أمر المعالج المركزي.','The demo uses MPS where supported. If it does not work, stop the server and use the CPU command.')}</p>
      <code dir="ltr">make demo</code> · <code dir="ltr">SADA_DEVICE=cpu make demo</code>
      <p>${t('يمكن استخدام خيار التثبيت أو الإضافة للشاشة الرئيسية إذا أتاحه متصفّحك. التثبيت لا ينقل نموذج الذكاء الاصطناعي إلى الهاتف. يعمل الخادم الافتراضي على الجهاز المضيف وحده.','Use Install or Add to Home Screen where supported. Installation does not move AI models onto a phone. By default the server is only reachable from its host device.')}</p>
    </section>`
  for(const [key,value] of rows) $('checks').append(el('dt',key),el('dd',value))
  click('recheck',async()=>{
    $('recheck').disabled=true
    await checkHealth()
    if(page==='diagnostics') {
      $('recheck').focus()
      notify(t('اكتمل فحص الإمكانات.','Capability check complete.'))
    }
  })
}

async function registerShell(){
  if(!('serviceWorker' in navigator)) return
  try {
    navigator.serviceWorker.addEventListener('controllerchange',()=>{
      if(page==='diagnostics') diagnostics()
    })
    await navigator.serviceWorker.register('/sw.js',{scope:'/',updateViaCache:'none'})
  } catch { /* Diagnostics reports when no service worker controls this page. */ }
}

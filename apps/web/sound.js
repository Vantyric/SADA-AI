import { encode } from './audio.js'
import { icon } from './icons.js'

const categories={
  bell:['جرس الباب','Doorbell'],knock:['طرق الباب','Knock'],
  phone:['رنين الهاتف','Telephone'],baby:['بكاء طفل','Baby crying'],
  horn:['بوق مركبة','Vehicle horn'],siren:['صفّارة إنذار','Siren'],
  oven:['صوت جهاز المطبخ','Kitchen appliance']
}

// One listening session owns its audio graph. Hold at most a single request
// and one block being collected. Drop late blocks, never queue raw audio.
export function renderSound(panel,arabic) {
  const t=(ar,en)=>arabic?ar:en
  const $=id=>panel.querySelector('#'+id)
  const line=(name,text)=>{
    const n=document.createElement(name)
    n.textContent=text
    return n
  }
  panel.innerHTML=`
    <p class="lead">${t('استماع اختياري على فترات مدتها ثانيتان باستخدام خادم صدى المحلي.','Optional listening in two-second blocks via the local SADA server.')}</p>
    <section class="card panel soundBox">
      <div class="sensitive">
        <h2>${icon('info')}${t('تجربة بحثية غير موثوقة للسلامة','Research preview · Unreliable for safety')}</h2>
        <p>${t('فاتت النموذج 30 من 30 محاكاة اصطناعية للجرس والطرق والهاتف، ولم يُطلق تنبيهًا خاطئًا في 20 تجربة أخرى. لا تعتمد عليه للسلامة أو بدلًا من أجهزة الإنذار.','All 30 synthetic bell, knock and phone proxies were missed. There were no false alerts in 20 other probes. Never rely on this for safety or as a replacement for alarms.')}</p>
      </div>
      <div id="soundFeedback" role="status" aria-atomic="true"></div>
      <div class="soundControls">
        <button id="startSound" class="primary" disabled>${icon('mic')}${t('بدء الاستماع','Start listening')}</button>
        <button id="stopSound" hidden>${icon('stop')}${t('إيقاف الاستماع','Stop listening')}</button>
        <span id="soundState" role="status"></span>
      </div>
      <p id="soundStats"></p>
      <label id="consentLine"><input type="checkbox" id="soundConsent">${t('لدي إذن من الموجودين وأوافق على معالجة صوت الميكروفون محليًا دون حفظه.','Those present have agreed. I consent to local microphone processing without recording storage.')}</label>
      <fieldset id="categories"><legend>${t('الأصوات المطلوبة','Sounds to flag')}</legend></fieldset>
      <div class="sensitivity">
        <label for="threshold">${t('عتبة التنبيه','Score threshold')} <output id="cutoff" for="threshold">0.35</output></label>
        <input type="range" id="threshold" min="0.05" max="0.95" step="0.05" value="0.35" dir="ltr">
        <p>${t('خفض العتبة يزيد الحساسية وقد يزيد التنبيهات الخاطئة. الدرجة ليست احتمالًا معايرًا.','Lower thresholds increase sensitivity and may increase false alerts. Scores are not calibrated probabilities.')}</p>
      </div>
      <label><input type="checkbox" id="buzz">${t('اهتزاز عند التنبيه إن أمكن','Vibrate if supported')}</label>
      <label><input type="checkbox" id="rememberSound">${t('الاحتفاظ بآخر 20 تنبيهًا حتى مغادرة الصفحة','Keep the last 20 alerts until leaving this screen')}</label>
      <div id="history" hidden>
        <button id="clearSound" class="secondary">${t('مسح التنبيهات','Clear alerts')}</button>
        <ol id="soundHistory"></ol>
      </div>
    </section>`
  const eligible=!!(navigator.mediaDevices?.getUserMedia && window.AudioWorkletNode)
  const installed=new AbortController()
  let ready=false,session=null,disposed=false
  const flags=[]
  for(const [key,labels] of Object.entries(categories)){
    const box=document.createElement('input')
    box.type='checkbox'
    box.value=key
    box.checked=true
    box.onchange=()=>{refresh();$('soundFeedback').replaceChildren()}
    flags.push(box)
    const label=line('label',t(...labels))
    label.prepend(box)
    $('categories').append(label)
  }
  function refresh(){
    $('startSound').hidden=!!session
    $('startSound').disabled=!ready || !eligible || !$('soundConsent').checked || !flags.some(f=>f.checked)
    $('stopSound').hidden=!session
    $('soundConsent').disabled=!!session
    if(session && !flags.some(f=>f.checked)) stop()
  }
  const visible=text=>{$('soundState').textContent=text}
  const inactive=()=>visible(t('الميكروفون متوقّف','Microphone off'))
  const stats=()=>{
    if(!session) return
    $('soundStats').textContent=t('مقاطع حُلّلت ','Blocks analysed ')+session.processed+
      t(' · مقاطع تجاوزناها لانشغال المحرك ',' · Blocks skipped while busy ')+session.dropped
  }
  function stop(reason){
    const old=session
    session=null
    if(old){
      old.abort.abort()
      old.node?.port.close()
      old.node?.disconnect()
      old.source?.disconnect()
      for(const track of old.stream?.getTracks()||[]) {
        track.onended=null
        track.stop()
      }
      if(old.ctx?.state && old.ctx.state!=='closed') old.ctx.close().catch(()=>{})
      if($('buzz').checked && navigator.vibrate) navigator.vibrate(0)
    }
    $('soundConsent').checked=false
    $('soundFeedback').replaceChildren()
    $('soundFeedback').classList.remove('attention')
    refresh()
    if(reason) visible(reason)
    else inactive()
  }

  function present(scores){
    const threshold=Number($('threshold').value)
    const detected=flags.filter(f=>f.checked && Number.isFinite(scores[f.value]) && scores[f.value]>=threshold)
    detected.sort((a,b)=>scores[b.value]-scores[a.value])
    const result=$('soundFeedback')
    if(!detected.length) {
      if(result.classList.contains('attention') || !result.textContent) {
        result.classList.remove('attention')
        result.textContent=t('لم تتجاوز الأصوات المختارة العتبة في آخر مقطع.','No selected score reached the threshold in the last block.')
      }
      return
    }
    const summary=detected.map(f=>t(...categories[f.value])+' ('+scores[f.value].toFixed(2)+')').join(' · ')
    const when=new Date().toLocaleTimeString(arabic?'ar-IQ':'en')
    result.classList.add('attention')
    result.textContent=t('صوت محتمل · ','Possible sound · ')+summary
    if($('rememberSound').checked) {
      const history=$('soundHistory')
      history.prepend(line('li',when+' · '+summary))
      if(history.childElementCount>20) history.lastChild.remove()
    }
    if($('buzz').checked && navigator.vibrate) navigator.vibrate([160,90,160])
  }

  async function infer(active,block) {
    if(active.pending) {
      active.dropped++
      stats()
      return
    }
    active.pending=true
    const timer=setTimeout(()=>{
      if(session===active) stop(t('انتهت مهلة المحرك. أُوقف الاستماع.','Engine timeout. Listening stopped.'))
    },15000)
    try {
      const body=await encode(block,active.ctx.sampleRate)
      if(session!==active) return
      const response=await fetch('/api/sound',{
        method:'POST',headers:{'X-Sada':'1','Content-Type':'audio/wav'},
        body,signal:active.abort.signal,cache:'no-store'
      })
      if(!response.ok) throw Error('sound')
      const {scores}=await response.json()
      if(session!==active) return
      if(!scores || Object.keys(categories).some(k=>!Number.isFinite(scores[k]))) throw Error('scores')
      active.processed++
      stats()
      present(scores)
    } catch {
      if(session===active) stop(t('تعذّر تحليل الصوت. أُوقف الاستماع.','Sound analysis failed. Listening stopped.'))
    } finally {
      clearTimeout(timer)
      active.pending=false
    }
  }
  async function start() {
    if(disposed || session || $('startSound').disabled || document.hidden) return
    const active={abort:new AbortController(),processed:0,dropped:0}
    session=active
    refresh()
    stats()
    $('stopSound').focus()
    visible(t('بانتظار إذن الميكروفون…','Waiting for microphone access…'))
    try {
      const ctx=active.ctx=new AudioContext()
      await ctx.resume()
      await ctx.audioWorklet.addModule('/capture.js')
      if(session!==active) return
      const stream=await navigator.mediaDevices.getUserMedia({
        audio:{channelCount:1,autoGainControl:false,noiseSuppression:false,echoCancellation:false},video:false
      })
      if(session!==active) {
        stream.getTracks().forEach(track=>track.stop())
        return
      }
      active.stream=stream
      stream.getAudioTracks()[0].onended=()=>{if(session===active) stop()}
      active.node=new AudioWorkletNode(ctx,'sada-capture',{channelCount:1,channelCountMode:'explicit',numberOfOutputs:0})
      const pcm=new Float32Array(ctx.sampleRate*2)
      let used=0
      active.node.port.onmessage=({data})=>{
        if(session!==active) return
        let offset=0
        while(offset<data.length) {
          const len=Math.min(pcm.length-used,data.length-offset)
          pcm.set(data.subarray(offset,offset+len),used)
          used+=len
          offset+=len
          if(used===pcm.length) {
            infer(active,pcm.slice())
            used=0
          }
        }
      }
      active.source=ctx.createMediaStreamSource(stream)
      active.source.connect(active.node)
      visible(t('الميكروفون نشط · نستمع الآن','Microphone active · Listening'))
    } catch {
      if(session===active) stop(t('تعذّر فتح الميكروفون. تحقّق من الجهاز والإذن.','Cannot access microphone. Check device and permission.'))
    }
  }
  const pause=()=>{if(document.hidden && session) stop()}
  document.addEventListener('visibilitychange',pause)
  $('soundConsent').onchange=refresh
  $('startSound').onclick=start
  $('stopSound').onclick=()=>{stop();$('soundConsent').focus()}
  $('threshold').oninput=()=>{$('cutoff').value=Number($('threshold').value).toFixed(2)}
  $('buzz').disabled=!navigator.vibrate
  $('rememberSound').onchange=()=>{
    $('history').hidden=!$('rememberSound').checked
    if($('history').hidden) $('soundHistory').replaceChildren()
  }
  $('clearSound').onclick=()=>$('soundHistory').replaceChildren()
  visible(t('جارٍ فحص النموذج…','Checking model…'))
  fetch('/api/health',{cache:'no-store',signal:installed.signal}).then(r=>r.json()).then(data=>{
    if(disposed) return
    ready=!!data.sound
    if(!ready) visible(t('نموذج YAMNet غير متاح. شغّل make sound-setup ثم أعد فتح الصفحة.','YAMNet unavailable. Run make sound-setup and reopen this page.'))
    else if(!eligible) visible(t('التسجيل غير مدعوم هنا.','Recording not supported here.'))
    else inactive()
    refresh()
  }).catch(()=>{if(!disposed) visible(t('خادم صدى غير متصل.','SADA server offline.'))})
  return ()=>{
    disposed=true
    installed.abort()
    document.removeEventListener('visibilitychange',pause)
    stop()
    $('soundHistory').replaceChildren()
  }
}

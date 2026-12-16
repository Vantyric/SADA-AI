import {capture, encode, readWav} from './audio.js'
import {review} from './communication.js'
import {icon} from './icons.js'

const contexts = [
  ['', 'بدون تحديد', 'Unspecified'], ['general', 'تواصل عام', 'General'],
  ['family', 'الأسرة', 'Family'], ['transport', 'المواصلات', 'Transport'],
  ['health', 'الصحة', 'Health'], ['services', 'الخدمات', 'Services'],
  ['education', 'التعليم', 'Education']
]

export function renderVisual(host, {t, api, read, stopVoice, navigate}) {
  host.innerHTML = `
    <p class="lead">${t('سجّل صوتك أو اكتب عبارة. يعرض صدى أداءً بشرياً للعبارة عند توفر مقطع عراقي معتمد.', 'Record or type a phrase. SADA shows a human signer when a reviewed Iraqi clip is available.')}</p>
    <div class="visual-grid">
      <section class="card visual-input" aria-labelledby="visualInputTitle">
        <h2 id="visualInputTitle">${t('أدخل العبارة','Enter a phrase')}</h2>
        <div class="visual-modes" role="group" aria-label="${t('طريقة الإدخال','Input method')}">
          <button type="button" id="visualTyped" class="secondary" aria-pressed="true">${icon('edit',18)}${t('كتابة النص','Type text')}</button>
          <button type="button" id="visualMic" class="secondary" aria-pressed="false">${icon('mic',18)}${t('تسجيل صوتي','Record audio')}</button>
        </div>
        <div id="visualRecorder" class="visual-recorder" hidden>
          <div class="visual-signal"><canvas id="visualWave" width="640" height="104" aria-hidden="true"></canvas><time id="visualTime">00:00 / 00:30</time></div>
          <div class="visual-actions">
            <button type="button" id="visualRecord" class="secondary">${t('ابدأ التسجيل','Start recording')}</button>
            <button type="button" id="visualStop" class="secondary" hidden>${t('إيقاف','Stop')}</button>
            <button type="button" id="visualCancel" class="secondary" hidden>${t('إلغاء','Cancel')}</button>
            <button type="button" id="visualImport" class="secondary">${t('استيراد WAV','Import WAV')}</button>
            <input type="file" id="visualFile" accept=".wav,audio/wav" aria-label="WAV" hidden>
          </div>
          <p id="visualRecStatus" role="status"></p>
        </div>
        <label for="visualText">${t('النص العراقي أو العربي','Iraqi Arabic or standard Arabic')}</label>
        <textarea id="visualText" rows="4" maxlength="400" dir="auto" aria-describedby="visualHint" placeholder="${t('اكتب عبارة كاملة','Write a complete phrase')}"></textarea>
        <p id="visualHint" class="visual-note">${t('تفريغ التسجيل قابل للتصحيح. شغّل الترجمة بعد تأكيد المعنى.', 'Correct recorded text, then confirm the intended meaning.')}</p>
        <div class="visual-actions visual-submit">
          <label for="visualContext">${t('السياق','Context')}</label>
          <select id="visualContext">${contexts.map(([k,a,e])=>`<option value="${k}">${t(a,e)}</option>`).join('')}</select>
          <button type="button" id="visualTranslate" class="primary" disabled>${icon('hand',20)}${t('ترجمة إلى لغة الإشارة','Translate to sign language')}</button>
        </div>
      </section>
      <section class="card visual-output" aria-labelledby="visualOutputTitle">
        <div class="visual-output-head">
          <h2 id="visualOutputTitle">${t('الترجمة المرئية','Visual translation')}</h2>
          <span id="visualCoverage" class="visual-count"></span>
        </div>
        <div id="visualEmpty" class="visual-empty">
          <span aria-hidden="true">${icon('hand',46)}</span>
          <strong id="visualStatus" role="status">${t('بانتظار عبارة مؤكدة','Waiting for a confirmed phrase')}</strong>
          <p id="visualDetail">${t('ستظهر هنا العبارة المصوّرة إذا كانت متوفرة في المكتبة.', 'The clip will appear here when it is available in the library.')}</p>
        </div>
        <div id="visualPlayer" hidden>
          <div id="visualStage" class="visual-stage">
            <video id="visualVideo" playsinline preload="metadata" disablepictureinpicture disableremoteplayback aria-label="${t('مقطع الإشارة العراقية','Iraqi sign video')}"></video>
          </div>
          <p id="visualMediaStatus" role="status"></p>
          <p id="visualMeaning" dir="auto"></p>
          <div class="visual-actions">
            <label for="visualVariant">${t('النسخة الإشارية','Sign variant')}</label>
            <select id="visualVariant"></select>
          </div>
          <div class="visual-actions visual-player-controls">
            <button id="visualPlay" class="secondary" type="button">${t('تشغيل','Play')}</button>
            <button id="visualReplay" class="secondary" type="button">${t('إعادة','Replay')}</button>
            <label for="visualSpeed">${t('السرعة','Speed')}</label>
            <select id="visualSpeed"><option value="0.5">0.5×</option><option value="0.75">0.75×</option><option value="1" selected>1×</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option></select>
            <button id="visualFullscreen" class="secondary" type="button" aria-pressed="false">${t('ملء الشاشة','Full screen')}</button>
            <a id="visualDownload" download hidden>${t('حفظ المقطع','Save clip')}</a>
          </div>
          <details><summary>${t('النص الأصلي','Original text')}</summary><p id="visualOriginal" dir="auto"></p></details>
        </div>
      </section>
    </div>
    <div class="visual-extras">
      <section class="card visual-reply">
        <h2><label for="visualReply">${t('ردّ بالكتابة','Reply by typing')}</label></h2>
        <textarea id="visualReply" rows="2" maxlength="140" dir="auto" placeholder="${t('اكتب الرد الذي تريد قراءته بصوت مسموع','Write a reply to speak aloud')}"></textarea>
        <button id="visualSpeak" type="button" class="secondary" disabled>${icon('sound',18)}${t('تأكيد ونطق الرد','Confirm and speak reply')}</button>
      </section>
      <section class="card visual-more">
        <h2>${t('الإشارة بالكاميرا','Camera recognition')}</h2>
        <p>${t('بانتظار نموذج عراقي موثّق. الكاميرا متوقفة.', 'Awaiting a validated Iraqi model. The camera is off.')}</p>
        <button id="visualAvatar" type="button" class="secondary">${t('مختبر الشخصية ثلاثية الأبعاد','3D avatar lab')}</button>
      </section>
    </div>`

  const get = id => host.querySelector('#' + id)
  const text = get('visualText')
  const rec = get('visualRecorder')
  const video = get('visualVideo')
  const stage = get('visualPlayer')
  const action = get('visualTranslate')
  const state = get('visualStatus')
  const detail = get('visualDetail')
  const mediaStatus = get('visualMediaStatus')
  const wave = get('visualWave')
  const context = get('visualContext')
  const recStatus = get('visualRecStatus')
  const play = get('visualPlay')
  const reply = get('visualReply')
  let source = 'typed', recorder = null, recording = false, pending = null, alive = true
  let previousRecord = false, rendered = null

  function sync() {
    action.disabled = !text.value.trim() || !!recorder || !!pending
    text.readOnly = !!recorder
    get('visualRecord').hidden = !!recorder
    get('visualImport').hidden = !!recorder
    get('visualCancel').hidden = !recorder
    get('visualStop').hidden = !recording
    get('visualRecord').textContent = previousRecord ? t('إعادة التسجيل','Record again') : t('ابدأ التسجيل','Start recording')
  }

  function paint(values) {
    const ctx = wave.getContext('2d')
    if(!ctx) return
    const {width, height} = wave
    ctx.clearRect(0,0,width,height)
    ctx.strokeStyle = '#8df2df'
    ctx.lineWidth = 2.5
    ctx.beginPath()
    for(let x=0;x<width;x++) {
      const v = values ? values[Math.floor(x * values.length / width)] : 0
      const y = height/2 - Math.max(-1, Math.min(1, v * 3.5)) * height * 0.44
      if(x===0) ctx.moveTo(x,y)
      else ctx.lineTo(x,y)
    }
    ctx.stroke()
  }

  function clearPlayer() {
    rendered = null
    video.pause()
    if(video.hasAttribute('src')) {
      video.removeAttribute('src')
      video.load()
    }
    if(document.fullscreenElement===stage) document.exitFullscreen().catch(()=>{})
    stage.classList.remove('visual-expanded')
    get('visualPlayer').hidden = true
    get('visualEmpty').hidden = false
  }

  function resetOutput() {
    pending?.abort()
    pending = null
    clearPlayer()
    state.textContent = t('بانتظار عبارة مؤكدة','Waiting for a confirmed phrase')
    detail.textContent = t('ستظهر هنا العبارة المصوّرة إذا كانت متوفرة في المكتبة.', 'The clip will appear here when it is available in the library.')
    sync()
  }

  function cancelAudio() {
    recorder?.abort()
    recorder = null
    recording = false
    paint()
    sync()
  }

  function inputMode(audio) {
    if(!audio && recorder) {
      cancelAudio()
      recStatus.textContent = t('أُلغي التسجيل.','Recording cancelled.')
    }
    rec.hidden = !audio
    get('visualTyped').setAttribute('aria-pressed', String(!audio))
    get('visualMic').setAttribute('aria-pressed', String(audio))
    if(!audio) text.focus()
  }

  async function transcribe(audio, controller) {
    recording = false
    sync()
    recStatus.textContent = t('جارٍ تفريغ الصوت على هذا الجهاز…','Transcribing audio on this device…')
    try {
      const raw = await audio
      if(controller.signal.aborted) return
      const result = await api('transcribe', raw, controller.signal, true)
      if(controller.signal.aborted) return
      text.value = result.original
      source = 'speech'
      recStatus.textContent = t('راجع التفريغ وصحّحه. لم يُبحث عن أي مقطع بعد.', 'Correct the transcript. No clip lookup has run yet.')
      text.focus()
    } catch {
      if(!controller.signal.aborted) recStatus.textContent = t('تعذّر التفريغ. أعد التسجيل أو اكتب العبارة.', 'Transcription failed. Record again or type the phrase.')
    } finally {
      if(recorder===controller) {
        recorder = null
        sync()
      }
    }
  }

  function newAudio() {
    stopVoice()
    resetOutput()
    const controller = new AbortController()
    recorder = controller
    previousRecord = true
    sync()
    return controller
  }

  async function start() {
    const controller = newAudio()
    paint()
    get('visualTime').textContent = '00:00 / 00:30'
    recStatus.textContent = t('بانتظار إذن الميكروفون…','Waiting for microphone permission…')
    try {
      const finish = await capture({
        signal: controller.signal,
        onTick(elapsed, _active, samples) {
          get('visualTime').textContent = '00:' + String(Math.floor(elapsed)).padStart(2,'0') + ' / 00:30'
          paint(samples)
        },
        onFinish: (pcm, rate)=>transcribe(encode(pcm,rate), controller)
      })
      if(controller.signal.aborted || !finish) return
      if(document.hidden) { cancelAudio(); return }
      recording = true
      get('visualStop').onclick = finish
      recStatus.textContent = t('جارٍ التسجيل. يمكنك الإيقاف الآن.','Recording. You can stop now.')
      sync()
      get('visualStop').focus()
    } catch {
      if(!controller.signal.aborted) {
        cancelAudio()
        recStatus.textContent = t('تعذّر فتح الميكروفون. يمكنك كتابة النص أو استيراد WAV.', 'Microphone unavailable. Type the phrase or import WAV.')
      }
    }
  }

  function chooseVariant() {
    const item = rendered?.variants.find(v=>v.id===get('visualVariant').value)
    if(!item) return
    mediaStatus.textContent = ''
    const url = '/api/v4/sign/media/' + encodeURIComponent(item.id)
    video.src = url
    video.playbackRate = Number(get('visualSpeed').value)
    const download = get('visualDownload')
    download.hidden = !item.download
    if(item.download) download.href = url + '?download=true'
    else download.removeAttribute('href')
  }

  function showResult(result, original) {
    const responses = {
      library_empty: [t('المكتبة خالية من المقاطع المعتمدة','No approved clips in the library'),t('يمكنك إظهار النص أو الرد بالكتابة حتى تُضاف مقاطع مأذونة.','Show the text or reply in writing until reviewed clips are added.')],
      unsupported: [t('هذه العبارة غير متوفرة','This phrase is unavailable'),t('لا يوجد مقطع معتمد يطابق العبارة كاملة. جرّب صياغة أو سياقاً أوضح.', 'No reviewed clip matches the full phrase. Try a clearer wording or context.')],
      clarify: [t('المعنى يحتاج توضيحاً','Clarification needed'),t('راجع السياق والنفي والأرقام، ثم أعد البحث.', 'Check the context, negation and numbers, then try again.')],
      confirmation_required: [t('أكّد النص أولاً','Confirm the text first'),'']
    }
    if(result.status!=='matched') {
      const [heading, caption] = responses[result.status] || responses.unsupported
      state.textContent = heading
      detail.textContent = caption
      return
    }
    rendered = result
    get('visualMeaning').textContent = result.meaning
    get('visualOriginal').textContent = original
    const select = get('visualVariant')
    select.replaceChildren()
    for(const item of result.variants){
      const option = document.createElement('option')
      option.value = item.id
      option.textContent = item.label
      select.append(option)
    }
    get('visualEmpty').hidden = true
    get('visualPlayer').hidden = false
    chooseVariant()
    mediaStatus.textContent = t('المقطع المعتمد جاهز للتشغيل.','Reviewed clip ready to play.')
  }

  async function search() {
    const original = text.value.trim()
    if(!original || recorder || pending) return
    clearPlayer()
    const controller = new AbortController()
    pending = controller
    sync()
    state.textContent = t('جارٍ البحث في المكتبة المحلية…','Searching the local library…')
    detail.textContent = ''
    try {
      const result = await api('v4/sign/translate', JSON.stringify({
        text: original, source, confirmed: true, context: context.value || null
      }), controller.signal)
      if(alive && pending===controller) showResult(result, original)
    } catch {
      if(alive && !controller.signal.aborted) state.textContent = t('تعذّر الاتصال بمكتبة صدى المحلية.','The local SADA library could not be reached.')
    } finally {
      if(pending===controller) {
        pending = null
        sync()
      }
    }
  }

  get('visualTyped').onclick = ()=>inputMode(false)
  get('visualMic').onclick = ()=>inputMode(true)
  get('visualRecord').onclick = start
  get('visualCancel').onclick = ()=>{
    cancelAudio()
    recStatus.textContent = t('أُلغي التسجيل.','Recording cancelled.')
    get('visualRecord').focus()
  }
  get('visualImport').onclick = ()=>get('visualFile').click()
  get('visualFile').onchange = event=>{
    const file = event.target.files[0]
    event.target.value = ''
    if(file && !recorder) transcribe(readWav(file), newAudio())
  }
  text.oninput = resetOutput
  context.onchange = resetOutput
  action.onclick = ()=>{
    if(source==='typed') search()
    else review(t,{
      title:t('أكّد تفريغ الصوت','Confirm the transcript'),
      detail:t('راجع النفي والأعداد والأسماء قبل البحث في المكتبة.', 'Check negation, numbers and names before searching.'),
      value:text.value, approve:t('أؤكد النص وأبحث','Confirm and search'),
      onApprove:search, onEdit:()=>text.focus()
    })
  }

  async function playMedia() {
    try { await video.play() }
    catch { if(rendered) mediaStatus.textContent = t('تعذّر تشغيل المقطع.','Could not play this clip.') }
  }
  play.onclick = ()=>video.paused ? playMedia() : video.pause()
  get('visualReplay').onclick = ()=>{video.currentTime=0; playMedia()}
  video.onplay = ()=>{play.textContent=t('إيقاف مؤقت','Pause')}
  video.onpause = video.onended = ()=>{play.textContent=t('تشغيل','Play')}
  video.onerror = ()=>{if(rendered) mediaStatus.textContent=t('المقطع غير متاح أو يتعذّر تشغيله.','Clip unavailable or unsupported.')}
  get('visualSpeed').onchange = event=>{video.playbackRate=Number(event.target.value)}
  get('visualVariant').onchange = chooseVariant
  get('visualFullscreen').onclick = async event=>{
    const control = event.currentTarget
    if(document.fullscreenElement===stage) { await document.exitFullscreen(); return }
    if(!stage.classList.contains('visual-expanded') && stage.requestFullscreen) {
      try { await stage.requestFullscreen(); return } catch { /* use in-page sizing */ }
    }
    control.setAttribute('aria-pressed', String(stage.classList.toggle('visual-expanded')))
  }
  const onFullscreen = ()=>get('visualFullscreen').setAttribute('aria-pressed',String(document.fullscreenElement===stage))
  document.addEventListener('fullscreenchange',onFullscreen)

  reply.oninput = ()=>{get('visualSpeak').disabled=!reply.value.trim()}
  get('visualSpeak').onclick = ()=>review(t,{
    title:t('أكّد الرد قبل النطق','Confirm the reply before speaking'), value:reply.value,
    approve:t('أؤكد وأنطق','Confirm and speak'), onApprove:()=>read(reply.value.trim()), onEdit:()=>reply.focus()
  })
  get('visualAvatar').onclick = ()=>navigate('avatar')
  const hide = ()=>{if(document.hidden) cancelAudio()}
  document.addEventListener('visibilitychange',hide)
  api('v4/sign/status').then(report=>{
    if(alive) get('visualCoverage').textContent = report.phrases + t(' عبارة معتمدة',' approved phrases')
  }).catch(()=>{
    if(alive) get('visualCoverage').textContent = t('المكتبة غير متصلة','Library unavailable')
  })
  paint()
  sync()
  return ()=>{
    alive=false
    cancelAudio()
    pending?.abort()
    clearPlayer()
    document.removeEventListener('visibilitychange',hide)
    document.removeEventListener('fullscreenchange',onFullscreen)
  }
}

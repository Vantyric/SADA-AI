import { icon } from './icons.js'

// Authored prompts, never inferred or attributed to Iraq's Deaf community.
// Exchanging plain text does not require API requests or server persistence.
const modes={
  family:['العائلة','Family',[
    ['ممكن تكتب لي؟','Could you write that down?'],
    ['احچي شويّة أبطأ، رجاءً.','Please speak a little slower.'],
    ['شلونك اليوم؟','How are you today?'],
    ['متى نلتقي؟','When can we meet?'],
    ['أحتاج شوية وقت.','I need some time.'],
    ['شكراً، فهمت عليك.','Thank you, I understand.']
  ]],
  university:['الجامعة','University',[
    ['ممكن تعيد آخر جملة؟','Could you repeat the last sentence?'],
    ['وين قاعة المحاضرة؟','Where is the lecture hall?'],
    ['متى آخر موعد لتسليم البحث؟','When is the research paper due?'],
    ['ممكن ترسل لي المحاضرة بصيغة PDF؟','Can you send the lecture as a PDF?'],
    ['اكتب المصطلح العلمي من فضلك.','Please write the scientific term.'],
    ['هل تسمح لي بتفريغ هذا المقطع نصيًا؟','May I transcribe this excerpt?']
  ]],
  hospital:['المستشفى','Hospital',[
    ['أحتاج مترجم لغة إشارة مؤهلًا.','I need a qualified sign language interpreter.'],
    ['أرجو كتابة التعليمات بوضوح.','Please write the instructions clearly.'],
    ['أريد التحدث مع الطبيب.','I would like to speak with the doctor.'],
    ['وين مكان التسجيل؟','Where is registration?'],
    ['أحتاج أن أتأكد من هذا الرقم.','I need to check this number.'],
    ['أريد شرح الأعراض بالكتابة.','I would like to describe my symptoms in writing.']
  ]],
  government:['الدوائر الحكومية','Public services',[
    ['شنو المستمسكات المطلوبة؟','Which documents do I need?'],
    ['وين أستلم المعاملة؟','Where do I collect my paperwork?'],
    ['اكتب لي رقم الدور من فضلك.','Please write down my queue number.'],
    ['متى أرجع للمراجعة؟','When should I come back?'],
    ['أحتاج نسخة أصلية لو صورة؟','Do I need an original or a copy?'],
    ['ممكن تكتب خطوات المعاملة؟','Can you write down the steps?']
  ]],
  market:['السوق','Market',[
    ['شكد حساب هاي؟','How much is this?'],
    ['ممكن تكتب السعر بالدينار؟','Could you write the price in dinars?'],
    ['أريد فاتورة من فضلك.','May I have a receipt?'],
    ['أگدر أدفع بالبطاقة؟','Can I pay by card?'],
    ['شكد المجموع؟','What is the total?'],
    ['ممكن أتأكد من الباقي؟','Could I check the change?']
  ]],
  help:['طلب المساعدة','Ask for help',[
    ['أحتاج مساعدة، من فضلك.','I need help, please.'],
    ['رجاءً تواصل معي بالكتابة.','Please communicate with me in writing.'],
    ['أين أقرب مكان للاستعلامات؟','Where is the nearest information desk?'],
    ['أحتاج شخصًا يعرف لغة الإشارة.','I need someone who knows sign language.'],
    ['ممكن تنتظر معي؟','Can you wait with me?'],
    ['أين المخرج؟','Where is the exit?']
  ]]
}
const $=id=>document.getElementById(id)
const node=(name,value,cls='')=>{
  const n=document.createElement(name)
  n.textContent=value
  n.className=cls
  return n
}
const textNode=(name,value,cls='')=>{
  const n=node(name,value,cls)
  n.dir='auto'
  if(/[\u0600-\u06ff]/.test(value)) n.lang='ar'
  return n
}
function action(label,onclick,shape,cls=''){
  const b=node('button',label,cls)
  b.type='button'
  if(shape) b.insertAdjacentHTML('afterbegin',icon(shape,18))
  b.onclick=onclick
  return b
}

let mode='family',messages=[],turn=1,drafts=['','',''], edited=null
export const medical=()=>mode==='hospital'
export const needsCheck=text=>medical() || /[0-9٠-٩۰-۹]|دينار|دولار|ألف|مليون|مئة|دواء|جرعة|ألم/.test(text)
export function clearChat(){
  messages=[]
  drafts=['','','']
  edited=null
  turn=1
  window.speechSynthesis?.cancel()
}
export function wipeSession(){
  clearChat()
  mode='family'
}
export function append(text,original='',synthetic=false) {
  messages.push({text,original,synthetic,person:turn})
  turn=3-turn
}

// A fresh native dialog keeps a single pending action. Dismissing it never
// sends, speaks, exports or edits anything.
export function review(t,{title,detail='',value='',approve,onApprove,onEdit,large=false}){
  const dialog=node('dialog','','decision')
  dialog.setAttribute('aria-labelledby','decisionTitle')
  dialog.setAttribute('aria-describedby','decisionBody')
  const heading=node('h2',title)
  heading.id='decisionTitle'
  const body=node('div','')
  body.id='decisionBody'
  if(detail) body.append(node('p',detail))
  if(value) body.append(textNode('p',value,large?'displayText':'decisionText'))
  const controls=node('div','','row')
  const cancel=action(onEdit?t('تصحيح','Edit'):t('إغلاق','Close'),()=>{
    dialog.close()
    onEdit?.()
  },onEdit?'edit':'close','secondary')
  cancel.id='dismiss'
  cancel.autofocus=true
  controls.append(cancel)
  if(large) {
    const rotate=action(t('تدوير النص','Flip text'),()=>{
      rotate.setAttribute('aria-pressed',String(body.classList.toggle('flipped')))
    },null,'secondary')
    rotate.id='flip'
    rotate.setAttribute('aria-pressed','false')
    controls.append(rotate)
  }
  if(approve){
    const proceed=action(approve,()=>{dialog.close();onApprove()},'check','primary')
    proceed.id='confirmAction'
    controls.append(proceed)
  }
  dialog.onclose=()=>dialog.remove()
  dialog.append(heading,body,controls)
  document.body.append(dialog)
  dialog.showModal()
}

const speaker=(n,t)=>n===1?t('الشخص الأول','Person 1'):t('الشخص الثاني','Person 2')
function warning(t){
  if(medical()) return t('عبارات تواصل تجريبية غير مراجعة طبيًا. تأكّد من الأعراض والأرقام مع الكادر. تحتاج الرعاية إلى مختص ومترجم مؤهّل عند اللزوم.','Unreviewed communication prompts. Confirm symptoms and numbers with staff. Use a qualified professional and interpreter when needed.')
  if(mode==='help') return t('اعرض الرسالة لمن بجانبك. لا يجري صدى اتصالًا ولا يشارك موقعك.','Show the message to someone nearby. SADA does not call anyone or send your location.')
  if(mode==='university') return t('اطلب إذن المتحدث قبل التفريغ. مدة المقطع الصوتي حتى 30 ثانية.','Ask for permission before transcribing. Each recording can last up to 30 seconds.')
  return t('اختر عبارة لتعديلها قبل إرسالها. تبقى الرسائل في هذه الصفحة.','Choose a phrase to edit before sending. Messages stay on this page.')
}

export function quick({t,navigate}) {
  $('view').innerHTML=`
    <p class="lead">${t('مواقف يومية وعبارات عراقية جاهزة للمراجعة.','Everyday Iraqi phrases ready for you to review.')}</p>
    <section class="modeBar card">
      <label for="mode">${icon('chat')}${t('الموقف','Situation')}</label>
      <select id="mode"></select>
      <button id="backChat" class="secondary">${t('فتح المحادثة','Open chat')}${icon('arrow',18)}</button>
    </section>
    <p id="modeHint" role="status"></p>
    <div id="phrases"></div>`
  for(const [key,[ar,en]] of Object.entries(modes)) $('mode').add(new Option(t(ar,en),key))
  $('mode').value=mode
  const render=()=>{
    mode=$('mode').value
    $('modeHint').textContent=warning(t)
    $('modeHint').className=medical()?'sensitive':''
    $('phrases').replaceChildren()
    $('phrases').classList.toggle('help',mode==='help')
    for(const [ar,en] of modes[mode][2]){
      const choose=()=>{
        drafts[turn]=ar
        edited=null
        navigate('chat')
        $('reply').focus()
      }
      const b=action('',()=>{
        if(drafts[turn] || edited) review(t,{title:t('استبدال المسودة؟','Replace your draft?'),value:ar,approve:t('استبدال','Replace'),onApprove:choose})
        else choose()
      },null,'card prompt')
      b.append(textNode('strong',ar))
      if(t(false,true)) b.append(node('span',en))
      const hint=node('span',t('إلى المحادثة','Use in chat'),'toolHint')
      hint.insertAdjacentHTML('beforeend',icon('arrow',16))
      b.append(hint)
      $('phrases').append(b)
    }
  }
  $('mode').onchange=render
  $('backChat').onclick=()=>navigate('chat')
  render()
}

function exportText(t) {
  review(t,{
    title:t('حفظ نسخة نصية على هذا الجهاز؟','Download a local text copy?'),
    detail:t('تأكّد من موافقة الطرفين. يتضمن الملف نصوص المحادثة الأصلية والمعدّلة. لا يحذف مسح الجلسة الملف الذي تحفظه.','Obtain consent from both speakers. Original and edited texts are included. Clearing the session will not remove the downloaded file.'),
    approve:t('أوافق على الحفظ','Agree and save'),
    onApprove:()=>{
      const rows=messages.map(m=>[
        speaker(m.person,t),
        m.synthetic?t('عينة صوتية اصطناعية','Synthetic speech sample'):'',
        m.original && m.original!==m.text?m.original:'',m.text
      ].filter(Boolean).join('\n'))
      const uri=URL.createObjectURL(new Blob(['\uFEFF',rows.join('\n\n')],{type:'text/plain;charset=utf-8'}))
      const a=document.createElement('a')
      a.href=uri
      a.download='SADA-conversation.txt'
      a.click()
      setTimeout(()=>URL.revokeObjectURL(uri),1000)
    }
  })
}

export function chat({t,navigate,read}) {
  $('view').innerHTML=`
    <p class="lead">${t('تبادلا الأدوار على جهاز واحد. يمكن عرض كل رسالة بخط كبير أو قراءتها بصوت محلي.','Take turns on one device. Enlarge a message or read it using a local voice.')}</p>
    <section class="card panel conversation">
      <div class="row chatBar">
        <button id="voiceChat" class="secondary">${icon('mic',18)}${t('الصوت والنص','Speech editor')}</button>
        <button id="quickChat" class="secondary">${icon('book',18)}${t(...modes[mode].slice(0,2))}</button>
        <button id="export">${icon('upload',18)}${t('تصدير','Export')}</button>
        <button id="erase">${icon('trash',18)}${t('حذف','Clear')}</button>
      </div>
      <div id="log" role="log" tabindex="0" aria-label="${t('المحادثة','Chat')}"></div>
      <form id="replyForm">
        <div class="row">
          <label for="reply" id="person"></label>
          <button type="button" class="secondary" id="switch">${t('تبديل المتحدّث','Switch speaker')}</button>
          <button type="button" id="stopEdit" hidden>${t('إلغاء التعديل','Cancel edit')}</button>
        </div>
        <div class="row">
          <input id="reply" dir="auto" autocomplete="off" spellcheck="false" maxlength="400" required placeholder="${t('اكتب رسالتك…','Type your message…')}">
          <button class="primary" id="send"></button>
        </div>
      </form>
    </section>
    <p class="hint">${icon('lock',17)}${t('تنتهي المحادثة عند التحديث. ترجمة الإشارات غير متاحة.','Reloading clears the conversation. Sign translation is unavailable.')}</p>`
  if(mode!=='family') $('log').before(node('p',warning(t),medical()?'sensitive':'hint'))
  const form=()=>{
    $('person').textContent=speaker(edited?.item.person||turn,t)
    $('reply').value=edited?edited.value:drafts[turn]
    $('switch').hidden=!!edited
    $('voiceChat').disabled=$('quickChat').disabled=!!edited
    $('stopEdit').hidden=!edited
    $('send').textContent=edited?t('تأكيد التعديل','Confirm edit'):t('أرسل','Send')
  }
  const draw=()=>{
    $('log').replaceChildren()
    $('export').disabled=!messages.length
    if(!messages.length) $('log').append(node('p',t('اكتب رسالة أو اختر عبارة جاهزة.','Type a message or choose a phrase.')))
    for(const item of messages) {
      const {text,original,person,synthetic}=item
      const bubble=node('article','','bubble person'+person)
      bubble.append(node('strong',speaker(person,t)))
      if(synthetic) bubble.append(node('small',t('صوت اصطناعي','Synthetic audio')))
      if(original && original!==text) {
        bubble.append(node('small',t('الأصل','Original')),textNode('p',original,'sourceText'))
        bubble.append(node('small',item.corrected?t('التصحيح','Correction'):t('المعنى','Meaning')))
      }
      bubble.append(textNode('p',text))
      const actions=node('div','','tools')
      const options=[
        ['edit',t('تصحيح الرسالة','Edit message'),()=>{
          edited={item,value:text}
          form()
          $('reply').focus()
        }],
        ['expand',t('عرض كبير','Enlarge'),()=>review(t,{title:speaker(person,t),value:text,large:true})],
        ['volume',t('استماع للرسالة','Read message'),()=>read(text)]
      ]
      for(const [shape,label,callback] of options){
        const b=action('',callback,shape,'symbol '+shape+'Message')
        b.title=label
        b.setAttribute('aria-label',label)
        b.disabled=!!edited && shape==='edit'
        actions.append(b)
      }
      bubble.append(actions)
      $('log').append(bubble)
    }
    form()
    $('log').scrollTop=$('log').scrollHeight
  }
  $('reply').oninput=()=>{if(edited) edited.value=$('reply').value;else drafts[turn]=$('reply').value}
  $('switch').onclick=()=>{turn=3-turn;form();$('reply').focus()}
  $('stopEdit').onclick=()=>{edited=null;draw();$('reply').focus()}
  $('erase').onclick=()=>{clearChat();draw()}
  $('voiceChat').onclick=()=>navigate('speech')
  $('quickChat').onclick=()=>navigate('quick')
  $('export').onclick=()=>exportText(t)
  $('replyForm').onsubmit=e=>{
    e.preventDefault()
    const text=$('reply').value.trim()
    if(!text) return
    const commit=()=>{
      if(edited) {
        const item=edited.item
        item.original ||= item.text
        item.text=text
        item.corrected=true
        edited=null
      } else {
        drafts[turn]=''
        append(text)
      }
      draw()
      $('reply').focus()
    }
    if(needsCheck(text)) review(t,{
      title:t('تأكّد من الأرقام والتفاصيل','Verify numbers and details'),
      value:text,approve:t('تأكيد الرسالة','Confirm message'),onApprove:commit,onEdit:()=>$('reply').focus()
    })
    else commit()
  }
  draw()
}

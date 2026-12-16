import * as THREE from './vendor/three.module.min.js'

const digits = ['thumb', 'index', 'middle', 'ring', 'little']
const faceKeys = ['mouthOpen', 'browUp', 'blink']
const ref = /^[A-Za-z0-9][A-Za-z0-9_.-]{2,63}$/
const zero = new THREE.Quaternion()

function buildRig(scene) {
  const bones = new Map()
  const group = (name, parent, x=0, y=0, z=0)=>{
    const bone = new THREE.Group()
    bone.position.set(x,y,z)
    parent.add(bone)
    bones.set(name,bone)
    return bone
  }
  const geom = new THREE.SphereGeometry(1,24,16)
  const cloth = new THREE.MeshStandardMaterial({color:0x4384b0,roughness:.8})
  const skin = new THREE.MeshStandardMaterial({color:0xe0ad8a,roughness:.82})
  const dark = new THREE.MeshStandardMaterial({color:0x272533,roughness:.9})
  const white = new THREE.MeshStandardMaterial({color:0xfaf3eb})
  const oval = (parent,material,x,y,z,sx,sy,sz)=>{
    const part = new THREE.Mesh(geom,material)
    part.position.set(x,y,z)
    part.scale.set(sx,sy,sz)
    parent.add(part)
    return part
  }
  const hips = group('hips',scene,0,-.78,0)
  oval(hips,cloth,0,0,0,.385,.24,.23)
  const spine = group('spine',hips,0,.2)
  oval(spine,cloth,0,.2,0,.43,.39,.23)
  const chest = group('chest',spine,0,.38)
  oval(chest,cloth,0,.08,0,.49,.33,.25)
  const neck = group('neck',chest,0,.33)
  oval(neck,skin,0,.04,0,.115,.17,.112)
  const head = group('head',neck,0,.18)
  oval(head,dark,0,.28,-.013,.234,.275,.196)
  oval(head,skin,0,.22,.018,.222,.265,.193)
  oval(head,skin,0,.202,.204,.038,.051,.048)
  const mouth = oval(head,dark,0,.116,.197,.061,.013,.012)
  const eyes = [], brows = []
  for(const sign of [-1,1]) {
    oval(head,skin,sign*.218,.225,.008,.036,.056,.042)
    const eye = new THREE.Group()
    eye.position.set(sign*.086,.263,.181)
    head.add(eye)
    eyes.push(eye)
    oval(eye,white,0,0,0,.053,.028,.016)
    oval(eye,dark,0,0,.013,.023,.024,.012)
    brows.push(oval(head,dark,sign*.086,.322,.174,.053,.010,.012))
    const side = sign>0 ? 'L' : 'R'
    const shoulder = group(side+'_shoulder',chest,sign*.395,.15)
    const upper = group(side+'_upperArm',shoulder,sign*.07,-.028)
    oval(upper,cloth,sign*.045,-.19,0,.131,.258,.127)
    const fore = group(side+'_forearm',upper,sign*.095,-.385)
    oval(fore,skin,sign*.02,-.165,.032,.095,.196,.088)
    const hand = group(side+'_hand',fore,sign*.04,-.318,.045)
    oval(hand,skin,0,-.071,.02,.079,.111,.052)
    for(const [i,name] of digits.entries()) {
      let parent=hand
      const length=[.063,.079,.088,.082,.066][i]
      for(let n=1;n<=3;n++){
        parent=group(side+'_'+name+n,parent,n===1 ? sign*(.072-i*.034) : 0,n===1 ? (i===0?-.085:-.148) : -length*.83)
        const width=i===0?.023:.016
        oval(parent,skin,0,-length*.4,.005,width,length*.60,width)
      }
    }
  }
  return {bones, geom, mats:[cloth,skin,dark,white], face(weights){
    mouth.scale.y=.013+.026*(weights.mouthOpen||0)
    for(const eye of eyes) eye.scale.y=Math.max(.10,1-(weights.blink||0)*.90)
    for(const brow of brows) brow.position.y=.322+.041*(weights.browUp||0)
  }}
}

function calibration() {
  const pose=(t,rotations,face={})=>({
    t, face, joints:Object.fromEntries(Object.entries(rotations).map(([name,v])=>[
      name,new THREE.Quaternion().setFromEuler(new THREE.Euler(...v)).toArray()
    ]))
  })
  const curls = Object.fromEntries(digits.flatMap(finger=>[1,2,3].map(i=>['L_'+finger+i,[.3,0,0]])))
  return [
    pose(0,{head:[0,0,0]}),
    pose(1.3,{chest:[0,.09,0],head:[-.12,.21,.06],L_upperArm:[.12,.07,.48],L_forearm:[-.26,0,.21],...curls},{blink:.12,browUp:.42}),
    pose(2.6,{head:[.10,-.18,0],R_shoulder:[.06,0,-.10],R_upperArm:[.13,0,-.37],R_forearm:[-.16,0,-.20]},{mouthOpen:.48}),
    pose(4.0,{head:[0,0,0]})
  ]
}

function validatedFrames(value, bones) {
  if(value?.schema_version!=='sada-rig-1' ||
     ![value.consent_ref,value.rights_ref,value.reviewer_ref].every(v=>typeof v==='string'&&ref.test(v)) ||
     !Array.isArray(value.frames) || value.frames.length<2 || value.frames.length>450) throw Error('invalid motion')
  let previous=-1
  for(const frame of value.frames) {
    if(!Number.isFinite(frame?.t) || frame.t<=previous || frame.t>30 || frame.t<0) throw Error('invalid timeline')
    const entries=Object.entries(frame.joints||{})
    if(!entries.length || entries.some(([name,q])=>{
      if(!bones.has(name)||!Array.isArray(q)||q.length!==4||q.some(x=>!Number.isFinite(x)||Math.abs(x)>1)) return true
      const norm=q.reduce((s,x)=>s+x*x,0)
      return norm<.98||norm>1.02
    })) throw Error('invalid joints')
    if(Object.entries(frame.face||{}).some(([k,v])=>!faceKeys.includes(k)||!Number.isFinite(v)||v<0||v>1)) throw Error('invalid face channels')
    previous=frame.t
  }
  if(value.frames[0].t!==0 || previous<.1) throw Error('invalid duration')
  return value.frames
}

export function renderAvatar(host,t) {
  host.innerHTML=`
    <p class="lead">${t('اختبر هيكل الجسم واليدين والوجه في حركة معايرة. المختبر منفصل عن مكتبة الإشارة المعتمدة.', 'Test the body, hands and face with a calibration motion. This lab is separate from the reviewed phrase library.')}</p>
    <section class="card avatar-card" aria-labelledby="labHeading">
      <h2 id="labHeading">${t('معاينة الحركة التجريبية','Experimental motion preview')}</h2>
      <div id="avatarView" class="avatar-view" role="img" aria-label="${t('مجسم ثلاثي الأبعاد لاختبار المفاصل','3D mannequin for joint testing')}"></div>
      <p id="avatarState" role="status">${t('حركة معايرة للمفاصل','Joint calibration motion')}</p>
      <div class="visual-actions" id="avatarControls">
        <button type="button" id="avatarPlay" class="secondary">${t('تشغيل','Play')}</button>
        <button type="button" id="avatarReplay" class="secondary">${t('إعادة','Replay')}</button>
        <label for="avatarSpeed">${t('السرعة','Speed')}</label>
        <select id="avatarSpeed"><option value=".5">0.5×</option><option value="1" selected>1×</option><option value="1.5">1.5×</option></select>
        <label for="avatarZoom">${t('التكبير','Zoom')}</label>
        <input id="avatarZoom" type="range" min="75" max="145" value="100">
        <button type="button" id="avatarFullscreen" class="secondary">${t('ملء الشاشة','Full screen')}</button>
        <button type="button" id="avatarImport" class="secondary">${t('فتح ملف حركة محلي','Open local motion file')}</button>
        <input id="avatarFile" type="file" accept=".json,application/json" hidden aria-label="${t('ملف حركة','Motion file')}">
      </div>
    </section>`
  const get=id=>host.querySelector('#'+id)
  const view=get('avatarView'), card=view.parentElement, play=get('avatarPlay')
  const message=get('avatarState')
  let renderer
  try { renderer=new THREE.WebGLRenderer({antialias:true,alpha:false}) }
  catch {
    message.textContent=t('يتطلب العرض متصفحاً يدعم WebGL 2.','WebGL 2 is required for this preview.')
    get('avatarControls').hidden=true
    return ()=>{}
  }
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.6))
  const scene=new THREE.Scene()
  scene.background=new THREE.Color(0x172f49)
  const camera=new THREE.PerspectiveCamera(32,1,.1,40)
  const fill=new THREE.HemisphereLight(0xeaf8ff,0x67768e,2.3)
  const light=new THREE.DirectionalLight(0xfff2e3,2.5)
  light.position.set(-2,3,4)
  scene.add(fill,light)
  const rig=buildRig(scene)
  view.append(renderer.domElement)
  const qa=new THREE.Quaternion(), qb=new THREE.Quaternion()
  let frames=calibration(), elapsed=0, started=0, animation=0, playing=false, alive=true

  function pose(time) {
    const idx=frames.findIndex(frame=>frame.t>=time)
    const end=idx<0?frames.length-1:idx
    const a=frames[Math.max(0,end-1)], b=frames[end]
    const linear=b.t===a.t?0:Math.min(1,(time-a.t)/(b.t-a.t))
    const mix=linear*linear*(3-2*linear)
    const joints=(part,name,q)=>part.joints[name]?q.fromArray(part.joints[name]).normalize():q.copy(zero)
    for(const [name,bone] of rig.bones) bone.quaternion.copy(joints(a,name,qa)).slerp(joints(b,name,qb),mix)
    rig.face(Object.fromEntries(faceKeys.map(k=>[k,(a.face?.[k]||0)*(1-mix)+(b.face?.[k]||0)*mix])))
    renderer.render(scene,camera)
  }
  function resize(){
    const w=Math.max(1,view.clientWidth),h=Math.max(1,view.clientHeight)
    renderer.setSize(w,h,false)
    camera.aspect=w/h
    const zoom=Number(get('avatarZoom').value)/100
    camera.position.set(.02,.24,Math.max(4.6,4.6/camera.aspect)/zoom)
    camera.lookAt(0,-.12,0)
    camera.updateProjectionMatrix()
    pose(elapsed)
  }
  const observer=new ResizeObserver(resize)
  observer.observe(view)
  function pause(){
    playing=false
    cancelAnimationFrame(animation)
    play.textContent=t('تشغيل','Play')
  }
  function step(time) {
    if(!playing) return
    if(started) elapsed+=Math.min(.08,(time-started)/1000)*Number(get('avatarSpeed').value)
    started=time
    if(elapsed>=frames.at(-1).t){
      elapsed=frames.at(-1).t
      pose(elapsed)
      pause()
    } else {
      pose(elapsed)
      animation=requestAnimationFrame(step)
    }
  }
  function start(reset=false){
    if(reset||elapsed>=frames.at(-1).t) elapsed=0
    cancelAnimationFrame(animation)
    playing=true
    started=0
    play.textContent=t('إيقاف مؤقت','Pause')
    animation=requestAnimationFrame(step)
  }
  play.onclick=()=>playing?pause():start()
  get('avatarReplay').onclick=()=>start(true)
  get('avatarZoom').oninput=resize
  get('avatarFullscreen').onclick=async()=>{
    if(document.fullscreenElement===card) { await document.exitFullscreen(); return }
    if(!card.classList.contains('avatar-expanded') && card.requestFullscreen) {
      try {await card.requestFullscreen();return} catch { /* use in-page size */ }
    }
    card.classList.toggle('avatar-expanded')
  }
  get('avatarImport').onclick=()=>get('avatarFile').click()
  get('avatarFile').onchange=async event=>{
    const file=event.target.files[0]
    event.target.value=''
    if(!file) return
    try{
      if(file.size>3*1024*1024) throw Error('too large')
      const proposed=validatedFrames(JSON.parse(await file.text()),rig.bones)
      if(!alive) return
      pause()
      frames=proposed
      elapsed=0
      pose(0)
      message.textContent=t('ملف حركة محلي مفتوح للمعاينة البحثية.','Local motion loaded for research preview.')
    } catch {
      if(alive) message.textContent=t('تعذّر فتح ملف الحركة. تحقّق من صيغة SADA والحقول.', 'Could not open the motion file. Check the SADA format.')
    }
  }
  const hide=()=>{if(document.hidden) pause()}
  document.addEventListener('visibilitychange',hide)
  resize()
  return ()=>{
    alive=false
    pause()
    observer.disconnect()
    document.removeEventListener('visibilitychange',hide)
    if(document.fullscreenElement===card) document.exitFullscreen().catch(()=>{})
    rig.geom.dispose()
    rig.mats.forEach(m=>m.dispose())
    renderer.dispose()
    renderer.forceContextLoss()
  }
}

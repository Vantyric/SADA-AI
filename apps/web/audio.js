// Only linear PCM16 WAV is imported. Reject long or malformed files before
// allocating decoded audio. No support for compressed formats or remote URLs.
export async function readWav(file) {
  if (file.size > 12 * 1024 ** 2 || file.size < 44) throw Error('wav')
  const data = new DataView(await file.arrayBuffer())
  const str = i => String.fromCharCode(...Array.from({length:4}, (_, j) => data.getUint8(i+j)))
  const u32 = i => data.getUint32(i, true)
  const u16 = i => data.getUint16(i, true)
  if (str(0) !== 'RIFF' || str(8) !== 'WAVE') throw Error('wav')
  let channels, rate
  for (let i=12, k=0; i+8 <= data.byteLength && k<512; k++) {
    const key = str(i)
    const len = u32(i+4)
    i += 8
    if (i + len > data.byteLength) throw Error('wav')
    if (key === 'fmt ') {
      if (len < 16 || u16(i) !== 1 || u16(i+14) !== 16) throw Error('wav')
      channels = u16(i+2)
      rate = u32(i+4)
      if (![1,2].includes(channels) || rate < 8000 || rate > 96000) throw Error('wav')
    }
    if (key === 'data' && channels) {
      const frames = len / (channels * 2)
      if (!frames || frames % 1 || frames > rate * 30) throw Error('wav')
      const pcm = new Float32Array(frames)
      for (let n=0; n<frames; n++) {
        for (let c=0; c<channels; c++) {
          pcm[n] += data.getInt16(i, true)/(32768*channels)
          i += 2
        }
      }
      return encode(pcm, rate)
    }
    i += len + (len & 1)
  }
  throw Error('wav')
}

export async function encode(pcm, rate) {
  const frames = Math.min(480000, Math.floor(pcm.length*16000/rate))
  if (!frames) throw Error('wav')
  if (rate !== 16000) {
    const ctx = new OfflineAudioContext(1, frames, 16000)
    const buf = ctx.createBuffer(1, pcm.length, rate)
    buf.copyToChannel(pcm, 0)
    const source = ctx.createBufferSource()
    source.buffer = buf
    source.connect(ctx.destination)
    source.start()
    pcm = (await ctx.startRendering()).getChannelData(0)
  }
  const size = frames*2
  const data = new DataView(new ArrayBuffer(44+size))
  const put = (i,s) => [...s].forEach((c,j)=>data.setUint8(i+j,c.charCodeAt()))
  const u32 = (i,v)=>data.setUint32(i,v,true)
  const u16 = (i,v)=>data.setUint16(i,v,true)
  put(0,'RIFF')
  u32(4,36+size)
  put(8,'WAVEfmt ')
  u32(16,16)
  u16(20,1)
  u16(22,1)
  u32(24,16000)
  u32(28,32000)
  u16(32,2)
  u16(34,16)
  put(36,'data')
  u32(40,size)
  for (let i=0; i<frames; i++) {
    data.setInt16(44+2*i,Math.max(-32768, Math.min(32767, Math.round(pcm[i]*32768))),true)
  }
  return data.buffer
}

// Energy endpointing is a convenience heuristic. Keep the beginning of the
// recording even if the detector misses soft speech. Manual stop is available.
export async function capture({onTick, onPartial, onFinish, signal}) {
  if (!navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode) throw Error('media')
  const ctx = new AudioContext()
  let stream, node, deadline, track
  let closed = false
  function close() {
    closed = true
    clearTimeout(deadline)
    if (track) track.onended = null
    if (node) {
      node.port.onmessage = null
      node.disconnect()
    }
    stream?.getTracks().forEach(t=>t.stop())
    if (ctx.state !== 'closed') ctx.close().catch(()=>{})
    signal.removeEventListener('abort', close)
  }
  signal.addEventListener('abort',close,{once:true})
  try {
    await ctx.resume()
    await ctx.audioWorklet.addModule('/capture.js')
    if (closed) return
    stream = await navigator.mediaDevices.getUserMedia({
      audio: {channelCount:1, noiseSuppression:true, echoCancellation:true}, video:false
    })
    if (closed) { close(); return }
    track = stream.getAudioTracks()[0]
    const rate = ctx.sampleRate
    const buffer = new Float32Array(rate * 30)
    let used = 0, active = 0, lastSound = 0, next = 4
    function finish() {
      if (closed) return
      close()
      onFinish(buffer.subarray(0,used),rate)
    }
    track.onended = finish
    node = new AudioWorkletNode(ctx,'sada-capture',{channelCount:1,channelCountMode:'explicit',numberOfOutputs:0})
    node.port.onmessage = ({data})=>{
      if (closed) return
      const block = data.subarray(0, buffer.length-used)
      buffer.set(block,used)
      used += block.length
      const elapsed = used/rate
      const rms = Math.sqrt(block.reduce((sum,x)=>sum+x*x,0)/block.length)
      if (rms > 0.014) {
        active += block.length / rate
        lastSound = elapsed
      }
      onTick(elapsed,active > 0.15, block)
      if (used === buffer.length || (active > 0.15 && elapsed-lastSound > 1.5)) finish()
      else if (onPartial && elapsed >= next && active > 0.15) {
        next = next === 4 ? 12 : Infinity
        onPartial(buffer.slice(0,used), rate)
      }
    }
    ctx.createMediaStreamSource(stream).connect(node)
    deadline = setTimeout(finish, 30000)
    return finish
  } catch (error) {
    close()
    throw error
  }
}

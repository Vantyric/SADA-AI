import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {encode,readWav} from '../apps/web/audio.js'

for (const name of ['review','demo']) {
  const bytes = await readFile(new URL('../private/'+name+'.wav',import.meta.url))
  assert.ok(bytes.equals(Buffer.from(await readWav(new Blob([bytes])))))
}
const all=Float32Array.from({length:65536},(_,i)=>(i-32768)/32768)
const raw=await encode(all,16000)
const words=new DataView(raw,44)
for(let i=0;i<65536;i++) assert.equal(words.getInt16(i*2,true),i-32768)
await assert.rejects(()=>readWav(new Blob(['broken'])))
assert.equal((await encode(new Float32Array(480100),16000)).byteLength,960044)
console.log('PCM16 exact round-trip, malformed input and duration cap passed')

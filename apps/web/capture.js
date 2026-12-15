// The processor receives the browser's channel downmix. Never connect the
// microphone to the output. Batch PCM into small blocks for the main thread.
class SadaCapture extends AudioWorkletProcessor {
  constructor() {
    super()
    this.block = new Float32Array(1024)
    this.used = 0
  }
  process(inputs) {
    const pcm = inputs[0][0]
    if (pcm) {
      for (const v of pcm) {
        this.block[this.used++] = v
        if (this.used === this.block.length) {
          this.port.postMessage(this.block)
          this.used = 0
        }
      }
    }
    return true
  }
}
registerProcessor("sada-capture", SadaCapture)

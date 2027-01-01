// The worklet emits 100 ms signed little-endian PCM frames.
export function speechPause() {
  let consecutive = 0
  let heard = false
  let quiet = 0
  let peak = 0
  let elapsed = 0

  return frame => {
    const samples = new DataView(frame)
    let power = 0
    for (let i = 0; i < samples.byteLength; i += 2) {
      power += (samples.getInt16(i, true) / 32768) ** 2
    }
    const level = Math.sqrt(power / (samples.byteLength / 2))
    elapsed++
    // Ignore isolated clicks. Follow the speaker's level above a quiet floor.
    peak = Math.max(level, peak * 0.97)
    const threshold = heard ? Math.max(0.006, Math.min(0.04, peak * 0.14)) : 0.012
    if (level >= threshold) {
      if (++consecutive >= 2) heard = true
      quiet = 0
    } else {
      consecutive = 0
      if (heard && ++quiet >= 13) return 'pause'
    }
    if (!heard && elapsed >= 80) return 'empty'
    return 'listening'
  }
}

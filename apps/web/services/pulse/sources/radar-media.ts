/** Accept only official HTTPS YouTube thumbnail URLs for this exact video. */
export function trustedRadarThumbnail(value: unknown, videoId: string): string | undefined {
  if (typeof value !== 'string' || !/^[A-Za-z0-9_-]{11}$/.test(videoId)) return undefined
  try {
    const url = new URL(value)
    if (url.protocol !== 'https:' || url.hostname !== 'i.ytimg.com' || url.port || url.username || url.password || url.search || url.hash) return undefined
    if (!new RegExp('^/vi(?:_webp)?/'+videoId.replace(/[-]/g,'\\-')+'/(?:default|mqdefault|hqdefault|sddefault|maxresdefault)\\.(?:jpg|webp)$').test(url.pathname)) return undefined
    return url.href
  } catch { return undefined }
}

export function radarDuration(value: unknown): string | undefined {
  if (typeof value !== 'string') return undefined
  const parts = /^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$/.exec(value)
  if (!parts || !parts.slice(1).some(Boolean)) return undefined
  const total = Number(parts[1] ?? 0)*3600 + Number(parts[2] ?? 0)*60 + Number(parts[3] ?? 0)
  if (!Number.isSafeInteger(total) || total <= 0) return undefined
  const h=Math.floor(total/3600), m=Math.floor(total%3600/60), s=total%60
  return h ? h+':'+String(m).padStart(2,'0')+':'+String(s).padStart(2,'0') : m+':'+String(s).padStart(2,'0')
}

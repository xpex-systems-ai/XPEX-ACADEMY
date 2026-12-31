import 'server-only'
import { collectRadarVideos, radarFallback, type RadarFeed, type ApiItem, type Requester } from './radar-youtube-core'
export function makeRadarRequester(apiKey: string): Requester {
  const deadline=Date.now()+12000
  return async (resource, params) => {
    if (Date.now()>=deadline) throw new Error('YOUTUBE_DEADLINE')
    const u=new URL('https://www.googleapis.com/youtube/v3/'+resource)
    for (const [k,v] of Object.entries(params)) u.searchParams.set(k,v)
    const response=await fetch(u, {headers:{'Accept':'application/json','X-Goog-Api-Key':apiKey}, signal:AbortSignal.timeout(Math.max(1,Math.min(3500,deadline-Date.now()))),cache:'no-store'})
    if (!response.ok) throw new Error('YOUTUBE_HTTP_'+response.status)
    const data: unknown=await response.json()
    if (!data || typeof data!=='object' || !('items' in data) || !Array.isArray(data.items)) throw new Error('YOUTUBE_INVALID_RESPONSE')
    return data.items as ApiItem[]
  }
}

// Per-process cache and single flight; no key or external user identifiers returned.
let stored: { expires: number; feed: RadarFeed } | undefined
let pending: Promise<RadarFeed> | undefined
export async function getRadarFeed(): Promise<RadarFeed> {
  const key=process.env.YOUTUBE_API_KEY?.trim()
  if (process.env.RADAR_YOUTUBE_ENABLED !== 'true' || !key) return radarFallback()
  if (stored && stored.expires>Date.now()) return stored.feed
  if (!pending) pending=(async()=>{
    try {
      const feed=await collectRadarVideos(makeRadarRequester(key),new Date().toISOString())
      stored={feed,expires:Date.now()+6*60*60*1000}
      return feed
    } catch {
      const feed=radarFallback('unavailable')
      stored={feed,expires:Date.now()+15*60*1000}
      return feed
    } finally { pending=undefined }
  })()
  return pending
}

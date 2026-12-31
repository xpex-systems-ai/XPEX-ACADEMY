import type { PulseVideoItem } from '@/types/pulse'
import { trustedRadarThumbnail, radarDuration } from './radar-media'
import { RADAR_CHANNELS } from './radar-channels'
import { PUBLIC_PULSE_VIDEOS } from './public-curation'

export type RadarFeed = {
  videos: PulseVideoItem[]
  state: 'curated' | 'synced' | 'unavailable'
  checkedAt: string | null
  liveCount: number
  candidateCount: number
  channelsChecked: number
  channelsExpected: number
}

export type ApiItem = {
  id?: string
  snippet?: { title?: string; description?: string; channelId?: string; channelTitle?: string; publishedAt?: string; resourceId?: { videoId?: string }; thumbnails?: Record<string, { url?: string }> }
  status?: { privacyStatus?: string; embeddable?: boolean; madeForKids?: boolean }
  contentDetails?: { duration?: string; relatedPlaylists?: { uploads?: string }; contentRating?: { ytRating?: string } }
}
export type Requester = (_resource: 'channels' | 'playlistItems' | 'videos', _params: Record<string, string>) => Promise<ApiItem[]>
const validVideoId = /^[A-Za-z0-9_-]{11}$/
// Public promotion requires editorial review of each video; candidates are not exposed.
export const RADAR_REVIEWED_RECENT_IDS: readonly string[] = []
const approvedIds = new Set<string>(RADAR_CHANNELS.map(c => c.id))
const topic = /\b(ai|ia|llms?|gpt|gemini|rag|agents?|agentes?|robotics?|rob[oó]tica|automation|automa[cç][aã]o|coding|programming|programa[cç][aã]o|machine learning|deep learning|intelig[eê]ncia artificial|artificial intelligence|neural|software|technology|tecnologia|python|typescript|javascript)\b/i
const ageRestricted = (video: ApiItem) => video.contentDetails?.contentRating?.ytRating === 'ytAgeRestricted'
function officialMedia(video: ApiItem, id: string, fallback?: string) {
  const thumbs = video.snippet?.thumbnails
  const thumbnailUrl = ['maxres','standard','medium','high','default'].map(size => trustedRadarThumbnail(thumbs?.[size]?.url,id)).find(Boolean) ?? trustedRadarThumbnail(fallback,id)
  return { thumbnailUrl, durationLabel: radarDuration(video.contentDetails?.duration) }
}
const publicVideo = (video: ApiItem) => video.status?.privacyStatus === 'public' && !ageRestricted(video)
export const canEmbedRadarVideo = (video: ApiItem) => publicVideo(video) && video.status?.embeddable === true && video.status?.madeForKids === false
export const radarFallback = (state: RadarFeed['state'] = 'curated'): RadarFeed => ({ videos: PUBLIC_PULSE_VIDEOS, state, checkedAt: null, liveCount: 0, candidateCount: 0, channelsChecked: 0, channelsExpected: RADAR_CHANNELS.length })

export async function collectRadarVideos(request: Requester, now: string, reviewedIds: readonly string[] = RADAR_REVIEWED_RECENT_IDS): Promise<RadarFeed> {
  const channels = await request('channels', { part: 'contentDetails', id: RADAR_CHANNELS.map(c => c.id).join(','), maxResults: '50' })
  const uploads = channels.filter(c => c.id && approvedIds.has(c.id)).map(c => c.contentDetails?.relatedPlaylists?.uploads).filter((id): id is string => typeof id === 'string' && /^UU[A-Za-z0-9_-]{22}$/.test(id))
  if (uploads.length === 0) throw new Error('NO_CHANNELS')
  const candidates = new Set<string>()
  let channelsChecked = 0
  // Three simultaneous calls at most, fixed allowlist, no visitor-supplied search.
  for (let i=0; i<uploads.length; i+=3) {
    const groups = await Promise.allSettled(uploads.slice(i,i+3).map(playlistId => request('playlistItems', { part:'snippet', playlistId, maxResults:'5' })))
    for (const group of groups) if (group.status === 'fulfilled') {
      channelsChecked++
      for (const item of group.value) {
      const id = item.snippet?.resourceId?.videoId
      if (id && validVideoId.test(id) && topic.test(item.snippet?.title ?? '')) candidates.add(id)
      }
    }
  }
  const ids = [...new Set([...PUBLIC_PULSE_VIDEOS.map(v=>v.youtubeId),...candidates])].slice(0,60)
  const verified = new Map<string, ApiItem>()
  for (let i=0;i<ids.length;i+=50) for (const item of await request('videos', {part:'snippet,status,contentDetails',id:ids.slice(i,i+50).join(',')})) {
    if (item.id && validVideoId.test(item.id) && ids.includes(item.id)) verified.set(item.id,item)
  }
  const curated = PUBLIC_PULSE_VIDEOS.flatMap(v => {
    const meta=verified.get(v.youtubeId)
    // Unavailable or restricted items are omitted after an actual metadata check.
    if (!meta || !publicVideo(meta)) return []
    return [{...v, ...officialMedia(meta, v.youtubeId, v.thumbnailUrl), youtubeEmbedAllowed: canEmbedRadarVideo(meta)}]
  })
  const already = new Set(PUBLIC_PULSE_VIDEOS.map(v=>v.youtubeId))
  const recent: PulseVideoItem[] = []
  const reviewed = new Set(reviewedIds)
  let candidateCount = 0
  for (const [id,meta] of verified) {
    const s=meta.snippet
    if (already.has(id) || !candidates.has(id) || !s?.channelId || !approvedIds.has(s.channelId) || !publicVideo(meta) || !s.title || !topic.test(s.title)) continue
    const date=Date.parse(s.publishedAt ?? '')
    if (!Number.isFinite(date)) continue
    if (!reviewed.has(id)) { candidateCount++; continue }
    recent.push({id:'yt-radar-'+id, title:s.title.slice(0,180), description:'Publicação recente de canal selecionado. Confira o conteúdo e a data no YouTube.', category:'videos', label:'Atualizado', publishedAt:new Date(date).toISOString(), url:'https://www.youtube.com/watch?v='+id, youtubeId:id, channelName:s.channelTitle?.slice(0,100) || RADAR_CHANNELS.find(c=>c.id===s.channelId)!.name, source:'YouTube / '+(s.channelTitle?.slice(0,100) || 'Canal selecionado'), ...officialMedia(meta,id), youtubeEmbedAllowed:canEmbedRadarVideo(meta)})
  }
  recent.sort((a,b)=>(b.publishedAt ?? '').localeCompare(a.publishedAt ?? ''))
  const newest=recent.slice(0,18)
  if (!curated.length && !newest.length) throw new Error('NO_VERIFIED_VIDEOS')
  return {videos:[...curated,...newest],state:'synced',checkedAt:now,liveCount:newest.length,candidateCount,channelsChecked,channelsExpected:RADAR_CHANNELS.length}
}


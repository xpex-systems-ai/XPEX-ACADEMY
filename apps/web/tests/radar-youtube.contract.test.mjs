import { test } from 'node:test'
import assert from 'node:assert/strict'
import { collectRadarVideos, canEmbedRadarVideo, radarFallback } from '../services/pulse/sources/radar-youtube-core.ts'
import { trustedRadarThumbnail, radarDuration } from '../services/pulse/sources/radar-media.ts'
import { RADAR_CHANNELS } from '../services/pulse/sources/radar-channels.ts'
const channel=RADAR_CHANNELS[0].id
const playlist='UU'+channel.slice(2)
const publicStatus={privacyStatus:'public',embeddable:true,madeForKids:false}
const base={snippet:{title:'Agentic AI development',channelId:channel,channelTitle:'OpenAI',publishedAt:'2026-12-29T00:00:00Z',thumbnails:{medium:{url:'https://i.ytimg.com/vi/abcdefghijk/mqdefault.jpg'}}},status:publicStatus,contentDetails:{duration:'PT13M5S'}}
test('status gating refuses unknown, made-for-kids, age-restricted, private and disabled embeds',()=>{
  assert.equal(canEmbedRadarVideo(base),true)
  for(const status of [{privacyStatus:'public',embeddable:true},{...publicStatus,madeForKids:true},{...publicStatus,privacyStatus:'private'},{...publicStatus,embeddable:false}])assert.equal(canEmbedRadarVideo({...base,status}),false)
  assert.equal(canEmbedRadarVideo({...base,contentDetails:{contentRating:{ytRating:'ytAgeRestricted'}}}),false)
})
test('fixed channel allowlist, official ids, topical filter and metadata checks keep feed honest',async()=>{
  const hit='abcdefghijk',bad='bcdefghijkl',kid='cdefghijklm',privateId='defghijklmn',irrelevant='efghijklmno'
  const calls=[]
  const requester=async(resource,params)=>{
    calls.push([resource,params])
    if(resource==='videos') assert.equal('maxResults' in params,false, 'videos.list with id disallows maxResults')
    if(resource==='channels')return [{id:channel,contentDetails:{relatedPlaylists:{uploads:playlist}}},{id:'UCunapprovedxxxxxxxxxxxx',contentDetails:{relatedPlaylists:{uploads:'UUunapprovedxxxxxxxxxxxx'}}}]
    if(resource==='playlistItems')return [hit,bad,kid,privateId,irrelevant].map(id=>({snippet:{title:id===irrelevant?'Travel to the beach':'AI agents',resourceId:{videoId:id}}}))
    return [{...base,id:hit},{...base,id:bad,snippet:{...base.snippet,channelId:'unknown'}},{...base,id:kid,status:{...publicStatus,madeForKids:true}},{...base,id:privateId,status:{...publicStatus,privacyStatus:'private'}},{...base,id:irrelevant},{...base,id:'wjZofJX0v4M'}]
  }
  const result=await collectRadarVideos(requester,'2026-12-30T00:00:00Z',[hit,kid])
  assert.equal(result.state,'synced')
  assert.equal(result.liveCount,2)
  assert.equal(result.channelsChecked,1)
  const unreviewed=await collectRadarVideos(requester,'2026-12-30T00:00:00Z',[])
  assert.equal(unreviewed.liveCount,0)
  assert.equal(unreviewed.candidateCount,2)
  assert.ok(!unreviewed.videos.some(v=>v.youtubeId===hit))
  assert.equal(result.videos.some(v=>v.youtubeId===bad),false)
  assert.equal(result.videos.some(v=>v.youtubeId===privateId),false)
  assert.equal(result.videos.some(v=>v.youtubeId===irrelevant),false)
  assert.equal(result.videos.find(v=>v.youtubeId===kid)?.youtubeEmbedAllowed,false)
  assert.equal(result.videos.find(v=>v.youtubeId===hit)?.youtubeEmbedAllowed,true)
  assert.equal(result.videos.find(v=>v.youtubeId===hit)?.thumbnailUrl,'https://i.ytimg.com/vi/abcdefghijk/mqdefault.jpg')
  assert.equal(result.videos.find(v=>v.youtubeId===hit)?.durationLabel,'13:05')
  assert.equal(calls.filter(x=>x[0]==='playlistItems').length,2)
  assert.equal(calls[0][1].id.split(',').length,9)
  assert.ok(result.videos.every(v=>v.viewsCountLabel===undefined))
})
test('no key and degraded source fallback: curated only, no embeds',()=>{
  const result=radarFallback('unavailable')
  assert.equal(result.videos.length,15)
  assert.equal(result.liveCount,0)
  assert.equal(result.checkedAt,null)
  assert.ok(result.videos.every(v=>!v.youtubeEmbedAllowed))
  assert.ok(result.videos.every(v=>trustedRadarThumbnail(v.thumbnailUrl,v.youtubeId)))
})
test('no verified channels is a real failure rather than fabricated live feed',async()=>{
  await assert.rejects(()=>collectRadarVideos(async()=>[],new Date().toISOString()),/NO_CHANNELS/)
})

test('official covers are video-bound; malformed and cross-origin images are rejected',()=>{
  const id='abcdefghijk',base='https://i.ytimg.com/vi/'+id+'/hqdefault.jpg'
  assert.equal(trustedRadarThumbnail(base,id),base)
  for(const url of [base.replace('https:','http:'),base.replace('i.ytimg.com','i.ytimg.com.evil.test'),base.replace('abcdefghijk','bcdefghijkl'),base+'?tracking=1',base.replace('i.ytimg.com','evil.test@i.ytimg.com'),'javascript:alert(1)'])assert.equal(trustedRadarThumbnail(url,id),undefined)
  assert.equal(radarDuration('PT1H2M3S'),'1:02:03')
  assert.equal(radarDuration('PT42S'),'0:42')
  assert.equal(radarDuration('bad'),undefined)
})

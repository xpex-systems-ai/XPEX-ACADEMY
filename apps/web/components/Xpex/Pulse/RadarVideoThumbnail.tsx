'use client'
import React, { useState } from 'react'
import type { PulseVideoItem } from '@/types/pulse'
import { trustedRadarThumbnail } from '@services/pulse/sources/radar-media'

/** Load only the official image from YouTube's CDN; never proxy, cache, or reupload it. */
export function RadarVideoThumbnail({ video }: { video: PulseVideoItem }) {
  const url=trustedRadarThumbnail(video.thumbnailUrl,video.youtubeId)
  const [failed,setFailed]=useState<string | null>(null)
  if (!url || failed===url) return <span className="radar-cover-fallback" aria-hidden="true">▶</span>
  return <img className="radar-original-cover" src={url} alt="" aria-hidden="true" loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={()=>setFailed(url)} />
}

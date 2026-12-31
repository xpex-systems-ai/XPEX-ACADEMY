import type { Metadata } from 'next'
import { getRadarFeed } from '@services/pulse/sources/radar-youtube'
import { PulsePublicHome } from '@components/Xpex/Pulse/PulsePublicHome'

export const metadata: Metadata = {
  title: 'XPeX Radar — Inteligência artificial e tecnologia | XPeX Academy',
  description: 'Vídeos, notícias e tecnologias de inteligência artificial com fontes verificadas, sem cadastro.',
}

export const dynamic = 'force-dynamic'
export default async function PublicPulsePage() {
  const feed = await getRadarFeed()
  return <PulsePublicHome videos={feed.videos} feedState={feed.state} checkedAt={feed.checkedAt} liveCount={feed.liveCount} candidateCount={feed.candidateCount} channelsChecked={feed.channelsChecked} channelsExpected={feed.channelsExpected} />
}

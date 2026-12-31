import { test } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
const root = new URL('../', import.meta.url)
const read = path => fs.readFileSync(new URL(path, root), 'utf8')
test('public route uses guest-only component and exact privilege boundary', () => {
  const proxy = read('proxy.ts')
  const paths = read('lib/proxyPaths.ts')
  const page = read('app/xpex/pulse/public/page.tsx')
  assert.match(paths, /return pathname === '\/xpex\/pulse\/public'/)
  assert.ok(proxy.indexOf('if (isPublicPulsePath(pathname))') < proxy.indexOf('const instance = await getInstanceInfo()'))
  assert.ok(proxy.includes("if (pathname === '/xpex' || pathname.startsWith('/xpex/'))"))
  assert.ok(page.includes('<PulsePublicHome videos={feed.videos}'))
  assert.ok(!page.includes('getServerSession'))
})
test('the original private Pulse and live feed retain student role checks', () => {
  assert.ok(read('app/xpex/pulse/page.tsx').includes('getAuthorizedStudentLearning'))
  assert.ok(read('app/xpex/pulse/feed/route.ts').includes('getAuthorizedStudentLearning'))
})
test('public original components share the player, queue, cards, news, radar and CSS without private APIs', () => {
  const home=read('components/Xpex/Pulse/PulsePublicHome.tsx')
  for (const name of ['PulseHero','PulseMainPlayer','PulseVideoQueue','PulseCuratedVideos','PulseNewsBlock','PulseTrendsBlock','PulseTechBlock','PulseRadarBlock','PulseResourceGrid']) assert.ok(home.includes('<'+name),name)
  for (const forbidden of ['accessToken','PulseStudentProgressCard','PulseXaraBlock','fetch(','localStorage','trackXpexEvent','getServerSession','/xpex/pulse/feed']) assert.ok(!home.includes(forbidden),forbidden)
  assert.ok(home.includes("import './pulse.css'"))
  assert.ok(home.includes('publicMode'))
  assert.ok(read('components/Xpex/Pulse/PulseMainPlayer.tsx').includes('{publicMode ? ('))
})
test('editorial content is attributed and lacks fabricated metrics or credentials', () => {
  const data = read('services/pulse/sources/public-curation.ts')
  assert.equal((data.match(/"youtubeId": "[A-Za-z0-9_-]{11}"/g)||[]).length,15)
  assert.equal((data.match(/https:\/\/www.youtube.com\/watch\?v=/g)||[]).length,15)
  for(const forbidden of ['"viewsCountLabel"','"interestPercentage"','"interestScore"','"growthRateLabel"','Bearer ','academy-lab','"publishedRelative"'])assert.ok(!data.includes(forbidden),forbidden)
  assert.ok(data.includes('Curado'))
})

test('guest Pulse never mounts global authentication, analytics or task providers', () => {
  const providers = read('components/Providers.tsx')
  assert.ok(providers.includes("if (isPublicPulsePath(pathname ?? '')) return <>{children}</>"))
  assert.ok(providers.indexOf("if (isPublicPulsePath(pathname ?? ''))") < providers.indexOf('return <AuthenticatedProviders>'))
  for (const name of ['SessionProvider','AuthFetchInterceptor','LHSessionProvider','PostHogProvider','BackgroundTasksProvider','QueryClientProvider']) {
    assert.ok(providers.indexOf('<'+name) > providers.indexOf('function AuthenticatedProviders'), name)
  }
})


test('Academy landing and student menu use the same canonical public Pulse as SmartBio', () => {
  const landing = read('components/Landings/XpexAcademy/XpexAcademyLanding.tsx')
  const shell = read('components/Xpex/XpexAuthenticatedShell.tsx')
  const home = read('components/Xpex/Pulse/PulsePublicHome.tsx')
  assert.ok(landing.includes('href="/xpex/pulse/public"'))
  assert.ok(shell.includes("label: 'XPeX Radar', icon: Radio, href: '/xpex/pulse/public'"))
  assert.ok(shell.includes("if (href === '/xpex/pulse/public') return ("))
  assert.ok(shell.includes('<a key={label} href={href}'))
  assert.ok(home.includes('href="/xpex/pulse">↗ Mentoria e progresso do aluno'))
  assert.ok(home.includes('href="/">← Academy'))
})


test('Radar public feed is server-only and uses a bounded official API with a fixed catalogue', () => {
  const wrapper=read('services/pulse/sources/radar-youtube.ts')
  const core=read('services/pulse/sources/radar-youtube-core.ts')
  assert.ok(wrapper.includes("import 'server-only'"))
  assert.ok(wrapper.includes("process.env.RADAR_YOUTUBE_ENABLED !== 'true' || !key"))
  assert.ok(wrapper.includes("'X-Goog-Api-Key':apiKey"))
  assert.ok(wrapper.includes('AbortSignal.timeout(Math.max(1,Math.min(3500,deadline-Date.now())))'))
  assert.ok(wrapper.includes('6*60*60*1000'))
  assert.ok(wrapper.includes('if (!pending)'))
  assert.ok(core.includes('approvedIds.has(s.channelId)'))
  assert.ok(core.includes('if (!reviewed.has(id)) { candidateCount++; continue }'))
  assert.ok(core.includes('video.status?.madeForKids === false'))
  assert.ok(core.includes("video.status?.embeddable === true"))
  const player=read('components/Xpex/Pulse/PulseMainPlayer.tsx')
  assert.ok(player.includes('embedReady && activated ? <iframe'))
  assert.ok(player.includes('autoplay=0'))
  assert.ok(player.includes('onClick={() => setActivated(true)}'))
  assert.ok(!read('components/Xpex/Pulse/PulsePublicHome.tsx').includes('YOUTUBE_API_KEY'))
})

test('every public surface uses original covers with lazy loading and no referrer',()=>{
  const data=read('services/pulse/sources/public-curation.ts')
  assert.equal((data.match(/https:\/\/i\.ytimg\.com\/vi\/[A-Za-z0-9_-]{11}\/hqdefault\.jpg/g)||[]).length,15)
  const thumb=read('components/Xpex/Pulse/RadarVideoThumbnail.tsx')
  assert.ok(thumb.includes('trustedRadarThumbnail(video.thumbnailUrl,video.youtubeId)'))
  assert.ok(thumb.includes('loading="lazy"'))
  assert.ok(thumb.includes('referrerPolicy="no-referrer"'))
  assert.ok(thumb.includes('onError'))
  for (const component of ['PulsePublicHome','PulseCuratedVideos','PulseVideoQueue','PulseMainPlayer']) assert.ok(read('components/Xpex/Pulse/'+component+'.tsx').includes('<RadarVideoThumbnail'),component)
})

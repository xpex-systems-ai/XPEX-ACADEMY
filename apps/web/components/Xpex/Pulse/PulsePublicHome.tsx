'use client'

import React, { useMemo, useState } from 'react'
import { PulseHero } from './PulseHero'
import { PulseMainPlayer } from './PulseMainPlayer'
import { PulseVideoQueue } from './PulseVideoQueue'
import { PulseCuratedVideos } from './PulseCuratedVideos'
import { PulseNewsBlock } from './PulseNewsBlock'
import { PulseTrendsBlock } from './PulseTrendsBlock'
import { PulseTechBlock } from './PulseTechBlock'
import { PulseRadarBlock } from './PulseRadarBlock'
import { PulseResourceGrid } from './PulseResourceGrid'
import { RadarVideoThumbnail } from './RadarVideoThumbnail'
import type { PulseItem, PulseVideoItem, PulseCategory } from '@/types/pulse'
import {
  PUBLIC_PULSE_NEWS, PUBLIC_PULSE_TRENDS,
  PUBLIC_PULSE_TECH, PUBLIC_PULSE_RADAR, PUBLIC_PULSE_RESOURCES,
} from '@services/pulse/sources/public-curation'
import { RADAR_CHANNELS } from '@services/pulse/sources/radar-channels'
import './pulse.css'

const categories: { id: PulseCategory; label: string }[] = [
  { id: 'all', label: 'Todos' }, { id: 'videos', label: 'Vídeos de IA' },
  { id: 'news', label: 'Notícias e fontes' }, { id: 'trends', label: 'Tendências' },
  { id: 'tech', label: 'Tecnologias' }, { id: 'radar', label: 'Radar XPeX' },
]
const normalize = (value: string) => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim()

type RadarProps = { videos: PulseVideoItem[]; feedState: 'curated' | 'synced' | 'unavailable'; checkedAt: string | null; liveCount: number; candidateCount: number; channelsChecked: number; channelsExpected: number }
export function PulsePublicHome({ videos, feedState, checkedAt, liveCount, candidateCount, channelsChecked, channelsExpected }: RadarProps) {
  const [selected, setSelected] = useState<PulseVideoItem | null>(videos[0] ?? null)
  const items: PulseItem[] = useMemo(() => [...videos, ...PUBLIC_PULSE_NEWS, ...PUBLIC_PULSE_TRENDS, ...PUBLIC_PULSE_TECH, ...PUBLIC_PULSE_RADAR], [videos])
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState<PulseCategory>('all')
  const results = useMemo(() => {
    const words = normalize(query).split(/\s+/).filter(Boolean)
    return items.filter(item => (category === 'all' || item.category === category) &&
      words.every(word => normalize([item.title, item.description, item.source ?? ''].join(' ')).includes(word)))
  }, [query, category, items])
  const showResults = query.trim().length > 0 || category !== 'all'
  function selectVideo(video: PulseVideoItem) {
    setSelected(video)
    setQuery('')
    setCategory('all')
    requestAnimationFrame(() => document.getElementById('pulse-main-player')?.scrollIntoView({ block: 'start', behavior: 'smooth' }))
  }

  return (
    <div className="pulse-public-layout">
      <a className="pulse-public-skip" href="#pulse-public-main">Pular conteúdo</a>
      <aside className="pulse-public-sidebar" aria-label="Navegação XPeX Radar">
        <a className="pulse-public-brand" href="/xpex/pulse/public">
          <span aria-hidden="true" className="pulse-public-brand-mark">X</span>
          <span><strong>XPeX RADAR</strong><small>XPeX ACADEMY AI</small></span>
        </a>
        <p>DESCOBERTA DE IA</p>
        <nav>
          <a className="is-active" href="#pulse-public-main">⌁ XPeX Radar</a>
          <a href="#pulse-main-player">▷ Vídeos</a>
          <a href="#pulse-curated-videos">▦ Curadoria</a>
          <a href="#radar-channels">◎ Canais do YouTube</a>
          <a href="#pulse-public-news">◉ Radar e notícias</a>
          <a href="#pulse-public-resources">✦ Recursos</a>
          <a href="/xpex/pulse">↗ Mentoria e progresso do aluno</a>
        </nav>
        <a className="pulse-public-back" href="/">← Academy</a>
        <a className="pulse-public-back" href="https://xpex-smartbio.onrender.com/">← SmartBio</a>
        <div className="pulse-public-legal"><span>XPeX Academy AI</span><a href="https://github.com/xpex-systems-ai/XPEX-ACADEMY/blob/feat/xpex-pulse-public-native-20261230/LICENSE">Licença AGPL-3.0</a><a href="https://github.com/xpex-systems-ai/XPEX-ACADEMY/tree/feat/xpex-pulse-public-native-20261230">Código-fonte correspondente</a></div>
      </aside>
      <main className="pulse-container pulse-public-main" id="pulse-public-main">
        <div className="pulse-public-top"><span>EDIÇÃO PÚBLICA · SEM CADASTRO</span><a className="pulse-label-badge" href="/xpex/pulse">Minha área de aluno ↗</a></div>
        <PulseHero publicMode />
        <p className="pulse-public-disclosure">{feedState === 'synced' ? 'YouTube: metadados consultados na API oficial em '+checkedAt+' · '+channelsChecked+'/'+channelsExpected+' canais consultados · '+liveCount+' vídeos recentes revisados · '+candidateCount+' candidatos aguardando curadoria.' : feedState === 'unavailable' ? 'Atualização automática indisponível neste momento. Exibindo curadoria verificada.' : 'Curadoria editorial verificada · Atualização automática aguarda conexão oficial do YouTube.'} Capas carregadas diretamente do YouTube: seu navegador envia informações de conexão (como IP) ao Google. O player só carrega após seu clique. Sem métricas inventadas ou serviços de IA públicos.</p>

        <nav className="pulse-toolbar" id="pulse-toolbar" aria-label="Filtros e Busca do XPeX Radar">
          <div className="pulse-search-box">
            <label htmlFor="pulse-search-input" className="sr-only">Busque conteúdos no XPeX Radar</label>
            <div className="pulse-search-icon" aria-hidden="true">⌕</div>
            <input id="pulse-search-input" type="search" className="pulse-search-input" placeholder="Busque vídeos, notícias, tecnologias, criadores, temas..." value={query} onChange={e => setQuery(e.target.value)} autoComplete="off" aria-label="Campo de busca de conteúdos no Radar" />
          </div>
          <div className="pulse-categories-rail" role="group" aria-label="Categorias de conteúdo">
            {categories.map(cat => <button key={cat.id} type="button" aria-pressed={category === cat.id} className={`pulse-category-pill ${category === cat.id ? 'is-active' : ''}`} onClick={() => setCategory(cat.id)}><span>{cat.label}</span><span className="pulse-category-count" aria-hidden="true">{cat.id === 'all' ? items.length : items.filter(item => item.category === cat.id).length}</span></button>)}
          </div>
        </nav>
        {showResults ? (
          <section className="pulse-search-results" aria-label="Resultados da busca">
            <div className="pulse-results-header"><h2 className="pulse-results-title">Recursos encontrados</h2><span role="status" className="pulse-results-count">{results.length} itens</span></div>
            {results.length === 0 ? <div className="pulse-empty-state">Nenhum resultado. Experimente outro tema.</div> : <div className="pulse-results-grid">{results.map(item => (
              <article key={item.id} className="pulse-result-card">
                {item.category === "videos" && <div className="radar-search-cover radar-cover-frame"><RadarVideoThumbnail video={item as PulseVideoItem}/></div>}
                <span className="pulse-label-badge">{item.label}</span><h3 className="pulse-result-title">{item.title}</h3><p className="pulse-result-desc">{item.description}</p><span className="pulse-result-source">{item.source}</span>
                {item.category === 'videos' ? <button className="pulse-action-btn-primary" type="button" onClick={() => selectVideo(item as PulseVideoItem)}>Selecionar vídeo</button> : item.url && <a className="pulse-action-link" href={item.url} target="_blank" rel="noopener noreferrer">Abrir fonte ↗</a>}
              </article>
            ))}</div>}
          </section>
        ) : (
          <>
            <section className="pulse-main-stage-grid" aria-label="Área Principal de Reprodução">
              <div className="pulse-stage-left-col"><PulseMainPlayer key={selected?.id ?? "empty"} activeVideo={selected} publicMode /></div>
              <div className="pulse-stage-right-col"><PulseVideoQueue videos={videos} activeVideoId={selected?.id ?? ""} onSelectVideo={selectVideo} publicMode /></div>
            </section>
            <PulseCuratedVideos items={videos.filter(v => v.label === 'Curado')} label="Curado" onSelectVideo={selectVideo} publicMode />
            {liveCount > 0 && <PulseCuratedVideos items={videos.filter(v => v.label === 'Atualizado')} label="Atualizado" onSelectVideo={selectVideo} publicMode recent />}
            <section id="radar-channels" className="pulse-curated-section" aria-label="Canais selecionados no YouTube">
              <div className="pulse-section-header"><div className="pulse-section-title-group"><h3 className="pulse-section-title">CANAIS DO YOUTUBE</h3><p className="pulse-section-subtitle">Fontes internacionais e brasileiras escolhidas pela relevância educacional. Abra os canais originais e explore suas publicações.</p></div><span className="pulse-label-badge">{RADAR_CHANNELS.length} canais</span></div>
              <div className="pulse-results-grid">{RADAR_CHANNELS.map(channel => <article className="pulse-result-card" key={channel.id}><span className="pulse-label-badge">YouTube · {channel.language}</span><h4 className="pulse-result-title">{channel.name}</h4><p className="pulse-result-desc">{channel.focus}</p><a className="pulse-action-link" href={channel.url} target="_blank" rel="noopener noreferrer">Abrir canal original ↗</a></article>)}</div>
            </section>
            <section className="pulse-tri-column-grid" id="pulse-public-news" aria-label="Central de Notícias, Tendências e Tecnologias">
              <div className="pulse-tri-col"><PulseNewsBlock items={PUBLIC_PULSE_NEWS} label="Curado" publicMode /></div>
              <div className="pulse-tri-col"><PulseTrendsBlock items={PUBLIC_PULSE_TRENDS} label="Curado" /></div>
              <div className="pulse-tri-col"><PulseTechBlock items={PUBLIC_PULSE_TECH} label="Curado" /></div>
            </section>
            <section className="pulse-dual-bottom-grid" aria-label="Radar XPeX e acesso do aluno">
              <div className="pulse-dual-col"><PulseRadarBlock items={PUBLIC_PULSE_RADAR} label="Curado" publicMode /></div>
              <div className="pulse-dual-col pulse-public-student"><div className="pulse-panel-header"><div className="pulse-panel-title-wrap"><span className="pulse-panel-accent-tag">COPILOT PEDAGÓGICO</span><h3 className="pulse-panel-title">APRENDA COM XARA</h3></div><span className="pulse-label-badge">Área protegida</span></div><p>O progresso acadêmico, a mentoria XARA, avaliações e certificados continuam reservados aos alunos autorizados. Explore a curadoria sem autenticação.</p><a className="pulse-action-btn-primary" href="/xpex/pulse">Abrir mentoria do aluno ↗</a></div>
            </section>
            <div id="pulse-public-resources"><PulseResourceGrid cards={PUBLIC_PULSE_RESOURCES} publicMode /></div>
          </>
        )}
        <footer className="pulse-footer-tagline"><p>Mais conhecimento. Mais oportunidades. Um futuro real.</p><p>Referências externas, sem afiliação ou parceria implícita.</p><p><a href="https://www.youtube.com/t/terms" target="_blank" rel="noopener noreferrer">Termos do YouTube</a> · <a href="https://policies.google.com/privacy" target="_blank" rel="noopener noreferrer">Privacidade Google</a></p></footer>
      </main>
    </div>
  )
}

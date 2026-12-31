import type { Metadata } from 'next'
import { PulsePublicHome } from '@components/Xpex/Pulse/PulsePublicHome'

export const metadata: Metadata = {
  title: 'XPeX Pulse — Central pública de descoberta | XPeX Academy',
  description: 'Vídeos, notícias e tecnologias de inteligência artificial com fontes verificadas, sem cadastro.',
}

export default function PublicPulsePage() {
  return <PulsePublicHome />
}

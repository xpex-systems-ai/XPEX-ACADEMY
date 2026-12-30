import type { PoloBranding } from './polo-branding'

/**
 * Repository-backed visual defaults for polos whose runtime OrganizationConfig
 * has not yet been populated. Runtime/persisted branding always wins.
 *
 * Keep this file declarative: no role, auth, enrollment or KPI logic belongs here.
 */
export const poloBrandingPresets: Record<string, Partial<PoloBranding>> = {
  default: {
    logo: '/xpex/polos/kelle-digital-lab/logo-horizontal-v2.svg',
    hero_image: '/xpex/polos/kelle-digital-lab/hero-official-presentation.png',
    primary_color: '#FF7A00',
    accent_color: '#00D4FF',
    background: '#07111F',
    location: 'Campos Lindos/Marajó-GO',
    coordinator_name: 'Professora Kelle',
    tagline: 'Educação que inspira, tecnologia que transforma!',
    footer_credit: 'Tecnologia XPeX',
  },
  'kelle-digital-lab': {
    organization_name: 'KELLE DIGITAL LAB',
    logo: '/xpex/polos/kelle-digital-lab/logo-horizontal-v2.svg',
    hero_image: '/xpex/polos/kelle-digital-lab/hero-official-presentation.png',
    primary_color: '#FF7A00',
    accent_color: '#00D4FF',
    background: '#07111F',
    location: 'Campos Lindos/Marajó-GO',
    coordinator_name: 'Professora Kelle',
    tagline: 'Educação que inspira, tecnologia que transforma!',
    footer_credit: 'Tecnologia XPeX',
  },
}

export function applyPoloBrandingPreset(slug: string, branding: PoloBranding, centralAcademy = false): PoloBranding {
  // A deployment explicitly dedicated to the Academy may use the canonical
  // tenant without inheriting the historical Kelle reference-polo artwork.
  // Named polo presets and existing deployments remain unchanged.
  if (centralAcademy && slug === 'default') {
    return {
      ...branding,
      central_academy: true,
      tagline: branding.tagline ?? 'Aprenda. Pratique. Construa.',
      footer_credit: branding.footer_credit ?? 'Tecnologia XPeX Academy',
    }
  }
  const preset = poloBrandingPresets[slug]
  if (!preset) return branding

  return {
    ...preset,
    ...Object.fromEntries(Object.entries(branding).filter(([, value]) => value !== undefined)),
    organization_name: branding.organization_name,
  }
}

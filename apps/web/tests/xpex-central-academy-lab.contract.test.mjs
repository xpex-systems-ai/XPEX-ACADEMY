import { describe, expect, test } from 'bun:test'
import { readFileSync } from 'node:fs'
import { applyPoloBrandingPreset } from '../lib/xpex/polo-branding-presets'

const read = path => readFileSync(new URL(`../${path}`, import.meta.url), 'utf8')
const branding = { organization_name: 'XPeX Academy — Laboratório' }

describe('Central Academy learning and branding isolation', () => {
  test('only an explicitly opted-in default tenant skips the Kelle fallback', () => {
    const central = applyPoloBrandingPreset('default', branding, true)
    expect(central.central_academy).toBe(true)
    expect(central.organization_name).toEqual(branding.organization_name)
    expect(central.hero_image).toBeUndefined()
    expect(central.logo).toBeUndefined()
    expect(central.coordinator_name).toBeUndefined()
    expect(applyPoloBrandingPreset('default', branding).hero_image).toContain('kelle-digital-lab')
    expect(applyPoloBrandingPreset('kelle-digital-lab', branding, true).hero_image).toContain('kelle-digital-lab')
    expect(applyPoloBrandingPreset('other-polo', branding, true)).toEqual(branding)
  })
  test('preserves explicitly configured academy artwork and identity', () => {
    const explicit = { ...branding, hero_image: '/academy/hero.png', logo: '/academy/logo.svg', tagline: 'Estude com propósito' }
    const central = applyPoloBrandingPreset('default', explicit, true)
    expect(central.hero_image).toEqual(explicit.hero_image)
    expect(central.logo).toEqual(explicit.logo)
    expect(central.tagline).toEqual(explicit.tagline)
  })
  test('server-only deployment flag is opt-in and the Academy header avoids teacher placeholder', () => {
    const server = read('lib/xpex/polo-branding-server.ts')
    expect(server).toContain("process.env.XPEX_CENTRAL_ACADEMY_BRANDING === '1'")
    const hero = read('components/Xpex/experiences/PoloIdentityHero.tsx')
    const branch = hero.slice(hero.indexOf('if (branding.central_academy)'), hero.indexOf('const primary = branding.primary_color'))
    expect(branch).toContain('Escola de inteligência artificial')
    expect(branch).not.toContain('Foto da professora')
  })
  test('native learning titles have visible dark-shell foreground', () => {
    const css = read('app/orgs/[orgslug]/(withmenu)/xpex-learning-shell.css')
    expect(css).toMatch(/\.xpex-learning-shell h1\.text-gray-950,[\s\S]*?color: #f8fafc !important/)
    expect(css).toContain('.xpex-learning-shell h2.text-gray-950,')
  })
})

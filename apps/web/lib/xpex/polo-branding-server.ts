import { getOrganizationContextInfo } from '@services/organizations/orgs'
import { resolvePoloBranding } from './polo-branding'
import { applyPoloBrandingPreset } from './polo-branding-presets'

export async function getPoloBranding(token: string, slug: string, name?: string) {
  const centralAcademy = process.env.XPEX_CENTRAL_ACADEMY_BRANDING === '1'
  try {
    const organization = await getOrganizationContextInfo(slug, { revalidate: 0 }, token)
    return applyPoloBrandingPreset(slug, resolvePoloBranding(organization, slug, name), centralAcademy)
  } catch {
    return applyPoloBrandingPreset(slug, resolvePoloBranding(null, slug, name), centralAcademy)
  }
}

/** Public, repository-backed visual assets. No user or organization data lives here. */
export function isPublicBrandAsset(pathname: string): boolean {
  return pathname.startsWith('/xpex/polos/')
}

/** Routes owned by the public XpeX beta preview, outside every organization. */
export function isPublicBetaPath(pathname: string): boolean {
  return pathname === '/beta' || pathname.startsWith('/beta/')
}

/** Preserve the existing tenant catch-all path construction in one testable helper. */
export function tenantScopedPath(slug: string, pathname: string): string {
  return `/orgs/${slug}${pathname}`
}

/** Accept only same-origin absolute paths for the post-auth bridge. */
/** Prefer the tenant resolved by middleware for the current request over a stale browser cookie. */
export function authOrgForCurrentRequest(
  forwardedOrg: string | null,
  cookieOrg: string | null,
): string | null {
  const resolved = forwardedOrg?.trim()
  if (resolved) return resolved
  const cookie = cookieOrg?.trim()
  return cookie || null
}

export function safeAuthReturnPath(target: string | null): string {
  if (!target || !target.startsWith('/') || target.startsWith('//') || target.includes('\\')) return '/home'
  try {
    const decoded = decodeURIComponent(target)
    const containsControlCharacter = Array.from(decoded).some((character) => character.charCodeAt(0) <= 0x1f)
    if (decoded.startsWith('//') || decoded.includes('\\') || containsControlCharacter) return '/home'
    return target
  } catch {
    return '/home'
  }
}

/** Exact public Pulse route. Every other /xpex path stays behind auth. */
export function isPublicPulsePath(pathname: string): boolean {
  return pathname === '/xpex/pulse/public'
}

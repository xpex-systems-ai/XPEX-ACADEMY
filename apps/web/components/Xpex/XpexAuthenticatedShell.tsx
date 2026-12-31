'use client'

import { signOut } from '@components/Contexts/AuthContext'
import { Award, Bell, BookOpen, Bot, BrainCircuit, FileText, LayoutDashboard, LogOut, Map, Menu, MessageCircle, Radio, Search, ShieldCheck, Users, X } from 'lucide-react'
import Image from 'next/image'
import Link from 'next/link'
import { usePathname, useRouter } from 'next/navigation'
import { useEffect, useRef, useState, type CSSProperties, type FormEvent, type ReactNode, type RefObject } from 'react'
import { xpexAuthenticatedNavigation } from './xpex-navigation'
import { getUriWithOrg } from '@services/config/config'
import type { XpexPoloAccess } from '@/lib/xpex/access'
import type { PoloBranding } from '@/lib/xpex/polo-branding'
import { canNavigatePolo } from '@/lib/xpex/polo-policy'
import { xpexPoloManagementRoute } from '@/lib/xpexRouteMap'
import type { XpexRole } from './xpex-types'
import './xpex-tokens.css'
import './xpex.css'

const roleLabels: Record<XpexRole, string> = { aluno: 'Aluno', professora: 'Professora', polo: 'Polo' }

type XpexThemeStyle = CSSProperties & Record<`--${string}`, string>

const getPoloThemeStyle = (branding?: PoloBranding): XpexThemeStyle | undefined => {
  if (!branding) return undefined
  const style: XpexThemeStyle = {}

  if (branding.primary_color) {
    style['--xpex-color-brand-secondary'] = branding.primary_color
    style['--xpex-orange'] = branding.primary_color
  }
  if (branding.accent_color) {
    style['--xpex-color-brand-accent'] = branding.accent_color
    style['--xpex-cyan'] = branding.accent_color
    style['--xpex-color-status-info'] = branding.accent_color
  }
  if (branding.background) {
    style['--xpex-color-background-base'] = branding.background
    style['--xpex-background-primary'] = branding.background
  }
  return style
}

export function XpexLegalAttribution() {
  return <footer className="xpex-legal" aria-label="Informações legais"><span>XPeX Academy AI</span><a href="https://github.com/xpex-systems-ai/XPEX-ACADEMY/blob/dev/LICENSE">Licença AGPL-3.0</a><a href="https://github.com/xpex-systems-ai/XPEX-ACADEMY">Código-fonte correspondente</a></footer>
}

function AdminEntry({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname()
  const current = pathname === '/xpex/admin' || pathname.startsWith('/xpex/admin/')
  return <Link href="/xpex/admin" aria-current={current ? 'page' : undefined} onClick={onNavigate} className={`xpex-nav-item ${current ? 'xpex-nav-active' : ''}`}><ShieldCheck aria-hidden="true" size={18}/><span>Painel Admin</span></Link>
}

function StudentNavigation({ organizationSlug, adminAccess = false, onNavigate }: { organizationSlug: string; adminAccess?: boolean; onNavigate?: () => void }) {
  const pathname = usePathname()
  const items = [
    { label: 'Início', icon: LayoutDashboard, href: '/xpex/aluno' },
    { label: 'Meus Cursos', icon: BookOpen, href: '/xpex/courses' },
    { label: 'Trilhas', icon: Map, href: '/xpex/trails' },
    { label: 'Atividades', icon: FileText, href: '/xpex/activities' },
    { label: 'GXEON Copilot', icon: BrainCircuit, href: '/xpex/gxeon', isGxeon: true },
    { label: 'XPeX Radar', icon: Radio, href: '/xpex/pulse/public' },
    { label: 'Laboratório de IA', icon: Bot, href: '/xpex/ai-lab' },
    { label: 'Comunidade', icon: Users, href: '/xpex/community' },
    { label: 'Certificados', icon: Award, href: '/xpex/certificates' },
  ]
  return (
    <nav className="xpex-role-nav" aria-label={`Navegação da área Aluno — ${organizationSlug}`}>
      {items.map(({ label, icon: Icon, href, isGxeon }) => {
        const current = pathname === href || pathname.startsWith(`${href}/`)
        const gxeonClass = isGxeon && current ? 'xpex-nav-gxeon-active' : ''
        if (href === '/xpex/pulse/public') return (
          <a key={label} href={href} onClick={onNavigate} className="xpex-nav-item">
            <Icon aria-hidden="true" size={18} />
            <span>{label}</span>
          </a>
        )
        return (
          <Link
            key={label}
            href={href}
            aria-current={current ? 'page' : undefined}
            onClick={onNavigate}
            className={`xpex-nav-item ${current ? 'xpex-nav-active' : ''} ${gxeonClass}`}
          >
            <Icon aria-hidden="true" size={18} />
            <span>{label}</span>
          </Link>
        )
      })}
      {adminAccess && <AdminEntry onNavigate={onNavigate} />}
    </nav>
  )
}

export function XpexRoleNavigation({ role, organizationSlug, adminAccess = false, adminNavigation = false, poloAccess, onNavigate }: { role: XpexRole; organizationSlug: string; adminAccess?: boolean; adminNavigation?: boolean; poloAccess?: XpexPoloAccess | null; onNavigate?: () => void }) {
  const pathname = usePathname()
  if (role === 'aluno' && !adminNavigation) return <StudentNavigation organizationSlug={organizationSlug} adminAccess={adminAccess} onNavigate={onNavigate}/>

  const destinations: Record<string, string> = adminNavigation
    ? {
        'Visão Geral': '/xpex/admin',
        'Alunos': '/xpex/admin/alunos',
        'Turmas': getUriWithOrg(organizationSlug, '/dash/users/settings/usergroups'),
        'Cursos': getUriWithOrg(organizationSlug, '/dash/courses'),
        'Conteúdos': getUriWithOrg(organizationSlug, '/dash/library'),
        'Relatórios': getUriWithOrg(organizationSlug, '/dash/analytics'),
        'Configurações': getUriWithOrg(organizationSlug, '/dash/org/settings/general'),
      }
    : role === 'polo'
      ? {
          'Visão Geral': '/xpex/polo',
          'Painel de Gestão': xpexPoloManagementRoute(organizationSlug),
          'Alunos': '/xpex/polo/alunos',
          'Turmas': '/xpex/polo/turmas',
          'Cursos': '/xpex/polo/cursos',
          'Trilhas': '/xpex/polo/trilhas',
          'Mentorias': '/xpex/polo/mentorias',
          'Eventos': '/xpex/polo/eventos',
          'Conteúdos': '/xpex/polo/conteudos',
          'Relatórios': '/xpex/polo/relatorios',
          'Certificados': '/xpex/polo/certificados',
          'Recursos': '/xpex/polo/recursos',
          'Configurações': '/xpex/polo/configuracoes',
        }
      : {
          'Visão Geral': '/xpex/professora',
          'Conteúdos': '/xpex/professora#cursos',
          'Atividades': '/xpex/professora#atividades',
        }

  if (role === 'polo' && !adminNavigation && poloAccess?.isTeacher && !poloAccess.isManager) destinations['Cursos'] = '/xpex/polo#cursos'
  const items = xpexAuthenticatedNavigation[role].filter(({ label }) => destinations[label]
    && (adminNavigation || role !== 'polo' || canNavigatePolo(poloAccess, destinations[label])))
  const navigationLabel = adminNavigation ? 'Navegação da área Superadmin' : `Navegação da área ${roleLabels[role]}`
  return <nav className="xpex-role-nav" aria-label={navigationLabel}>{items.map(({ label, icon: Icon }) => { const destination = destinations[label]!; const destinationPath = destination.split('#')[0].split('?')[0]; const homePath = adminNavigation ? '/xpex/admin' : `/xpex/${role}`; const isCurrent = pathname === destinationPath || (destinationPath !== homePath && pathname.startsWith(`${destinationPath}/`)); return <Link key={label} href={destination} aria-current={isCurrent ? 'page' : undefined} onClick={onNavigate} className={`xpex-nav-item ${isCurrent ? 'xpex-nav-active' : ''}`}><Icon aria-hidden="true" size={18}/><span>{label}</span></Link> })}{adminAccess && !adminNavigation && <AdminEntry onNavigate={onNavigate}/>}</nav>
}

export function XpexSidebar({ role, organizationSlug, adminAccess = false, adminNavigation = false, poloAccess, poloBranding, open, close }: { role: XpexRole; organizationSlug: string; adminAccess?: boolean; adminNavigation?: boolean; poloAccess?: XpexPoloAccess | null; poloBranding?: PoloBranding; open: boolean; close: () => void }) {
  const homeHref = adminNavigation ? '/xpex/admin' : `/xpex/${role}`
  const brandedOrganization = !adminNavigation && Boolean(poloBranding) && (role === 'polo' || role === 'aluno')
  const poloMark = brandedOrganization ? (poloBranding!.organization_name.split(/\s+/).filter(Boolean).slice(0, 2).map(word => word[0]).join('').toUpperCase() || 'PO') : 'X'
  return <aside id="xpex-sidebar" aria-label="Menu principal XPeX" className={`xpex-sidebar ${open ? 'is-open' : ''}`}><div className="xpex-brand-row"><Link href={homeHref} className="xpex-brand" aria-label={brandedOrganization ? `${poloBranding!.organization_name} — início` : 'XPeX Academy AI — início'}>{brandedOrganization ? (poloBranding!.logo ? <><Image src={poloBranding!.logo} alt={`Logomarca ${poloBranding!.organization_name}`} width={190} height={68} unoptimized priority className="xpex-polo-sidebar-logo"/><span className="sr-only">{poloBranding!.organization_name}</span></> : <><span aria-hidden="true">{poloMark}</span><strong>{poloBranding!.organization_name}</strong></>) : <><span aria-hidden="true">X</span><strong>XPeX<small>Academy AI</small></strong></>}</Link><button className="xpex-icon-button xpex-mobile-only" onClick={close} aria-label="Fechar menu"><X size={20}/></button></div><p className="xpex-nav-label">{brandedOrganization ? 'Ambiente do polo' : 'Aprenda. Automatize. Construa.'}</p><XpexRoleNavigation role={role} organizationSlug={organizationSlug} adminAccess={adminAccess} adminNavigation={adminNavigation} poloAccess={poloAccess} onNavigate={close}/>{brandedOrganization ? <p className="xpex-sidebar-credit">{poloBranding!.footer_credit ?? 'Tecnologia educacional XpeX Academy'}</p> : <div className="xpex-session-card"><ShieldCheck aria-hidden="true" size={17}/><div><strong>Sessão protegida</strong><span>Permissões validadas no servidor</span></div></div>}<XpexLegalAttribution/></aside>
}

export function XpexTopbar({ role, displayName, organizationSlug, adminNavigation = false, openMenu, menuOpen, menuButtonRef }: { role: XpexRole; displayName: string; organizationSlug: string; adminNavigation?: boolean; openMenu: () => void; menuOpen?: boolean; menuButtonRef?: RefObject<HTMLButtonElement | null> }) {
  const initials = displayName.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase() || 'XP'
  const router = useRouter(); const [query, setQuery] = useState('')
  const studentTools = role === 'aluno' && !adminNavigation
  const submitSearch = (event: FormEvent) => { event.preventDefault(); if (!studentTools) return; const value = query.trim(); router.push(value ? `/xpex/search?q=${encodeURIComponent(value)}` : '/xpex/search') }
  const profileRole = adminNavigation ? 'Superadmin' : roleLabels[role]
  const profileName = displayName
  const profileInitials = initials
  return <header className="xpex-topbar" data-organization={organizationSlug}><button ref={menuButtonRef} className="xpex-icon-button xpex-mobile-only" onClick={openMenu} aria-label="Abrir menu" aria-controls="xpex-sidebar" aria-expanded={menuOpen}><Menu aria-hidden="true" size={20}/></button>{studentTools ? <form className="xpex-search" onSubmit={submitSearch}><button type="submit" className="xpex-search-submit" aria-label="Buscar na jornada"><Search aria-hidden="true" size={18}/></button><span className="sr-only">Buscar na jornada</span><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Buscar cursos, aulas, conteúdos..." aria-label="Termo de busca"/></form> : null}<div className="xpex-top-actions">{studentTools ? <><Link href="/xpex/notifications" className="xpex-icon-button" aria-label="Notificações"><Bell size={18}/></Link><Link href="/xpex/ai-lab" className="xpex-icon-button xpex-hide-small" aria-label="Abrir assistente GX"><MessageCircle size={18}/></Link></> : null}<div className="xpex-profile" aria-label={`Sessão de ${profileName}, papel: ${profileRole}`}><span className="xpex-avatar overflow-hidden">{profileInitials}</span><span><strong>{profileName}</strong><small>{profileRole}</small></span></div><button type="button" onClick={() => signOut({ redirect: true, callbackUrl: '/login' })} className="xpex-icon-button" aria-label="Sair da XPeX Academy AI"><LogOut size={18}/></button></div></header>
}

export function XpexAuthenticatedShell({ role, allowedRoles, displayName, organizationSlug, adminAccess = false, adminNavigation = false, poloAccess, poloBranding, children }: { role: XpexRole; allowedRoles: XpexRole[]; displayName: string; organizationSlug: string; adminAccess?: boolean; adminNavigation?: boolean; poloAccess?: XpexPoloAccess | null; poloBranding?: PoloBranding; children: ReactNode }) {
  const [open, setOpen] = useState(false); const menuButton = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    import('@/lib/firebase').then(({ initFirebaseFabric, setTelemetryTenantContext, trackStudentShellLoaded }) => {
      initFirebaseFabric().then(() => {
        setTelemetryTenantContext({
          tenant_id: organizationSlug,
          user_role: role,
        })
        trackStudentShellLoaded(role, organizationSlug)
      })
    }).catch(() => {
      // Non-blocking if Firebase is unconfigured or offline
    })
  }, [role, organizationSlug])

  useEffect(() => { if (!open) return; const closeOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') { setOpen(false); menuButton.current?.focus() } }; document.addEventListener('keydown', closeOnEscape); return () => document.removeEventListener('keydown', closeOnEscape) }, [open])
  const themeStyle = !adminNavigation && (role === 'polo' || role === 'aluno') ? getPoloThemeStyle(poloBranding) : undefined
  return <div className="xpex-root xpex-authenticated" style={themeStyle}><a href="#conteudo-xpex" className="xpex-skip">Pular para o conteúdo</a>{open && <button className="xpex-drawer-backdrop" aria-label="Fechar navegação" onClick={() => setOpen(false)}/>}<XpexSidebar role={role} organizationSlug={organizationSlug} adminAccess={adminAccess} adminNavigation={adminNavigation} poloAccess={poloAccess} poloBranding={poloBranding} open={open} close={() => setOpen(false)}/><div className="xpex-workspace"><XpexTopbar role={role} displayName={displayName} organizationSlug={organizationSlug} adminNavigation={adminNavigation} openMenu={() => setOpen(true)} menuOpen={open} menuButtonRef={menuButton}/>{!adminNavigation && allowedRoles.length > 1 && <nav className="xpex-role-switcher" aria-label="Alternar papel autorizado">{allowedRoles.map(item => <Link key={item} href={`/xpex/${item}`} aria-current={item === role ? 'page' : undefined}>{roleLabels[item]}</Link>)}</nav>}<main id="conteudo-xpex" tabIndex={-1} className="xpex-content">{children}</main></div></div>
}

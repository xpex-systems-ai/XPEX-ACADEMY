import Link from 'next/link'
import type { XpexLearningActivity } from '@/lib/xpex/learning-dashboard'
import { getNativeJourney, roleLabels, stages } from '@/lib/xpex/module-journey'

export function NativeModuleJourney({courseId,activities}:{courseId:string;activities:XpexLearningActivity[]}) {
 const journey=getNativeJourney(activities)
 if(!journey)return null
 const href=(a:XpexLearningActivity)=>`/xpex/courses/${courseId}/learn/${a.activity_uuid.replace('activity_','')}`
 return <section className="mb-4 overflow-hidden rounded-2xl border border-cyan-400/25 bg-[#0b1b2c] p-4 md:p-6" aria-label="Jornada guiada do módulo">
   <div className="rounded-xl border border-orange-400/25 bg-gradient-to-br from-[#153047] to-[#061322] p-5">
     <p className="xpex-label">GX · Guia virtual da Academy</p>
     <h3 className="mt-1 text-2xl font-black text-white md:text-3xl">Sua missão de aprendizagem</h3>
     <p className="mt-2 max-w-2xl text-sm text-slate-200">Descubra o que já sabe, aprenda, pratique e comprove o conhecimento. Seu progresso vem das atividades nativas da Academy.</p>
     <div className="mt-4 flex flex-wrap items-center gap-3"><strong className="text-cyan-200">{journey.complete}/{journey.total} marcos · {journey.percent}%</strong>{journey.next ? <Link className="xpex-primary" href={href(journey.next.activity)}>Continuar: {roleLabels[journey.next.role]}</Link>:<span className="text-emerald-300">Etapas concluídas</span>}</div>
     <progress className="mt-3 h-2 w-full accent-cyan-300" value={journey.complete} max={journey.total} aria-label="Progresso do módulo" />
   </div>
   <ol className="mt-4 grid gap-3">
   {stages.map((stage,i)=>{
     const rows=journey.ordered.filter(x=>stage.roles.includes(x.role))
     const done=rows.filter(x=>x.activity.complete).length
     return <li key={stage.name} className="rounded-xl border border-white/10 bg-white/[.04] p-4">
       <div className="flex items-center gap-3"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-cyan-400/10 font-black text-cyan-200">{done===rows.length?'✓':String(i+1).padStart(2,'0')}</span><div><h4 className="font-black text-white">{stage.name}</h4><p className="text-sm text-slate-300">{stage.desc}</p></div></div>
       <div className="mt-3 flex flex-wrap gap-2">{rows.map(x=><Link href={href(x.activity)} key={x.activity.activity_uuid} className="rounded-lg border border-cyan-300/25 px-3 py-2 text-sm font-bold text-cyan-100">{x.activity.complete?'✓ ':''}{roleLabels[x.role]}</Link>)}</div>
     </li>
   })}
   </ol>
 </section>
}

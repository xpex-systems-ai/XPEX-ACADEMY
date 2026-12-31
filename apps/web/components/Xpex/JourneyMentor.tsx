'use client'
import { useState } from 'react'
import type { JourneyRole } from '@/lib/xpex/module-journey'
const guidance:Record<JourneyRole,string>={
 diagnostico:'Responda com honestidade. Não é uma prova: identifique o conceito que precisa revisar.',
 aula:'Compare o problema com o método escolhido. Faça uma pausa e explique a ideia com suas palavras.',
 apostila:'Leia uma seção por vez e registre um exemplo fictício antes de avançar.',
 mapa:'Explore cada conceito e procure a relação entre método, saída e verificação.',
 flashcards:'Tente recordar antes de virar o cartão. Revise aquilo que ainda não consegue explicar.',
 laboratorio:'Leia toda a mensagem e considere a intenção principal. Quando faltar contexto, indique que precisa de revisão.',
 quiz:'Observe a tarefa, os critérios e as restrições. Confira a explicação somente depois de responder.',
 avaliacao:'Organize seu tempo e leia cada questão com calma. Nenhum conteúdo da avaliação será respondido pela mentora.',
 projeto:'Apresente problema, método, testes e evidências. A revisão humana é responsável pela nota oficial.',
}
export function JourneyMentor({role}:{role:JourneyRole}) {
 const [open,setOpen]=useState(false)
 return <aside className="mt-4 rounded-xl border border-cyan-400/20 bg-[#0c2031] p-4" aria-label="GX · orientação contextual">
 <div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-black text-cyan-200">GX · Guia virtual</h3><p className="text-xs text-slate-300">Orientação preparada · sem IA generativa conectada</p></div><button className="xpex-secondary" aria-expanded={open} onClick={()=>setOpen(x=>!x)}>{open?'Fechar orientação':'Pedir orientação'}</button></div>
 {open&&<p role="status" className="mt-3 text-slate-100">{guidance[role]}</p>}
 </aside>
}

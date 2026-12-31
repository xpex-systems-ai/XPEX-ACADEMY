'use client'
import { useState } from 'react'
import type { PracticeContent } from '@/lib/xpex/journey-content'
import { roleLabels } from '@/lib/xpex/module-journey'

function MapPractice({data,onReady}:{data:Extract<PracticeContent,{kind:'mapa'}>;onReady:()=>void}){
 const [index,setIndex]=useState(-1),[viewed,setViewed]=useState<number[]>([])
 const item=index>=0?data.items[index]:null
 return <div className="rounded-xl bg-[#0c2133] p-5 text-slate-100">
 <h3 className="text-xl font-black">Mapa mental interativo</h3><p className="mt-1 text-slate-300">Explore todos os conceitos: {viewed.length}/{data.items.length}.</p>
 <div className="my-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{data.items.map((n,i)=><button type="button" aria-pressed={i===index} key={i} className="rounded-lg border border-cyan-400/30 bg-cyan-900/20 p-4 font-bold text-cyan-100" onClick={()=>{setIndex(i);const next=[...new Set([...viewed,i])];setViewed(next);if(next.length===data.items.length)onReady()}}>{viewed.includes(i)?'✓ ':''}{n.label}</button>)}</div>
 {item&&<div aria-live="polite" className="rounded-lg border border-white/10 bg-slate-950 p-4"><h4 className="font-bold text-cyan-200">{item.label}</h4><p>{item.detail}</p><p className="mt-3 text-slate-300">Exemplo: {item.example}</p></div>}</div>
}
function FlashPractice({data,onReady}:{data:Extract<PracticeContent,{kind:'flashcards'}>;onReady:()=>void}){
 const [index,setIndex]=useState(0),[revealed,setReveal]=useState(false),[viewed,setViewed]=useState<number[]>([])
 const item=data.items[index]
 const next=(direction:number)=>{setIndex((index+direction+data.items.length)%data.items.length);setReveal(false)}
 return <div className="rounded-xl bg-[#0c2133] p-5 text-slate-100"><p>Cartão {index+1}/{data.items.length} · vistos {viewed.length}</p><button type="button" className="my-4 min-h-40 w-full rounded-xl border border-cyan-300/30 bg-gradient-to-br from-cyan-900 to-slate-900 p-6 text-center text-xl font-bold text-white" onClick={()=>{setReveal(!revealed);if(!revealed){const n=[...new Set([...viewed,index])];setViewed(n);if(n.length===data.items.length)onReady()}}}>{revealed?item.back:item.front}<span className="mt-3 block text-sm font-normal text-cyan-200">{revealed?'Toque para voltar':'Toque para revelar'}</span></button><div className="flex justify-between"><button className="xpex-secondary" onClick={()=>next(-1)}>Anterior</button><button className="xpex-secondary" onClick={()=>next(1)}>Próximo</button></div></div>
}
function QuestionPractice({data,onReady}:{data:Extract<PracticeContent,{kind:'diagnostico'|'quiz'}>;onReady:()=>void}){
 const [index,setIndex]=useState(0),[answers,setAnswers]=useState<Record<number,number>>({}),[checked,setChecked]=useState(false),[finished,setFinished]=useState(false)
 const q=data.items[index],score=data.items.filter((x,i)=>answers[i]===x.a).length
 if(finished){const pass=data.kind==='diagnostico'||score>=Math.ceil(data.items.length*.75);return <div className="rounded-xl bg-[#0c2133] p-5 text-slate-100"><h3 className="text-xl font-black">{score}/{data.items.length} acertos</h3><p className="mt-2">{pass?'Revisão concluída. ':'Revise e tente de novo. '}Resultado formativo, não é avaliação oficial.</p>{data.kind==='diagnostico'&&<p className="mt-3">Temas para revisar: {data.items.filter((x,i)=>answers[i]!==x.a).map(x=>x.topic).join(', ')||'Nenhuma lacuna identificada neste diagnóstico.'}</p>}<button className="xpex-secondary mt-4" onClick={()=>{setIndex(0);setAnswers({});setChecked(false);setFinished(false)}}>Refazer atividade</button></div>}
 return <div className="rounded-xl bg-[#0c2133] p-5 text-slate-100"><p>{roleLabels[data.kind]} · questão {index+1}/{data.items.length}</p><h3 className="my-3 text-lg font-black">{q.q}</h3><div className="grid gap-2">{q.o.map((option,j)=><label key={j} className="flex items-start gap-3 rounded-lg border border-cyan-400/20 bg-slate-900 p-3"><input type="radio" name="journey-answer" checked={answers[index]===j} disabled={checked} onChange={()=>setAnswers(a=>({...a,[index]:j}))}/><span>{option}</span></label>)}</div>
 {checked&&<div role="status" className="mt-4 rounded-lg border border-cyan-300/20 bg-slate-950 p-4"><strong>{answers[index]===q.a?'Resposta correta':'Revise este conceito'}</strong><p>{q.why}</p></div>}
 <button className="xpex-primary mt-4" disabled={answers[index]===undefined} onClick={()=>{if(!checked){setChecked(true);return}if(index+1<data.items.length){setIndex(index+1);setChecked(false);return}setFinished(true);if(data.kind==='diagnostico'||score>=Math.ceil(data.items.length*.75))onReady()}}>{checked?(index===data.items.length-1?'Ver resultado':'Próxima questão'):'Conferir resposta'}</button></div>
}
function CasePractice({data,onReady}:{data:Extract<PracticeContent,{kind:'laboratorio'}>;onReady:()=>void}){
 const [level,setLevel]=useState(0),[answers,setAnswers]=useState<Record<number,string>>({}),[checked,setChecked]=useState(false)
 const levels=data.levels[level],pass=levels.every(i=>answers[i]===data.items[i].expected)
 return <div className="rounded-xl bg-[#0c2133] p-5 text-slate-100"><h3 className="text-xl font-black">Desafios progressivos · nível {level+1}/{data.levels.length}</h3><p>Escolha a intenção principal de cada mensagem fictícia.</p>{levels.map(i=><div key={i} className="mt-4 rounded-lg border border-white/10 bg-slate-950 p-3"><label className="block font-bold" htmlFor={'case-'+i}>{data.items[i].message}</label><select id={'case-'+i} className="mt-2 w-full rounded-lg bg-slate-800 p-3 text-white" value={answers[i]||''} onChange={e=>{setChecked(false);setAnswers(a=>({...a,[i]:e.target.value}))}}><option value="">Escolha uma categoria</option>{['Matrícula','Acesso','Pagamento','Revisão'].map(c=><option key={c}>{c}</option>)}</select>{checked&&<p role="status" className="mt-2 text-sm text-slate-200">{answers[i]===data.items[i].expected?'Correto. ':'Revise. '}{data.items[i].expected} — {data.items[i].reason}</p>}</div>)}
 <button className="xpex-primary mt-4" disabled={levels.some(i=>!answers[i])} onClick={()=>{if(!checked){setChecked(true);return}if(!pass){setChecked(false);return}if(level+1<data.levels.length){setLevel(level+1);setChecked(false)}else onReady()}}>{!checked?'Conferir nível':!pass?'Tentar novamente':level+1<data.levels.length?'Avançar nível':'Concluir desafios'}</button></div>
}
export function JourneyPractice({data,onReady}:{data:PracticeContent;onReady:()=>void}){
 if(data.kind==='mapa')return <MapPractice data={data} onReady={onReady}/>
 if(data.kind==='flashcards')return <FlashPractice data={data} onReady={onReady}/>
 if(data.kind==='laboratorio')return <CasePractice data={data} onReady={onReady}/>
 return <QuestionPractice data={data} onReady={onReady}/>
}

import type { JourneyRole } from './module-journey'

type MapNode={label:string;detail:string;example:string}
type Card={front:string;back:string}
type Question={q:string;o:string[];a:number;why:string;topic:string}
type Case={message:string;expected:string;reason:string}
type Chapter={title:string;start:number;end:number}
export type PracticeContent=
 | {kind:'mapa';items:MapNode[]}
 | {kind:'flashcards';items:Card[]}
 | {kind:'diagnostico'|'quiz';items:Question[]}
 | {kind:'laboratorio';items:Case[];levels:number[][]}
const categories=['Matrícula','Acesso','Pagamento','Revisão']
const record=(v:unknown):Record<string,unknown>|null=>v!==null&&typeof v==='object'&&!Array.isArray(v)?v as Record<string,unknown>:null
const wording=(v:unknown,max=1800):v is string=>typeof v==='string'&&v.trim().length>0&&v.length<=max
// Reject malformed, oversized, or differently tagged payloads. React renders text only.
export function readPracticeContent(role:JourneyRole|undefined,raw:unknown):PracticeContent|null {
 const v=record(raw);if(!v||v.schema!=='xpex.practice.v1'||role!==v.kind||!Array.isArray(v.items)||v.items.length===0||v.items.length>60) return null
 const items=v.items
 if(role==='mapa' && items.every(x=>{const r=record(x);return !!r&&wording(r.label,100)&&wording(r.detail)&&wording(r.example)}))return {kind:role,items:items as MapNode[]}
 if(role==='flashcards'&&items.every(x=>{const r=record(x);return !!r&&wording(r.front)&&wording(r.back)}))return {kind:role,items:items as Card[]}
 if((role==='diagnostico'||role==='quiz')&&items.every(x=>{const r=record(x);return !!r&&wording(r.q)&&wording(r.topic,100)&&Array.isArray(r.o)&&r.o.length>=2&&r.o.length<=6&&r.o.every(o=>wording(o,800))&&typeof r.a==='number'&&Number.isInteger(r.a)&&r.a>=0&&r.a<r.o.length&&wording(r.why)}))return {kind:role,items:items as Question[]}
 if(role==='laboratorio'&&items.every(x=>{const r=record(x);return !!r&&wording(r.message)&&typeof r.expected==='string'&&categories.includes(r.expected)&&wording(r.reason)})&&Array.isArray(v.levels)&&v.levels.length>0&&v.levels.length<=6){
  const levels=v.levels
  if(!levels.every(level=>Array.isArray(level)&&level.length>0&&level.every(i=>Number.isInteger(i)&&i>=0&&i<items.length)))return null
  const all=levels.flat();if(all.length!==items.length||new Set(all).size!==items.length)return null
  return {kind:role,items:items as Case[],levels:levels as number[][]}
 }
 return null
}
export function readVideoChapters(raw:unknown):Chapter[]{
 if(!Array.isArray(raw)||raw.length<1||raw.length>12)return []
 const result:Chapter[]=[]
 for(const x of raw){const c=record(x);if(!c||!wording(c.title,140)||typeof c.start!=='number'||typeof c.end!=='number'||!Number.isFinite(c.start)||!Number.isFinite(c.end)||c.start<0||c.end<=c.start||c.end>86400)return []
 if(result.length&&c.start<result[result.length-1].end-.001)return []
 result.push({title:c.title,start:c.start,end:c.end})}
 return result
}

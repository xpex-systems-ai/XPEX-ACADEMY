// A guided chapter never invents activities or progress. Only validated,
// accessible native activity metadata from the authorized dashboard counts.
import type { XpexLearningActivity } from './learning-dashboard'

export const journeyRoles = [
  'diagnostico','aula','apostila','mapa','flashcards','laboratorio','quiz','avaliacao','projeto',
] as const
export type JourneyRole = typeof journeyRoles[number]
export const roleLabels: Record<JourneyRole, string> = {
  diagnostico:'Diagnóstico',aula:'Videoaulas',apostila:'Apostila',mapa:'Mapa mental',
  flashcards:'Flashcards',laboratorio:'Laboratório',quiz:'Quiz de treino',avaliacao:'Avaliação',projeto:'Projeto',
}
const expected: Record<JourneyRole, [string,string]> = {
  diagnostico:['TYPE_DYNAMIC','SUBTYPE_DYNAMIC_PAGE'],aula:['TYPE_VIDEO','SUBTYPE_VIDEO_HOSTED'],
  apostila:['TYPE_DOCUMENT','SUBTYPE_DOCUMENT_PDF'],mapa:['TYPE_DYNAMIC','SUBTYPE_DYNAMIC_PAGE'],
  flashcards:['TYPE_DYNAMIC','SUBTYPE_DYNAMIC_PAGE'],laboratorio:['TYPE_DYNAMIC','SUBTYPE_DYNAMIC_PAGE'],
  quiz:['TYPE_DYNAMIC','SUBTYPE_DYNAMIC_PAGE'],avaliacao:['TYPE_ASSIGNMENT','SUBTYPE_ASSIGNMENT_ANY'],
  projeto:['TYPE_ASSIGNMENT','SUBTYPE_ASSIGNMENT_ANY'],
}
export const stages: Array<{ name:string; desc:string; roles: JourneyRole[] }> = [
  {name:'Descobrir',desc:'Identifique seus conhecimentos iniciais.',roles:['diagnostico']},
  {name:'Aprender',desc:'Aprenda pelos vídeos e exemplos do educador.',roles:['aula']},
  {name:'Fixar',desc:'Consolide conceitos por leitura, mapa mental e memória ativa.',roles:['apostila','mapa','flashcards']},
  {name:'Executar',desc:'Pratique e receba retorno sobre seu raciocínio.',roles:['laboratorio','quiz']},
  {name:'Comprovar',desc:'Mostre o que aprendeu na avaliação e no projeto.',roles:['avaliacao','projeto']},
]
export function isJourneyRole(value:unknown): value is JourneyRole {
  return typeof value==='string' && (journeyRoles as readonly string[]).includes(value)
}
export function getNativeJourney(activities: XpexLearningActivity[]) {
  if (activities.length!==journeyRoles.length) return null
  const chapter=activities[0]?.chapter_uuid
  const mapped=new Map<JourneyRole,XpexLearningActivity>()
  const ids=new Set<string>()
  for(const a of activities){
    if (!chapter || a.chapter_uuid!==chapter || !a.activity_uuid || ids.has(a.activity_uuid)) return null
    const role=a.journey_role
    if(!isJourneyRole(role) || mapped.has(role))return null
    const [type,subtype]=expected[role]
    if(a.activity_type!==type || a.activity_sub_type!==subtype)return null
    ids.add(a.activity_uuid);mapped.set(role,a)
  }
  const ordered=journeyRoles.map(role=>({role,activity:mapped.get(role)!}))
  const complete=ordered.filter(x=>x.activity.complete===true).length
  return {ordered,complete,total:ordered.length,percent:Math.round(100*complete/ordered.length),next:ordered.find(x=>!x.activity.complete)??null}
}

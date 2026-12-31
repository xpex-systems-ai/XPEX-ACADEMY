import { describe, expect, test } from 'bun:test'
import { getNativeJourney, journeyRoles } from '../lib/xpex/module-journey.ts'
import { readPracticeContent, readVideoChapters } from '../lib/xpex/journey-content.ts'
const makeActivities=()=>journeyRoles.map((role,i)=>({
 activity_id:i+1,activity_uuid:'activity_'+i,name:role,chapter_uuid:'chapter_m01',chapter_name:'M01',journey_role:role,complete:i<3,
 activity_type:role==='aula'?'TYPE_VIDEO':role==='apostila'?'TYPE_DOCUMENT':['avaliacao','projeto'].includes(role)?'TYPE_ASSIGNMENT':'TYPE_DYNAMIC',
 activity_sub_type:role==='aula'?'SUBTYPE_VIDEO_HOSTED':role==='apostila'?'SUBTYPE_DOCUMENT_PDF':['avaliacao','projeto'].includes(role)?'SUBTYPE_ASSIGNMENT_ANY':'SUBTYPE_DYNAMIC_PAGE',
}))
describe('native guided module contract',()=>{
 test('requires nine distinct role-mapped activities from one accessible chapter and uses real progress',()=>{
  const a=getNativeJourney(makeActivities());expect(a.complete).toBe(3);expect(a.total).toBe(9);expect(a.percent).toBe(33);expect(a.next.role).toBe('mapa')
 })
 test('rejects missing/duplicate/mismatched activities and untagged legacy material',()=>{
  expect(getNativeJourney(makeActivities().slice(0,8))).toBeNull()
  for(const patch of [{journey_role:'aula'},{activity_type:'TYPE_ASSIGNMENT'},{chapter_uuid:'chapter_other'},{activity_uuid:'activity_1'},{journey_role:null}]){
   const input=makeActivities();Object.assign(input[0],patch);expect(getNativeJourney(input)).toBeNull()
  }
 })
 test('validates formative content without allowing an assessment to use local answers',()=>{
  const quiz={schema:'xpex.practice.v1',kind:'quiz',items:[{q:'Question',o:['a','b'],a:0,why:'Reason',topic:'Method'}]}
  expect(readPracticeContent('quiz',quiz)?.kind).toBe('quiz')
  expect(readPracticeContent('avaliacao',quiz)).toBeNull()
  expect(readPracticeContent('quiz',{...quiz,items:[{...quiz.items[0],a:8}]})).toBeNull()
  expect(readPracticeContent('laboratorio',{schema:'xpex.practice.v1',kind:'laboratorio',items:[{message:'m',expected:'Acesso',reason:'r'}],levels:[[0],[0]]})).toBeNull()
 })
 test('rejects overlapping, malformed and out-of-range chapters',()=>{
  expect(readVideoChapters([{title:'Intro',start:0,end:81.44},{title:'Case',start:81.44,end:171.64}])).toHaveLength(2)
  expect(readVideoChapters([{title:'A',start:0,end:3},{title:'B',start:2,end:4}])).toEqual([])
  expect(readVideoChapters([{title:'A',start:-1,end:3}])).toEqual([])
 })
})

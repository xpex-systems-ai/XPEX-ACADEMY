/** Actual browser + REST readback, on a disposable branch-built instance. */
import { test, expect } from '../../../core/fixtures'
import { setupScenario, Scenario } from '../scenario'
import { TaskContents, getUserSubmission } from '../api'
import { req, login } from '../../../core/client'
import { BASE_URL, ORG_SLUG } from '../../../core/instance'
import { ADMIN_STATE, STUDENT_STATE } from '../../../core/sharedAuth'
import type { Page } from '@playwright/test'

test.use({ storageState: STUDENT_STATE, video: 'on' })

async function scenario(label: string, autoGrading: boolean): Promise<Scenario> {
  const s = await setupScenario(label, {
    courseName: 'XPeX lab ' + label,
    assignmentTitle: 'XPeX assessment ' + label,
    autoGrading,
    allowRetries: true,
    maxRetries: 2,
    tasks: [{ title: 'What is 2+2?', assignment_type: 'SHORT_ANSWER', contents: TaskContents.shortAnswer(['4'], 'exact') }],
  })
  await req('POST', '/xpex/launch/students/enroll', s.adminToken, {
    organization_slug: ORG_SLUG, email: s.student.email, course_uuid: s.seeded.courseUuid,
  })
  return s
}

async function openNative(page: Page, s: Scenario) {
  await page.goto(`${BASE_URL}/xpex/courses/${s.bareCourseUuid}/learn/${s.bareActivityUuid}`)
  await expect(page.getByRole('button', { name: 'Enviar avaliação' })).toBeVisible({ timeout: 30_000 })
}

async function answerAndSubmit(page: Page, answer: string) {
  const input = page.getByPlaceholder(/Type your answer|Digite sua resposta/i).first()
  await expect(input).toBeEditable()
  await input.fill(answer)
  const save = page.getByText(/^(Save your progress|Salve seu progresso|Salvar seu progresso|Salvar progresso)$/).first()
  const [response] = await Promise.all([
    page.waitForResponse(r => r.url().includes('/submissions') && r.request().method() === 'PUT'),
    save.click(),
  ])
  expect(response.ok()).toBe(true)
  const submit = page.getByRole('button', { name: 'Enviar avaliação' })
  await expect(submit).toBeEnabled()
  page.once('dialog', d => d.accept())
  await submit.click()
}

test('native Academy student retries a failing assessment and earns a passing result', async ({ page }) => {
  const s = await scenario('retry', true)
  await openNative(page, s)
  await answerAndSubmit(page, '5')
  await expect(page.getByRole('heading', { name: 'Reprovado', exact: true })).toBeVisible()
  const first = await getUserSubmission(s.seeded.assignmentUuid, s.studentId, s.adminToken)
  expect(first.attempt_number).toBe(1)
  expect(first.submission_status).toBe('GRADED')
  expect(Number(first.grade)).toBe(0)
  await page.getByRole('button', { name: 'Tentar novamente', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Enviar avaliação' })).toBeVisible()
  await answerAndSubmit(page, '4')
  await expect(page.getByRole('heading', { name: 'Aprovado', exact: true })).toBeVisible()
  const second = await getUserSubmission(s.seeded.assignmentUuid, s.studentId, s.adminToken)
  expect(second.attempt_number).toBe(2)
  expect(second.submission_status).toBe('GRADED')
  expect(Number(second.grade)).toBe(100)
})

test('teacher returns a submission; native student resubmits without spending a retry', async ({ page, browser }) => {
  const s = await scenario('return', false)
  await openNative(page, s)
  await answerAndSubmit(page, '5')
  await expect(page.getByRole('heading', { name: 'Aguardando correção' })).toBeVisible()
  const before = await getUserSubmission(s.seeded.assignmentUuid, s.studentId, s.adminToken)
  expect(before.submission_status).toBe('SUBMITTED')
  const teacherContext = await browser.newContext({ storageState: ADMIN_STATE })
  try {
    const teacher = await teacherContext.newPage()
    // Use the actual localized review control, rather than the legacy
    // published-image page object's unrelated English stat label.
    teacher.on('pageerror', error => console.log('teacher page error:', error.name, error.message.slice(0, 250)))
    teacher.on('console', message => { if (message.type() === 'error') console.log('teacher console error:', message.text().slice(0, 450)) })
    teacher.on('response', response => {
      const url = new URL(response.url())
      if (url.origin === new URL(BASE_URL).origin && (url.pathname.includes('/assignments/') || url.pathname.startsWith('/api/auth/'))) {
        console.log(`teacher response: ${response.request().method()} ${url.pathname} -> ${response.status()}`)
      }
    })
    await teacher.goto(`${BASE_URL}/dash/assignments/${s.bareAssignmentUuid}?subpage=submissions`)
    const evaluate = teacher.getByText(/^(Evaluate|Avaliar)$/).first()
    try {
      await expect(evaluate).toBeVisible({ timeout: 30_000 })
    } catch (error) {
      console.log('teacher route:', new URL(teacher.url()).pathname, 'headings:', await teacher.getByRole('heading').allTextContents())
      console.log('teacher visible status:', (await teacher.getByRole('status').allTextContents()).slice(0, 5))
      console.log('teacher page text (synthetic lab):', (await teacher.locator('body').innerText()).slice(0, 2000))
      const details = teacher.getByRole('button', { name: /Show technical details|Mostrar detalhes técnicos/i })
      if (await details.isVisible().catch(() => false)) {
        await details.click()
        console.log('teacher error detail (synthetic lab):', (await teacher.locator('body').innerText()).slice(0, 2500))
      }
      throw error
    }
    await evaluate.click()
    const review = teacher.getByRole('dialog', { name: /^(Evaluate|Avaliar) @/ })
    await expect(review).toBeVisible()
    const returnLabel = /^(Return for revision|Devolver para correção)$/
    await review.getByRole('button', { name: returnLabel }).click()
    const confirm = teacher.getByRole('dialog').last().getByRole('button', { name: returnLabel })
    await confirm.click()
    await expect.poll(async () => (await getUserSubmission(s.seeded.assignmentUuid, s.studentId, s.adminToken)).submission_status).toBe('PENDING')
    const returned = await getUserSubmission(s.seeded.assignmentUuid, s.studentId, s.adminToken)
    expect(returned.attempt_number).toBe(before.attempt_number)
    expect(returned.returned_for_review).toBe(true)
    expect(Number(returned.submission_version)).toBeGreaterThan(Number(before.submission_version ?? before.attempt_number))
    await page.reload()
    await expect(page.getByText('Avaliação devolvida para correção.', { exact: true })).toBeVisible()
    await answerAndSubmit(page, '4')
    await expect(page.getByRole('heading', { name: 'Aguardando correção' })).toBeVisible()
    const resubmitted = await getUserSubmission(s.seeded.assignmentUuid, s.studentId, s.adminToken)
    expect(resubmitted.attempt_number).toBe(before.attempt_number)
    expect(resubmitted.returned_for_review).toBe(false)
  } finally {
    await teacherContext.close()
  }
})


// Evidence-only traversal of real native UI on a synthetic 11-lesson course.
// The course is named LAB; neither lessons nor certificate are production content.
// Enrollment uses the genuine launch endpoint; study, completion and exam use UI.
test('complete synthetic Course 001 through real browser and verify the certificate', async ({ page }, testInfo) => {
  test.setTimeout(240_000)
  const title = 'Inteligência Artificial — Course 001 LAB'
  const s = await setupScenario('full-journey', {
    courseName: title,
    assignmentTitle: 'Prova final LAB',
    autoGrading: true,
    allowRetries: true,
    maxRetries: 2,
    tasks: [{ title: 'What is 2+2?', assignment_type: 'SHORT_ANSWER', contents: TaskContents.shortAnswer(['4'], 'exact') }],
  })
  const lessons: string[] = []
  for (let i = 1; i <= 11; i++) {
    const label = 'Aula LAB ' + String(i).padStart(2, '0')
    const chapterId = i === 1 ? s.seeded.chapterId : (await req('POST', '/chapters/', s.adminToken, {
      name: 'Módulo LAB ' + i, description: 'Conteúdo sintético de homologação', org_id: s.org.id, course_id: s.seeded.courseId,
    })).id
    await req('POST', '/activities/?coursechapter_id=' + chapterId + '&org_id=' + s.org.id, s.adminToken, {
      name: label, activity_type: 'TYPE_DYNAMIC', activity_sub_type: 'SUBTYPE_DYNAMIC_PAGE',
      chapter_id: chapterId, published: true,
      content: { type: 'doc', content: [{ type: 'paragraph', content: [{ type: 'text', text: 'Material fictício para validar a navegação e o progresso da aula ' + i + '.' }] }] },
    })
    lessons.push(label)
  }
  await req('POST', '/certifications/', s.adminToken, {course_id: s.seeded.courseId, config: {template:'gold'}})
  const enrolled = await req('POST', '/xpex/launch/students/enroll', s.adminToken, {
    organization_slug: ORG_SLUG, email: s.student.email, course_uuid: s.seeded.courseUuid,
  })
  expect(enrolled.status).toBe('enrolled')
  const courseUrl = BASE_URL + '/xpex/courses/' + s.bareCourseUuid
  await page.goto(BASE_URL + '/xpex/courses')
  await expect(page.getByText(title, {exact:true}).first()).toBeVisible()
  await page.screenshot({path:testInfo.outputPath('01-matricula.png')})
  await page.goto(courseUrl)
  await expect(page.getByRole('heading',{name:title})).toBeVisible()
  await expect(page.getByRole('region',{name:'Resumo do curso'}).getByText('0/12 atividades',{exact:true})).toBeVisible()
  for (let i = 0; i < lessons.length; i++) {
    await page.getByRole('link', {name:new RegExp('Disponível: aula .*' + lessons[i])}).click()
    await expect(page.getByRole('heading',{name:lessons[i],exact:true})).toBeVisible()
    await expect(page.getByText('Material fictício para validar a navegação e o progresso da aula ' + (i+1) + '.',{exact:true})).toBeVisible()
    await page.getByRole('button',{name:'Marcar como concluída'}).click()
    await expect(page.getByText('Progresso salvo · aula concluída')).toBeVisible()
    if (i === 0 || i === 10) await page.screenshot({path:testInfo.outputPath(i===0?'02-primeira-aula.png':'03-onze-aulas.png')})
    await page.getByRole('link',{name:'Voltar à página do curso'}).click()
    await expect(page.getByRole('region',{name:'Resumo do curso'}).getByText((i+1) + '/12 atividades',{exact:true})).toBeVisible()
  }
  await page.getByRole('link',{name:/Disponível: aula .*Prova final LAB/}).click()
  await expect(page.getByRole('button',{name:'Enviar avaliação'})).toBeVisible()
  await answerAndSubmit(page,'5')
  await expect(page.getByRole('heading',{name:'Reprovado',exact:true})).toBeVisible()
  await page.screenshot({path:testInfo.outputPath('04-reprovado.png')})
  await page.goto(BASE_URL + '/xpex/certificates')
  await expect(page.getByRole('heading',{name:'Seu primeiro certificado começa no primeiro curso',exact:true}).first()).toBeVisible()
  const studentToken = await login(s.student.email,s.student.password)
  const afterFail = await req('GET','/certifications/user/all?org_id=' + s.org.id,studentToken)
  expect(afterFail.filter((entry: any)=>entry.course?.course_uuid===s.seeded.courseUuid)).toHaveLength(0)
  await page.screenshot({path:testInfo.outputPath('04b-sem-certificado.png')})
  await openNativeExam()
  await page.getByRole('button',{name:'Tentar novamente',exact:true}).click()
  await answerAndSubmit(page,'4')
  await expect(page.getByRole('heading',{name:'Aprovado',exact:true})).toBeVisible()
  await page.screenshot({path:testInfo.outputPath('05-aprovado.png')})
  await page.goto(courseUrl)
  await expect(page.getByRole('region',{name:'Resumo do curso'}).getByText('12/12 atividades',{exact:true})).toBeVisible()
  await page.goto(BASE_URL + '/xpex/certificates')
  const afterPass = await req('GET','/certifications/user/all?org_id=' + s.org.id,studentToken)
  expect(afterPass.filter((entry: any)=>entry.course?.course_uuid===s.seeded.courseUuid)).toHaveLength(1)
  const cert = page.locator('article').filter({has:page.getByRole('heading',{name:title,exact:true})}).first()
  await expect(cert.getByText('Certificado emitido')).toBeVisible()
  await page.screenshot({path:testInfo.outputPath('06-certificado.png')})
  const href = await cert.getByRole('link',{name:/Visualizar certificado/}).getAttribute('href')
  expect(href).toBeTruthy()
  const verifyUrl = new URL(href!, BASE_URL)
  expect(verifyUrl.origin).toBe(BASE_URL)
  const id = decodeURIComponent(verifyUrl.pathname.split('/').at(-2)!)
  const proof = await req('GET','/certifications/certificate/' + encodeURIComponent(id), null)
  expect(proof.course.course_uuid).toBe(s.seeded.courseUuid)
  await page.goto(verifyUrl.toString())
  await expect(page.getByText('Certificate Verified',{exact:true})).toBeVisible()
  await expect(page.getByText(title,{exact:true}).first()).toBeVisible()
  // Legacy gold template does not include type or printable design metadata.
  await expect(page.getByText('Certificate record verified. The original certificate template is unavailable.')).toBeVisible()
  await expect(page.getByText('Not specified',{exact:true}).first()).toBeVisible()
  // Keep record values legible under both the institutional theme and default theme.
  await expect(page.getByTestId('certificate-record-id')).toHaveText(id)
  await expect(page.getByTestId('certificate-record-id')).toHaveCSS('color','rgb(15, 23, 42)')
  await expect(page.getByTestId('certificate-record-id').locator('..')).toHaveCSS('background-color','rgb(248, 250, 252)')
  await expect(page.getByTestId('certificate-record-type')).toHaveCSS('color','rgb(15, 23, 42)')
  await page.screenshot({path:testInfo.outputPath('07-verificacao-publica.png')})

  async function openNativeExam() {
    await page.goto(BASE_URL + '/xpex/courses/' + s.bareCourseUuid + '/learn/' + s.bareActivityUuid)
    await expect(page.getByRole('heading',{name:'Reprovado',exact:true})).toBeVisible()
  }
})

// Synthetic UI contract only: no private video, assessment bank, or assets in Git.
test('guided module opens nine authorized native activities and persists actual study progress', async ({ page }, testInfo) => {
  test.setTimeout(180_000)
  const s = await setupScenario('guided-m01', {
    courseName: 'XPeX guided M01 LAB', assignmentTitle: 'Synthetic legacy assessment',
    autoGrading: true, tasks:[{title:'Synthetic question', assignment_type:'SHORT_ANSWER',contents:TaskContents.shortAnswer(['4'],'exact')}],
  })
  await req('PUT','/courses/'+s.seeded.courseUuid,s.adminToken,{public:false})
  const chapter=await req('POST','/chapters/',s.adminToken,{name:'M01 guided synthetic LAB',description:'No real course material',org_id:s.org.id,course_id:s.seeded.courseId})
  const roles=['diagnostico','aula','apostila','mapa','flashcards','laboratorio','quiz','avaliacao','projeto']
  const ids: Record<string,string>={}
  for(const role of roles){
    const type=role==='aula'?'TYPE_VIDEO':role==='apostila'?'TYPE_DOCUMENT':['avaliacao','projeto'].includes(role)?'TYPE_ASSIGNMENT':'TYPE_DYNAMIC'
    const sub=role==='aula'?'SUBTYPE_VIDEO_HOSTED':role==='apostila'?'SUBTYPE_DOCUMENT_PDF':['avaliacao','projeto'].includes(role)?'SUBTYPE_ASSIGNMENT_ANY':'SUBTYPE_DYNAMIC_PAGE'
    const created=await req('POST','/activities/?coursechapter_id='+chapter.id+'&org_id='+s.org.id,s.adminToken,{
      name:'Synthetic '+role,activity_type:type,activity_sub_type:sub,chapter_id:chapter.id,published:true,lock_type:'authenticated',
      extra_metadata:{xpex_journey:{schema:'xpex.module-journey.v1',role}},
      content:role==='mapa'?{type:'doc',content:[],xpex_practice:{schema:'xpex.practice.v1',kind:'mapa',items:[{label:'Synthetic concept',detail:'Synthetic study text',example:'Synthetic example'}]}}:{type:'doc',content:[]},
    })
    ids[role]=created.activity_uuid
  }
  const gatedStudentToken = await login(s.student.email,s.student.password)
  await expect(req('GET','/activities/'+ids.mapa,gatedStudentToken)).rejects.toThrow(/403/)
  await req('POST','/xpex/launch/students/enroll',s.adminToken,{organization_slug:ORG_SLUG,email:s.student.email,course_uuid:s.seeded.courseUuid})
  expect((await req('GET','/activities/'+ids.mapa,gatedStudentToken)).activity_uuid).toBe(ids.mapa)
  await expect(req('GET','/courses/'+s.seeded.courseUuid+'/export',gatedStudentToken)).rejects.toThrow(/403/)
  await expect(req('POST','/courses/'+s.seeded.courseUuid+'/clone',s.adminToken)).rejects.toThrow(/403/)
  await expect(req('PUT','/activities/'+ids.mapa,s.adminToken,{extra_metadata:{}})).rejects.toThrow(/403/)

  await page.goto(BASE_URL+'/xpex/courses/'+s.bareCourseUuid)
  const journey=page.getByRole('region',{name:'Jornada guiada do módulo'})
  await expect(journey).toBeVisible({timeout:30000})
  await expect(journey.getByText('0/9 marcos · 0%',{exact:true})).toBeVisible()
  await page.screenshot({path:testInfo.outputPath('guided-journey-native.png')})
  await journey.getByRole('link',{name:'Mapa mental',exact:true}).click()
  await expect(page.getByRole('heading',{name:'Synthetic mapa'})).toBeVisible()
  await expect(page.getByRole('button',{name:'Marcar como concluída'})).toHaveCount(0)
  await page.getByRole('button',{name:'Synthetic concept'}).click()
  await expect(page.getByText('Synthetic study text')).toBeVisible()
  await page.getByRole('button',{name:'Marcar como concluída'}).click()
  await expect(page.getByText('Progresso salvo · aula concluída')).toBeVisible()
  await page.getByRole('link',{name:'Voltar à página do curso'}).click()
  await expect(journey.getByText('1/9 marcos · 11%',{exact:true})).toBeVisible()
  const studentToken=await login(s.student.email,s.student.password)
  const dash=await req('GET','/xpex/learning-dashboard?organization_slug='+ORG_SLUG,studentToken)
  const course=dash.courses.find((c:any)=>c.course_id===s.seeded.courseUuid)
  expect(course.activities.find((a:any)=>a.activity_uuid===ids.mapa).complete).toBe(true)
  expect(course.activities.filter((a:any)=>a.journey_role).length).toBe(9)
  await page.screenshot({path:testInfo.outputPath('guided-progress-native.png')})
})

/** Actual browser + REST readback, on a disposable branch-built instance. */
import { test, expect } from '../../../core/fixtures'
import { setupScenario, Scenario } from '../scenario'
import { TaskContents, getUserSubmission } from '../api'
import { req } from '../../../core/client'
import { BASE_URL, ORG_SLUG } from '../../../core/instance'
import { ADMIN_STATE, STUDENT_STATE } from '../../../core/sharedAuth'
import type { Page } from '@playwright/test'

test.use({ storageState: STUDENT_STATE })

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

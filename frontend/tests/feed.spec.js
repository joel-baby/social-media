import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'

test('register, publish, read as a guest, and delete as the author', async ({ page }) => {
  const username = `smoke_${randomUUID().slice(0, 8)}`
  const password = randomUUID()
  const content = `Browser smoke test by ${username}`

  await page.goto('/')
  await page.getByRole('button', { name: 'New here? Create an account' }).click()
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Email').fill(`${username}@example.com`)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Create account', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Your profile' })).toBeVisible()

  await page.getByLabel('Write a post').fill(content)
  await page.getByRole('button', { name: 'Publish post' }).click()
  const post = page.getByRole('article').filter({ hasText: content })
  await expect(post).toBeVisible()
  await expect(post.getByRole('heading', { name: `@${username}` })).toBeVisible()

  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  await expect(post).toBeVisible()
  await expect(post.getByRole('button', { name: /delete/i })).toHaveCount(0)

  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Your profile' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Your profile' })).toBeVisible()
  page.once('dialog', (dialog) => dialog.accept())
  await post.getByRole('button', { name: `Delete post by ${username}` }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Post deleted.' })).toBeVisible()
  await expect(post).toHaveCount(0)
})

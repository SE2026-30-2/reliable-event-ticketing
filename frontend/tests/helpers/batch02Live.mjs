// Shared helpers for the BATCH-02 live Web regression (real Identity/Ticketing/PostgreSQL/Kafka + local SMTP sink).
// No credentials are stored here: fixture passwords come from SEED_*_PASSWORD in the process environment.
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

export const IDENTITY = process.env.IDENTITY_URL || 'http://localhost:8087';
export const TICKETING = process.env.TICKETING_URL || 'http://localhost:8091';
const repoRoot = path.resolve(import.meta.dirname, '..', '..', '..');
const mailDir = path.join(repoRoot, '.local', 'dev-mail');

export const seedPassword = (group) => {
  const value = process.env[`SEED_${group}_PASSWORD`];
  if (!value) throw new Error(`SEED_${group}_PASSWORD must be set in the environment (see .env.example)`);
  return value;
};
export const roster = () => JSON.parse(fs.readFileSync(path.join(repoRoot, 'backend/identity-service/scripts/standard-dataset-roster.json'), 'utf8'));
export const fixtures = () => JSON.parse(fs.readFileSync(path.join(repoRoot, '.local/standard-dataset/ticketing-fixtures.json'), 'utf8'));
export const credentialGroup = (roles) => (roles.includes('ADMIN') ? 'ADMIN' : roles.includes('ORGANIZER') ? 'ORGANIZER' : 'USER');
export const stableAccount = (roleSet, status = 'ACTIVE', emailVerified = true) => {
  const a = roster().find((x) => x.roleSet === roleSet && x.status === status && x.emailVerified === emailVerified);
  if (!a) throw new Error(`No dataset account for ${roleSet}/${status}/${emailVerified}`);
  return { ...a, password: seedPassword(credentialGroup(a.roles)) };
};

export function psql(db, sql) {
  const container = db === 'identity' ? 'postgres-identity-service' : 'postgres-ticketing-platform';
  const name = db === 'identity' ? 'identity_service' : 'ticketing_platform';
  return execFileSync('docker', ['exec', container, 'psql', '-U', 'postgres', '-d', name, '-tAc', sql], { encoding: 'utf8' }).trim();
}

function decodeBody(raw) {
  if (!/^Content-Transfer-Encoding:\s*quoted-printable/im.test(raw)) return raw;
  return raw.replace(/=\r?\n/g, '').replace(/=([0-9A-F]{2})/gi, (_, h) => String.fromCharCode(parseInt(h, 16)));
}
/** Newest captured message for `recipient` created at/after `sinceMs` whose subject contains `subjectPart`. Never logs bodies. */
export async function waitForMail(recipient, subjectPart, sinceMs, timeoutMs = 30000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const hits = fs.readdirSync(mailDir)
      .filter((f) => f.toLowerCase().includes(recipient.toLowerCase().replace(/[^a-z0-9@._-]/g, '_')))
      .map((f) => ({ f, t: fs.statSync(path.join(mailDir, f)).mtimeMs }))
      .filter((x) => x.t >= sinceMs).sort((a, b) => b.t - a.t);
    for (const h of hits) {
      const body = decodeBody(fs.readFileSync(path.join(mailDir, h.f), 'utf8'));
      if (new RegExp(`^Subject:.*${subjectPart}`, 'im').test(body)) {
        const link = /(https?:\/\/[^\s]+\?token=[^\s]+)/.exec(body)?.[1];
        return { file: h.f, link, token: link ? new URL(link).searchParams.get('token') : undefined };
      }
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`No "${subjectPart}" mail captured for ${recipient} within ${timeoutMs}ms`);
}
export const mailCount = (recipient, subjectPart) => fs.readdirSync(mailDir).filter((f) => f.toLowerCase().includes(recipient.toLowerCase()) && new RegExp(`^Subject:.*${subjectPart}`, 'im').test(fs.readFileSync(path.join(mailDir, f), 'utf8'))).length;

export async function api(method, url, { token, body } = {}) {
  const res = await fetch(url, { method, headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) });
  const text = await res.text(); let data; try { data = JSON.parse(text); } catch { data = text; }
  return { status: res.status, data, headers: res.headers };
}
export async function apiLogin(email, password) {
  const r = await api('POST', `${IDENTITY}/api/user/login`, { body: { email, password } });
  return r;
}

let qaCounter = 0;
export const newQaAccount = (label) => ({
  email: `qa-${label}-${Date.now().toString(36)}${qaCounter++}@qa.local`,
  password: `Qa!${Date.now().toString(36)}Zx9`, fullName: `Nguyễn Văn Kiểm Thử ${label}`,
});
/** Deletes only accounts this run created (@qa.local, explicit list). Audit/security history is not rewritten. */
export function cleanupQaAccounts(emails) {
  for (const e of emails) {
    if (!/^qa-[a-z0-9.-]+@qa\.local$/.test(e)) continue;
    psql('identity', `DELETE FROM users WHERE email='${e}'`);
  }
}
export async function uiLogin(page, email, password) {
  await page.goto('/login');
  await page.locator('#email').fill(email);
  await page.locator('#password').fill(password);
  await page.locator('button[type=submit]').click();
}

/** psql against an arbitrary database of the identity PostgreSQL container (used for the disposable QA database only). */
export function psqlDb(dbName, sql) {
  if (!/^identity_qa_[a-z]+$/.test(dbName)) throw new Error('psqlDb is restricted to disposable identity_qa_* databases');
  return execFileSync('docker', ['exec', 'postgres-identity-service', 'psql', '-U', 'postgres', '-d', dbName, '-tAc', sql], { encoding: 'utf8' }).trim();
}

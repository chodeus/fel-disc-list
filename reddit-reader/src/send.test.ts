import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { afterEach, mock, test } from 'node:test';
import { inputsFor, startBuild } from './send.ts';

const body = 'Intro\n\nList of P7-FEL films:\n\n1. One \\[2001\\]\n2. Two \\[2002\\]\n\nA note';
const inputs = { films: 'One [2001]\nTwo [2002]', unread: '1', deleted: 'false' };

afterEach(() => mock.restoreAll());

test('sends only the film titles and a count of the other lines', () => {
  assert.deepEqual(inputsFor({ body, removed: false }), inputs);
});

test('asks for removal when the post is deleted or removed', () => {
  const gone = { films: '', unread: '0', deleted: 'true' };
  assert.deepEqual(inputsFor({ body: '[deleted]', removed: false }), gone);
  assert.deepEqual(inputsFor({ body, removed: false, removedByCategory: 'deleted' }), gone);
  assert.deepEqual(inputsFor({ body, removed: true }), gone);
});

test('sends nothing when the post is there but holds no list', () => {
  assert.throws(() => inputsFor({ body: 'New text', removed: false }), /no film list/);
  assert.throws(() => inputsFor({ removed: false }), /no film list/);
});

test('starts the build workflow with inputs that it declares', async () => {
  const request = mock.method(globalThis, 'fetch', async () => new Response('{}'));
  await startBuild(inputs, 'secret');

  const [address, options] = request.mock.calls[0]!.arguments as [string, RequestInit];
  const [, file] = /\/repos\/chodeus\/fel-disc-list\/actions\/workflows\/([\w.]+)\/dispatches$/.exec(address)!;
  const workflow = readFileSync(new URL(`../../.github/workflows/${file}`, import.meta.url), 'utf8');
  const declared = /\n {4}inputs:\n((?: {6}.*\n)+)/.exec(workflow)![1]!.matchAll(/^ {6}(\w+):/gm);
  const sent = JSON.parse(options.body as string);
  assert.deepEqual(sent, { ref: 'main', inputs });
  assert.deepEqual(Object.keys(sent.inputs).sort(), [...declared].map((match) => match[1]).sort());
  assert.equal(new Headers(options.headers).get('Authorization'), 'Bearer secret');
});

test('reports an answer that is not a success', async () => {
  mock.method(globalThis, 'fetch', async () => new Response('Bad credentials', { status: 401 }));
  await assert.rejects(startBuild(inputs, 'secret'), (error: Error) => {
    assert.match(error.message, /401: Bad credentials/);
    assert.doesNotMatch(error.message, /secret/);
    return true;
  });
});

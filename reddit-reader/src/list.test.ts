import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readList } from './list.ts';

test('reads films from plain and markdown lines after the heading only', () => {
  const body = [
    'Intro film [1999]',
    'List of P7-FEL films:',
    '',
    'Plain [2001]',
    '* Bullet AKA M\\*A\\*S\\*H \\[1970\\]',
    'Lock, Stock &amp; Barrel \\[1998\\]',
    '3. 10 Cloverfield Lane \\[2016\\]',
    'A closing note',
  ].join('\n');

  assert.deepEqual(readList(body), {
    films: ['Plain [2001]', 'Bullet AKA M*A*S*H [1970]', 'Lock, Stock & Barrel [1998]', '10 Cloverfield Lane [2016]'],
    others: ['A closing note'],
  });
});

test('finds no films when the heading is missing', () => {
  assert.deepEqual(readList('Film [2001]'), { films: [], others: [] });
});

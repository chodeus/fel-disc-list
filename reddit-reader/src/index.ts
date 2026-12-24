import { serve } from '@hono/node-server';
import { createServer, getServerPort, reddit } from '@devvit/web/server';
import type { UiResponse } from '@devvit/web/shared';
import { Hono } from 'hono';
import { readList } from './list';

const POST_ID = 't3_1j3lgw2';

async function report(): Promise<string> {
  try {
    const post = await reddit.getPostById(POST_ID);
    const { films, others } = readList(post.body ?? '');
    console.log(`r/${post.subredditName}: ${post.body?.length ?? 0} characters`);
    console.log(`${films.length} films, first: ${films.slice(0, 3).join(' | ')}`);
    console.log(`${others.length} other lines: ${others.slice(0, 5).join(' | ')}`);
    return films.length ? `Read ${films.length} films.` : 'Read the post, but found no films.';
  } catch (error) {
    console.error(error);
    return `Could not read the post: ${error instanceof Error ? error.message : error}`;
  }
}

const app = new Hono();
app.post('/internal/menu/read-list', async (c) => c.json<UiResponse>({ showToast: await report() }));

serve({ fetch: app.fetch, createServer, port: getServerPort() });

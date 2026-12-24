import { serve } from '@hono/node-server';
import { createServer, getServerPort, reddit, settings } from '@devvit/web/server';
import type { TaskResponse } from '@devvit/web/server';
import type { UiResponse } from '@devvit/web/shared';
import { Hono } from 'hono';
import { inputsFor, startBuild } from './send';

const POST_ID = 't3_1j3lgw2';

async function update(): Promise<string> {
  const token = await settings.get<string>('githubToken');
  if (!token) throw new Error('The GitHub token is not set.');
  const inputs = inputsFor(await reddit.getPostById(POST_ID));
  await startBuild(inputs, token);
  if (inputs.deleted === 'true') return 'The post was deleted. Asked the website to remove its films.';
  return `Sent ${inputs.films.split('\n').length} films; ${inputs.unread} other lines.`;
}

const app = new Hono();

app.post('/internal/menu/update', async (c) => {
  try {
    return c.json<UiResponse>({ showToast: await update() });
  } catch (error) {
    console.error(error);
    const reason = error instanceof Error ? error.message : String(error);
    return c.json<UiResponse>({ showToast: `Not updated: ${reason}` });
  }
});

app.post('/internal/scheduler/update', async (c) => {
  try {
    console.log(await update());
    return c.json<TaskResponse>({});
  } catch (error) {
    console.error(error);
    return c.json<TaskResponse>({}, 500);
  }
});

serve({ fetch: app.fetch, createServer, port: getServerPort() });

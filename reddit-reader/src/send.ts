import { readList } from './list.ts';

const BUILD =
  'https://api.github.com/repos/chodeus/fel-disc-list/actions/workflows/build.yml/dispatches';

export type ListPost = {
  body?: string | undefined;
  removed: boolean;
  removedByCategory?: string | undefined;
};
export type Inputs = { films: string; unread: string; deleted: string };

/** Return what to send for the post; throw when it holds no list. */
export function inputsFor(post: ListPost): Inputs {
  const gone = post.body === '[deleted]' || post.body === '[removed]';
  if (post.removed || post.removedByCategory || gone) {
    return { films: '', unread: '0', deleted: 'true' };
  }
  const { films, others } = readList(post.body ?? '');
  if (!films.length) throw new Error('The post holds no film list.');
  return { films: films.join('\n'), unread: String(others.length), deleted: 'false' };
}

export async function startBuild(inputs: Inputs, token: string): Promise<void> {
  const response = await fetch(BUILD, {
    method: 'POST',
    headers: {
      Accept: 'application/vnd.github+json',
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
      'User-Agent': 'fel-list-reader',
    },
    body: JSON.stringify({ ref: 'main', inputs }),
  });
  if (!response.ok) {
    throw new Error(`GitHub answered ${response.status}: ${(await response.text()).slice(0, 200)}`);
  }
}

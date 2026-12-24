const START = 'List of P7-FEL films:';

/** Return the films, and the other lines, that follow the list heading. */
export function readList(body: string): { films: string[]; others: string[] } {
  const list = body.split(START)[1] ?? '';
  const lines = list
    .split('\n')
    // Reddit returns markdown: "1. Name \[1999\]" and "&amp;".
    .map((line) => line.replace(/\\(?=[^\w\s])/g, '').replace(/&amp;/g, '&'))
    .map((line) => line.replace(/^\s*(?:[*-]|\d+\.)\s+/, '').trim())
    .filter(Boolean);
  const isFilm = (line: string) => /\S\s*\[\d{4}\]$/.test(line);
  return { films: lines.filter(isFilm), others: lines.filter((line) => !isFilm(line)) };
}

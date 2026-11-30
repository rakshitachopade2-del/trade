const parameter = (key: string) => new URLSearchParams(window.location.search).get(key);
export const pinnedCapture = () => parameter('capture_at');
export const pinnedReview = () => parameter('review_at');

export function captureQuery(at?: string | null, reviewAt?: string | null) {
  if (at == null) return '';
  const query = new URLSearchParams({ as_of: at });
  if (reviewAt == null) query.set('later_review', 'true');
  else query.set('review_at', reviewAt);
  return '?' + query;
}
export function captureLink(asOf: string, panel: 'relative' | 'charts' | 'moves', reviewAt?: string | null) {
  const query = new URLSearchParams({ capture_at: asOf });
  if (reviewAt != null) query.set('review_at', reviewAt);
  return '/desk?' + query + (panel === 'relative' ? '#strategies/relative' : '#' + panel);
}

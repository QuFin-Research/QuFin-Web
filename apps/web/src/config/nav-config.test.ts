import { describe, expect, it } from 'vitest';
import { navGroups } from './nav-config';

describe('the side menu', () => {
  it('keeps the Data sources page: it lists what needs a licence for commercial use', () => {
    const items = navGroups.flatMap((group) => group.items);
    const item = items.find((i) => i.url === '/dashboard/data-sources');
    expect(item).toMatchObject({ title: 'Data sources', icon: 'world' });
  });
});

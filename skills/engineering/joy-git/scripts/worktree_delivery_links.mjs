const fields = ['provider', 'kind', 'id', 'url', 'status', 'observed_at'];

function identity(link) {
  return `${link.provider}\u0000${link.kind}\u0000${link.id}`;
}

function sameSnapshot(left, right) {
  return fields.every(field => left[field] === right[field]);
}

export function deliveryLinkChanges(originalLinks, desiredLinks) {
  const desiredIdentities = new Set(desiredLinks.map(identity));
  const originalByIdentity = new Map(originalLinks.map(link => [identity(link), link]));
  return {
    updates: desiredLinks.filter(link => {
      const previous = originalByIdentity.get(identity(link));
      return !previous || !sameSnapshot(previous, link);
    }),
    removals: originalLinks
      .filter(link => !desiredIdentities.has(identity(link)))
      .map(({provider, kind, id, observed_at}) => ({provider, kind, id, observed_at})),
  };
}

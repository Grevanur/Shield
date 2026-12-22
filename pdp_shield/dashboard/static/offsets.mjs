// The API reports Python character indices, which count Unicode code points.
export function splitSpans(text, findings) {
  const chars = Array.from(text);
  const parts = [];
  let cursor = 0;
  for (const hit of [...findings].sort((a, b) => a.start - b.start)) {
    if (!Number.isInteger(hit.start) || !Number.isInteger(hit.end)
        || hit.start < cursor || hit.end <= hit.start || hit.end > chars.length) {
      throw new RangeError("Invalid detection offsets");
    }
    parts.push({text: chars.slice(cursor, hit.start).join(""), entity: null});
    parts.push({text: chars.slice(hit.start, hit.end).join(""), entity: hit.entity_type});
    cursor = hit.end;
  }
  parts.push({text: chars.slice(cursor).join(""), entity: null});
  return parts;
}

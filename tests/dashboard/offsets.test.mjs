import assert from "node:assert/strict";
import test from "node:test";

import {splitSpans} from "../../pdp_shield/dashboard/static/offsets.mjs";

test("uses backend code-point offsets with emoji and keeps text around multiple spans", () => {
  const parts = splitSpans("🧪 A to B", [
    {entity_type: "EMAIL", start: 7, end: 8},
    {entity_type: "US_PHONE", start: 2, end: 3},
  ]);
  assert.equal(parts.map((part) => part.text).join(""), "🧪 A to B");
  assert.deepEqual(parts.filter((part) => part.entity).map((part) => part.text), ["A", "B"]);
});

test("rejects overlapping or out-of-range offsets rather than highlighting wrong content", () => {
  assert.throws(() => splitSpans("🧪A", [{start: 1, end: 3}]), RangeError);
  assert.throws(() => splitSpans("ABC", [{start: 0, end: 2}, {start: 1, end: 3}]), RangeError);
});

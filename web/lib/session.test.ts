import { test } from "node:test";
import assert from "node:assert/strict";
import { makeSession, passwordMatches, safeEqual, verifySession } from "./session.ts";
import { parseTickers } from "./strategies.ts";

const SECRET = "x".repeat(40);

test("a fresh session verifies, a tampered or expired one does not", async () => {
  const s = await makeSession(SECRET);
  assert.equal(await verifySession(s, SECRET), true);
  assert.equal(await verifySession(s, "y".repeat(40)), false);
  const [exp, sig] = s.split(".");
  assert.equal(await verifySession(`${Number(exp) + 1}.${sig}`, SECRET), false);
  assert.equal(await verifySession(s + ".x", SECRET), false);
  assert.equal(await verifySession(s, SECRET, Date.now() + 31 * 86400_000), false);
  assert.equal(await verifySession(undefined, SECRET), false);
  assert.equal(await verifySession(s, ""), false);
});

test("password check", async () => {
  assert.equal(await passwordMatches("correct horse", "correct horse", SECRET), true);
  assert.equal(await passwordMatches("correct hors", "correct horse", SECRET), false);
  assert.equal(safeEqual("abc", "abc"), true);
  assert.equal(safeEqual("abc", "abd"), false);
  assert.equal(safeEqual("abc", "abcd"), false);
});

test("tickers are cleaned and checked", () => {
  assert.deepEqual(parseTickers(" spy, aapl  msft spy "), ["SPY", "AAPL", "MSFT"]);
  assert.deepEqual(parseTickers("BRK-B ^GSPC"), ["BRK-B", "^GSPC"]);
  assert.throws(() => parseTickers(""));
  assert.throws(() => parseTickers("SPY; echo hi"));
  assert.throws(() => parseTickers(Array.from({ length: 21 }, (_, i) => `T${i}`).join(" ")));
});

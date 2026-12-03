/* Deterministic PRNG twin of playzone/games/rng.py (mulberry32).
   Both sides must produce identical sequences for 2048 replay validation. */
(function () {
  "use strict";

  function mulberry32(seed) {
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      var t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1) >>> 0;
      t = (t + (Math.imul(t ^ (t >>> 7), t | 61) >>> 0)) >>> 0;
      t = (t ^ a) >>> 0;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  window.PZ = window.PZ || {};
  PZ.rng = { mulberry32: mulberry32 };
})();

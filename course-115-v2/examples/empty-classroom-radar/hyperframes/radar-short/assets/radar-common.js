/* 「空教室雷達」短影音共用小工具。全部是確定性的（不用亂數、不用時鐘），任意時間點 seek 都畫得一樣。 */
(function () {
  /* 數字計數器外掛：tl.to(el, { numText: { from, to, digits, prefix, suffix } })
     用外掛的 render（而不是 onUpdate），任意 seek 都會正確重畫（沿用 W13 動畫的寫法） */
  if (window.gsap) {
    gsap.registerPlugin({
      name: "numText",
      init: function (target, v) {
        this._t = target; this._a = +v.from; this._b = +v.to;
        this._d = v.digits || 0; this._p = v.prefix || ""; this._s = v.suffix || "";
        return true;
      },
      render: function (ratio, data) {
        var x = data._a + (data._b - data._a) * ratio;
        data._t.textContent = data._p + x.toFixed(data._d) + data._s;
      },
    });
  }

  /* 每個場景都用同一組進場／退場／計數寫法 */
  function helpers(tl) {
    return {
      inn: function (t, sel, dur, from) {
        tl.fromTo(sel, Object.assign({ opacity: 0, y: 18 }, from || {}),
          { opacity: 1, y: 0, scale: 1, duration: dur || 0.5, ease: "power3.out" }, t);
      },
      out: function (t, sel, dur) {
        tl.to(sel, { opacity: 0, duration: dur || 0.3, ease: "power2.in" }, t);
      },
      count: function (node, t, a, b, dur, digits) {
        tl.to(node, { numText: { from: a, to: b, digits: digits || 0 }, duration: dur, ease: "power2.out" }, t);
      },
      /* Ken Burns：把 720×1280 的截圖放進寬 W 的卡片，鏡頭對準截圖上的區域 (rx, ry, 寬 rw) */
      shot: function (sel, W, rx, ry, rw) {
        var s = W / rw;
        return { x: -rx * s, y: -ry * s, scale: s, transformOrigin: "0 0" };
      },
    };
  }
  window.RADAR = { helpers: helpers };
})();

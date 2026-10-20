// AI评车 · 懂车帝实测数据抓取（浏览器内执行，纯提取逻辑）
// 用法（mac_computer_use_tool plane="bu"）：
//   1) bu.navigate("https://www.dongchedi.com/test/<series_id>")
//   2) 若当前页 metrics 为空且 tabs 含「基础性能」：导航到 /test/<id>-<eval_id>-property 再执行本 JS
//   3) 若需安全得分：导航到 /test/<id>-<eval_id>-safe，用 fetch_test_safe_bu.js 提取文本得分
// 数据 100% 来自懂车帝实测页 __NEXT_DATA__，含 source 链接，可复核。curl 被风控返回空，必须走浏览器。
(function () {
  function getJSON() {
    var d = window.__NEXT_DATA__;
    if (!d || !d.props || !d.props.pageProps) return null;
    var raw = d.props.pageProps.evalInfo;
    return typeof raw === "string" ? JSON.parse(raw) : raw;
  }
  var pp = window.__NEXT_DATA__.props.pageProps;
  var ei = getJSON();
  var head = pp.seriesHead || {};
  var cards = (ei && ei.card_list || []).map(function (c) {
    if (c.type === 1199 && c.info && c.info.title) {
      var info = c.info;
      var o = {
        title: info.title,
        code: info.code || "",
        value: (info.data && (info.data.text || info.data.value)) || ""
      };
      if (info.sub_data && info.sub_data.text)
        o.sub = (info.sub_data.name || "") + ":" + info.sub_data.text;
      return o;
    }
    return null;
  }).filter(Boolean);
  var tabs = (pp.evalTabList || []).map(function (t) {
    return { title: t.title, eval_id: t.eval_id_str, cars: (t.car_list || []).map(function (c) { return c.car_name; }) };
  });
  return JSON.stringify({
    series_id: head.series_id || pp.seriesId,
    series_name: head.series_name,
    brand_name: head.brand_name,
    car_type: head.car_type,
    price: head.official_price,
    dealer_price: head.dealer_price,
    source: window.location.href,
    tabs: tabs,
    metrics: cards
  });
})()

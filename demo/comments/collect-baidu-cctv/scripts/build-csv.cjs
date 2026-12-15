const fs = require('fs');
const path = require('path');
const ROOT = path.resolve(__dirname, '..');
const EVID = path.join(ROOT, 'evidence');
const SRC = path.join(ROOT, '..', '..', '..', 'dist', 'data', 'events.json');
const events = JSON.parse(fs.readFileSync(SRC, 'utf8')).events;
function loadThread(tag) {
  const raw = fs.readFileSync(path.join(EVID, 'comments-' + tag + '.json'), 'utf8');
  const s = raw.indexOf('{'), e = raw.lastIndexOf('}');
  return JSON.parse(raw.slice(s, e + 1));
}
const CONFIG = [
  {
    eventId: 'e-20261215-004', slug: 'xiaofei', platform: '百度',
    threads: [
      {tag:'11292911670-p1', inc:/./, exc:/^$/},
      {tag:'11295538851-p1', inc:/./, exc:/^$/},
      {tag:'11295568694-p1', inc:/./, exc:/^$/},
      {tag:'11296108985-p1', inc:/./, exc:/^$/}
    ],
    maxPerThread: 999
  },
  {
    eventId: 'e-20261215-204', slug: 'dizhen', platform: '百度',
    threads: [
      {tag:'11295000133-p1', inc:/捐|善|甘肃|会宁|灾区|同胞|祈福|平安|难关|爱心|慈善|共度|渡过/, exc:/潘爱零|潘展乐/},
      {tag:'11292274867-p1', inc:/加油|平安|祈福|安息|节哀|默哀|逝者|遇难|捐|支援|救灾|救援|同胞|度过|难关|共度|保重|天佑|爱心|善|希望雪早点停|雪上加霜|下雪|冷|寒/, exc:/预测|频率段|中科院|美国日本|算个屁|穷塌|不穷|别a了/},
      {tag:'11292915639-p1', inc:/./, exc:/^$/},
      {tag:'11291035901-p1', inc:/平安|安息|节哀|默哀|逝者|祈福|加油|同胞|灾区|救灾|救援|捐|支援|度过|难关|共度|保重|天佑|爱心|善|遇难/, exc:/预测|频率段|中科院|美国日本|算个屁|5.8级地震是中强震/}
    ],
    maxPerThread: 999
  },
  {
    eventId: 'e-20261215-205', slug: 'zhijia', platform: '百度',
    threads: [
      {tag:'11269762987-p1', inc:/智驾|智驶|智架|辅助驾驶|自动驾驶|FSD|L2|L3|收费|订阅|买断|免费|软件|硬件|兜底|责任|特斯拉|小鹏|小米|华为|鸿蒙|比亚迪|蔚来|理想|问界|车企|车价|算力|功能|会员|VIP|割韭菜|涨价|月费|年费|升级|钱|付费|出事|事故|赔偿|撞/, exc:/^$/},
      {tag:'11273007796-p1', inc:/智驾|智驶|智架|辅助驾驶|自动驾驶|FSD|L2|L3|收费|订阅|买断|免费|软件|硬件|兜底|责任|特斯拉|小鹏|小米|华为|鸿蒙|比亚迪|蔚来|理想|问界|车企|车价|算力|功能|会员|VIP|割韭菜|涨价|月费|年费|升级|钱|付费|出事|事故|赔偿|撞/, exc:/^$/},
      {tag:'11270745162-p1', inc:/智驾|智驶|智架|辅助驾驶|自动驾驶|FSD|L2|L3|收费|订阅|买断|免费|软件|硬件|兜底|责任|特斯拉|小鹏|小米|华为|鸿蒙|比亚迪|蔚来|理想|问界|车企|车价|算力|功能|会员|VIP|割韭菜|涨价|月费|年费|升级|钱|付费|出事|事故|赔偿|撞/, exc:/^$/},
      {tag:'11272559906-p1', inc:/智驾|智驶|智架|辅助驾驶|自动驾驶|FSD|L2|L3|收费|订阅|买断|免费|软件|硬件|兜底|责任|特斯拉|小鹏|小米|华为|鸿蒙|比亚迪|蔚来|理想|问界|车企|车价|算力|功能|会员|VIP|割韭菜|涨价|月费|年费|升级|钱|付费|出事|事故|赔偿|撞/, exc:/^$/}
    ],
    maxPerThread: 15
  }
];
function csvField(v) {
  const s = String(v);
  if (/[",\r\n]/.test(s) || /^[=+\-@]/.test(s) || /^\s|\s$/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
  return s;
}
fs.mkdirSync(path.join(ROOT, 'scripts'), {recursive: true});
const summary = [];
for (const cfg of CONFIG) {
  const rows = [];
  const seen = new Set();
  const breakdown = [];
  for (const th of cfg.threads) {
    const j = loadThread(th.tag);
    let kept = 0;
    for (const c of j.comments) {
      const text = String(c.text || '').replace(/\u00a0/g, ' ').trim();
      const user = String(c.user || '').trim();
      if (!text || !user) continue;
      if (!th.inc.test(text) || th.exc.test(text)) continue;
      if (kept >= cfg.maxPerThread) break;
      const key = user + '\u0000' + text;
      if (seen.has(key)) continue;
      seen.add(key);
      let likes = Number.isFinite(c.likes) ? c.likes : 0;
      const time = String(c.time || '').trim();
      rows.push({user, platform: cfg.platform, time, text, likes});
      kept++;
    }
    breakdown.push({tid: j.url.match(/\/p\/(\d+)/) ? j.url.match(/\/p\/(\d+)/)[1] : th.tag, title: j.title, url: j.url, totalOnPage: j.count, kept});
  }
  const file = 'baidu_' + cfg.eventId + '_' + cfg.slug + '.csv';
  const lines = ['user,platform,time,text,likes'];
  for (const r of rows) lines.push([r.user, r.platform, r.time, r.text, r.likes].map(csvField).join(','));
  fs.writeFileSync(path.join(ROOT, file), lines.join('\r\n') + '\r\n', 'utf8');
  const ev = events.find(e => e.id === cfg.eventId);
  summary.push({file, eventId: cfg.eventId, title: ev && ev.title, count: rows.length, breakdown});
  console.log(file, 'count=' + rows.length, 'title=' + (ev && ev.title));
  for (const b of breakdown) console.log('   tid=' + b.tid, 'kept=' + b.kept + '/' + b.totalOnPage, '|', b.title);
}
fs.writeFileSync(path.join(EVID, 'selected-summary.json'), JSON.stringify(summary, null, 2), 'utf8');

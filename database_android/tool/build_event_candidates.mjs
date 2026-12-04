// 閲覧用のGoogleスクリプト2本に、イベント別候補の公開用の読み出しを組み込む。--check は、配布版が生成元と同じかだけを確かめる。
import fs from 'node:fs';
const root=new URL('./',import.meta.url);
const source=fs.readFileSync(new URL('event_candidates_projection.js',root),'utf8').replace(/\r\n/g,'\n').trim();
const check=process.argv.includes('--check');
for(const name of ['viewer_drive_script.gs','viewer_drive_script_readonly.gs']) {
  const path=new URL(name,root);
  const original=fs.readFileSync(path,'utf8').replace(/\r\n/g,'\n');
  let text=original.replace(/\n*\/\/ BEGIN EVENT_CANDIDATES\n[\s\S]*?\/\/ END EVENT_CANDIDATES\n*/,'\n\n');
  if(!text.includes("if (key === 'event-candidates')")) {
    text=text.replace("  if (key === 'daily-learning') return readDailyLearning();",
      "  if (key === 'daily-learning') return readDailyLearning();\n  if (key === 'event-candidates') return readEventCandidates();");
  }
  // build_daily_learning.mjs は // BEGIN DAILY_LEARNING を // BEGIN EVENT_HISTORY_SHARED の直前へ配置するため、
  // このブロックは // BEGIN DAILY_LEARNING の直前に置く（3つの生成スクリプトが互いに干渉しない）。
  const anchor=text.indexOf('// BEGIN DAILY_LEARNING');
  if(anchor<0) throw Error(`${name}に DAILY_LEARNING の印がありません。`);
  text=text.slice(0,anchor).trimEnd()+`\n\n// BEGIN EVENT_CANDIDATES\n${source}\n// END EVENT_CANDIDATES\n\n`+text.slice(anchor);
  if(check) { if(text!==original) throw Error(`${name}を再生成してください（node tool/build_event_candidates.mjs）。`); }
  else fs.writeFileSync(path,text);
}

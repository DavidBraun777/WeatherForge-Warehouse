'use strict';
const $ = id => document.getElementById(id);
const data = JSON.parse($('records').textContent);
const {atlas, counties, phases, facts, report, check, base} = data;
const names = Object.fromEntries(counties.map(c => [c.fips, c.name]));
const sourceBQ = atlas.snapshot_id === report.snapshot_id;
const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const hazards = ['flash flood', 'hail', 'thunderstorm wind', 'tornado'];
const format = n => n.toLocaleString('en-US');
const title = s => s.charAt(0).toUpperCase() + s.slice(1);
const icons = {
  map:'M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16m6-14v16',
  layers:'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  replay:'M3 4v6h6M3.5 10a9 9 0 1 1 .8 7M12 7v5l4 2',
  external:'M6 18L18 6M6 6h12v12', download:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
  chevron:'M6 9l6 6 6-6', calendar:'M3 5h18v16H3zM7 3v4m10-4v4M3 10h18',
  flood:'M2 14q2.5-3 5 0t5 0 5 0 5 0M2 19q2.5-3 5 0t5 0 5 0 5 0M7 9l5-6 5 6',
  hail:'M5 14a4 4 0 1 1 1-8 6 6 0 0 1 11 1 3.5 3.5 0 0 1 2 7M9 14h.3m4.7 0h.3M6 19h.3m5 0h.3m5 0h.3',
  wind:'M3 8h9a3 3 0 1 0-3-3M2 12h17a2.5 2.5 0 1 0-2-4M4 16h9a3 3 0 1 1-3 3',
  tornado:'M2 4h20M5 8h15M7 12h10M9 16h4M7 20h2',
  fit:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',
  info:'M12 11v5m0-9v.3M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0',
  play:'M6 3l14 9-14 9Z', pause:'M7 4v16M17 4v16', tick:'M4 12l5 5L20 6'
};
function icon(name) {
  return `<svg viewBox="0 0 24 24" aria-hidden="true" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[name]}"/></svg>`;
}
document.querySelectorAll('[data-icon]').forEach(el => el.innerHTML = icon(el.dataset.icon));

// County views always operate on the selected document. No test records enter this array.
const state = {hazard: hazards[0], month: 0, county: '27137', peer: null, expanded: false, zoom: 1};
const colorSteps = ['#fdfdf9', '#c8e9e1', '#89cfc0', '#3a9e98', '#116d71', '#103d50'];
const ranges = ['0','1–2','3–5','6–10','11–20','21+'];
const palette = n => n == null ? 'url(#hatch)' : colorSteps[[0,2,5,10,20,Infinity].findIndex(max => n <= max)];
const period = () => state.month ? months[state.month - 1] + ' 2024' : '2024';
const labelCount = n => n == null ? 'Outside coverage' : `${n} ${n === 1 ? 'event' : 'events'}`;
function rankings() {
  const rows = atlas.rows.filter(r => r.hazard === state.hazard)
    .map(r => ({...r, n: state.month ? r.months[state.month - 1] : r.reported_events}))
    .sort((a,b) => b.n - a.n || a.county_fips.localeCompare(b.county_fips));
  let rank = 1;
  rows.forEach((r,i) => {
    if (i && rows[i-1].n !== r.n) rank = i+1;
    r.rank = state.month ? rank : r.county_rank;
  });
  return rows;
}
const find = (rows, fips) => rows.find(r => r.county_fips === fips);
const optionList = counties.slice().sort((a,b) => a.name.localeCompare(b.name))
  .map(c => `<option value="${c.fips}">${c.name}</option>`).join('');
$('primary').innerHTML = $('secondary').innerHTML = optionList;
months.forEach((m,i) => $('month').add(new Option(m+' 2024', String(i+1))));
$('legend').innerHTML = ranges.map((r,i)=>`<span><i style="background:${colorSteps[i]}"></i>${r}</span>`).join('')+
  '<span><i class="hatch"></i>Outside coverage</span>';

function drawMap(rows) {
  const focus = counties.find(c => c.fips === state.county);
  const svg = $('map');
  const w = 500/state.zoom, h = 550/state.zoom;
  const left = Math.max(0, Math.min(500-w,focus.x-w/2));
  const top = Math.max(0, Math.min(550-h,focus.y-h/2));
  svg.setAttribute('viewBox', [left,top,w,h].join(' '));
  const draws = counties.map(c => {
    const n = find(rows,c.fips)?.n;
    const desc = c.name + ' County · ' + labelCount(n);
    return `<path data-fips="${c.fips}" aria-label="${desc}" class="county" fill="${palette(n)}" d="${c.path}"/>`;
  });
  // Noninteractive overlays leave each underlying polygon selectable.
  const markers = [state.peer,state.county].filter(Boolean).map(id => {
    const c = counties.find(x=>x.fips===id);
    const stroke = id === state.county ? '#e5582d' : '#7051ac';
    return `<g pointer-events="none"><path d="${c.path}" stroke="${stroke}" stroke-width="2.8" fill="none" vector-effect="non-scaling-stroke"/><circle cx="${c.x}" cy="${c.y}" r="${6/state.zoom}" stroke="white" stroke-width="2" fill="${stroke}" vector-effect="non-scaling-stroke"/></g>`;
  });
  svg.innerHTML = `<defs><pattern id="hatch" patternUnits="userSpaceOnUse" width="6" height="6"><rect width="6" height="6" fill="#dce4e4"/><path d="M0 6L6 0M-1 1L1 -1M5 7L7 5" stroke="#9badb2" stroke-width="1.2"/></pattern></defs>${draws.join('')}${markers.join('')}`;
  $('zoomIn').disabled = state.zoom >= 3;
  $('zoomOut').disabled = state.zoom <= 1;
  $('mapTitle').textContent = title(state.hazard) + ' · ' + period();
  $('mapSelected').textContent = names[state.county] + ' · ' + labelCount(find(rows,state.county)?.n);
  $('tip').hidden = true;
}
$('map').addEventListener('pointermove', e => {
  const tip = $('tip'), path = e.target.closest('[data-fips]');
  if (!path || e.pointerType === 'touch') { tip.hidden = true; return; }
  tip.textContent = path.getAttribute('aria-label');
  tip.hidden = false;
  const b = tip.parentElement.getBoundingClientRect();
  tip.style.left = Math.max(4,Math.min(b.width-tip.offsetWidth-4, e.clientX-b.left+14))+'px';
  tip.style.top = Math.max(2,e.clientY-b.top-44)+'px';
});
$('map').addEventListener('pointerleave',()=> $('tip').hidden=true);
$('map').addEventListener('click',e=>{if (e.target.dataset.fips) selectCounty(e.target.dataset.fips);});
$('zoomIn').onclick=()=>{state.zoom+=0.5;drawMap(rankings());};
$('zoomOut').onclick=()=>{state.zoom-=0.5;drawMap(rankings());};
$('fit').onclick=()=>{state.zoom=1;drawMap(rankings());};

function selectCounty(id) {
  if (id === state.peer) state.peer = state.county;
  state.county = id;
  renderMap();
}
function renderMetrics(rows) {
  const ids = [state.county, state.peer].filter(Boolean);
  $('primary').value=state.county;
  $('secondary').hidden = !state.peer;
  $('secondary').value = state.peer || '';
  Array.from($('secondary').options).forEach(o=>o.disabled = o.value === state.county);
  $('compare').textContent = state.peer ? 'Remove comparison' : '+ Compare counties';
  $('compare').setAttribute('aria-expanded', String(!!state.peer));
  $('countyMetrics').innerHTML = ids.map((id,i) => {
    const r = find(rows,id);
    const note = r ? (r.n ? `Rank ${r.rank} of 80` : 'No eligible reports') : 'Outside coverage';
    return `<div class="metric ${i?'peer':''}"><strong>${r?.n ?? '—'}</strong><span>${r ? (r.n===1?'event':'events') : 'No data'}<small>${note}</small></span></div>`;
  }).join('');
  const series=ids.map(id=>find(rows,id)?.months);
  const peak=Math.max(1,...series.filter(Boolean).flat());
  if (!series.some(Boolean)) {
    $('trend').innerHTML='<p class="empty">No series for this selection. A hatched county is outside the represented set for all four hazards.</p>';
    return;
  }
  const columns = months.map((m,index) => {
    const label = series.map((s,i)=>names[ids[i]] + ' ' + labelCount(s?.[index])).join(' · ');
    return `<button data-month="${index+1}" aria-label="${m} · ${label}" title="${m} · ${label}" aria-pressed="${state.month === index+1}">
      <span class="bars">${series.map((s,i)=>s ?
        `<i class="${i?'peer':''}" style="height:${s[index]/peak*100}%">${s[index]?`<em>${s[index]}</em>`:''}</i>` : '').join('')}</span>${m}</button>`;
  });
  $('trend').innerHTML=`<div class="trendHead"><span class="label">Events by start month</span>${state.month?'<button class="textAction" data-month="0">Full year</button>':''}</div><div class="columns">${columns.join('')}</div>`;
}
function renderTable(rows) {
  const limited = rows.filter(r=>r.rank<=5 && r.n>0);
  const visible = state.expanded ? rows : limited;
  $('rowCount').textContent = state.expanded ? '80 counties' : 'Top 5 ranks · ties included';
  $('expand').hidden=false;
  $('expand').textContent = state.expanded ? 'Top ranks' : 'All 80 counties';
  const lost = Math.max(0, limited.length-5);
  $('tieLabel').hidden = !lost;
  const highlight = lost && $('ties').checked;
  $('tableTitle').textContent = highlight ? `${lost} tied ${lost===1?'county':'counties'} omitted by a cap` : 'County rankings';
  $('ranking').innerHTML = visible.length ? visible.map((r,i)=>{
    const id=r.county_fips;
    const selected = id===state.county;
    return `<button data-id="${id}" aria-label="${names[id]}, ${labelCount(r.n)}, rank ${r.rank}" aria-pressed="${selected}"
        class="rank ${id===state.peer?'peer':''} ${highlight && i>=5 && r.rank<=5 && r.n>0 ? 'lost':''}">
       <span>${r.rank}</span><b>${names[id]}</b>
       <i><s style="width:${100*r.n/(rows[0].n||1)}%"></s></i><strong>${r.n}</strong></button>`;
  }).join('') : '<p class="empty">No eligible reports for this hazard in this month. Choose another period.</p>';
}
function renderMap() {
  const rows=rankings();
  document.querySelectorAll('[data-hazard]').forEach(el=>el.setAttribute('aria-pressed',String(state.hazard===el.dataset.hazard)));
  $('month').value=String(state.month);
  drawMap(rows);
  renderMetrics(rows);
  renderTable(rows);
  const total=rows.reduce((s,r)=>s+r.n,0);
  const withReports=rows.filter(r=>r.n>0).length;
  $('summaryStrip').innerHTML=[[total,title(state.hazard)+' events · '+period()],[withReports,'Counties with this hazard · '+period()],[809,'All four hazards · 2024'],[80,'Counties represented · 2024']].map(([n,t])=>`<div><strong>${n}</strong><span>${t}</span></div>`).join('');
}
$('coverageText').innerHTML = (sourceBQ ? '<b>Published BigQuery export.</b> One complete capture, verified in December 2026.' :
  '<b>Independent NOAA preview.</b> The statewide total of 809 and 24 leading rows match BigQuery. The full warehouse export is pending.') +
  ' Hatched counties lack coverage. Zero means no eligible reports. Counts do not measure insured losses.';
function setMonth(m) {
  state.month=m;
  $('ranking').scrollTop=0;
  $('ties').checked=false;
  renderMap();
}
$('month').onchange=e=>setMonth(Number(e.target.value));
$('trend').onclick=e=>{
  const b=e.target.closest('[data-month]');
  if (!b) return;
  const m=Number(b.dataset.month);
  setMonth(state.month===m?0:m);
  ($('trend').querySelector(`[data-month="${m}"]`)||$('month')).focus({preventScroll:true});
};
document.querySelectorAll('[data-hazard]').forEach(button=>button.onclick=()=>{
  state.hazard=button.dataset.hazard;
  if(!state.peer) state.county=rankings()[0].county_fips;
  state.zoom=1;
  setMonth(state.month);
});
$('compare').onclick=()=>{
  state.peer=state.peer?null:rankings().find(r=>r.county_fips!==state.county).county_fips;
  state.zoom=1;
  renderMap();
};
$('primary').onchange=e=>selectCounty(e.target.value);
$('secondary').onchange=e=>{state.peer=e.target.value;renderMap();};
$('ties').onchange=()=>renderTable(rankings());
$('expand').onclick=()=>{state.expanded=!state.expanded;$('ranking').scrollTop=0;renderTable(rankings());};
$('ranking').onclick=e=>{
  const row=e.target.closest('[data-id]');
  if(row) {
    selectCounty(row.dataset.id);
    $('ranking').querySelector(`[data-id="${state.county}"]`).focus({preventScroll:true});
  }
};

// Download numeric, year-specific public aggregates only.
function save(filename, text, type) {
  const url=URL.createObjectURL(new Blob([text],{type}));
  const a=document.createElement('a');
  a.href=url; a.download=atlas.snapshot_id+'_'+filename; a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
  document.querySelector('.download').open=false;
}
function exportCsv(monthly) {
  const out = ['snapshot_id,calendar_year,county_fips,county_name,hazard,' +
               (monthly?'month_number,reported_events':'reported_events,county_rank')];
  for (const row of atlas.rows) {
    const head=[atlas.snapshot_id,atlas.calendar_year,row.county_fips,row.county_name,row.hazard];
    if (monthly) row.months.forEach((n,i)=>out.push([...head,i+1,n].join(',')));
    else out.push([...head,row.reported_events,row.county_rank].join(','));
  }
  save(monthly?'monthly.csv':'annual.csv',out.join('\r\n')+'\r\n','text/csv;charset=utf-8');
}
$('annualDownload').onclick=()=>exportCsv(false);
$('monthlyDownload').hidden=false;
$('monthlyDownload').onclick=()=>exportCsv(true);
$('jsonDownload').onclick=()=>save('atlas.json',JSON.stringify(atlas),'application/json');
document.addEventListener('click',e=>{if (!e.target.closest('.download')) document.querySelector('.download').open=false;});
document.addEventListener('keydown',e=>{if(e.key==='Escape') document.querySelector('.download').open=false;});

// Lineage and playback always show retained BigQuery evidence, even in reference mode.
const stages = [
  {name:'Raw', count:facts.raw_annual_rows, unit:'annual source rows', title:'Keep the full year before filtering',
   body:'The source contains one or more location records per event. The warehouse preserves nine fields for the full year, then selects Minnesota county reports for four hazards. State code 27 and county type C exclude other states and zone reports.',
   trace:'A June flash flood in St. Louis County has state code 27 and county code 137. Together these identify county 27137.',
   stats:[[facts.raw_annual_rows,'Annual source rows'],[facts.excluded_scope_rows,'Outside scope'],[facts.eligible_raw_rows,'Eligible rows']],
   sql:'02_ingest', file:'p2_20261201_01/run-summary'},
  {name:'Curated', count:facts.curated_event_rows, unit:'distinct event facts',title:'Count an event once per capture',
   body:`${facts.repeated_event_id_groups} event IDs occur more than once. Counting location rows as events would overstate the total by ${facts.additional_source_row_occurrences} events, or ${(100*(facts.eligible_raw_rows/facts.curated_event_rows-1)).toFixed(1)}%. The build checks each ID for conflicting county, hazard and start time assignments.`,
   trace:'One event in the frozen replay contributes one fact. The key pairs the snapshot ID with the event ID. A separate measure preserves the number of supporting source rows.',
   stats:[[facts.eligible_raw_rows,'Location rows'],[facts.curated_event_rows,'Event facts'],[facts.joined_event_rows,'After dimension joins']],
   sql:'03_curate',file:'p3_20261202_01/lineage-trace'},
  {name:'Serving',count:report.monthly_rows,unit:'monthly counts',title:'Give every represented county a full calendar',
   body:'Each monthly row describes one county, hazard and month in one capture. The grid covers 80 represented counties × 4 hazards × 12 months. Empty groups have zero events. Seven counties fall outside this grid.',
   trace:'The replay baseline has 32 St. Louis flash floods in June and 32 for the year. Only the start month receives each event. Annual rank comes from summing all 12 months, then ranking counties within the hazard.',
   stats:[[report.represented_counties,'Counties'],[report.monthly_rows,'Monthly groups'],[report.monthly_rows/12,'Annual groups']],
   sql:'05_serving',file:'p3_20261202_01/report-check'},
  {name:'Published report',count:24,unit:'top-ranked pairs',title:'Keep counties tied at the cutoff',
   body:'The original P4 report keeps ranks one through five. Sorting by event count and then FIPS and taking only five rows per hazard would omit Winona for flash floods and Mower, St. Louis and Waseca for tornadoes.',
   trace:'The published shortlist gives St. Louis County 32 flash floods and first place for 2024. The June detail comes from the recorded test of a frozen copy. The shortlist by itself cannot answer a monthly question.',
   stats:[[320,'Annual pairs'],[20,'Five rows per hazard'],[24,'Through rank five']],
   sql:'11_evidence',file:'p3_20261202_01/run-summary'}
];
const links = pairs => pairs.map(([url,label])=>`<a target="_blank" rel="noopener" href="${base}/${url}">${label} ↗</a>`).join('');
function stepButtons(id,items,handler) {
  $(id).innerHTML=items.map(([label,value],i)=>`<button><small>0${i+1} &nbsp; / &nbsp; ${label}</small>${value}</button>`).join('');
  [...$(id).children].forEach((b,i)=>b.onclick=()=>handler(i));
}
function mark(id,index) {
  [...$(id).children].forEach((b,i)=>b.setAttribute('aria-pressed',String(i===index)));
}
function showStage(index) {
  mark('stages',index);
  const s=stages[index];
  $('stageDetail').innerHTML=`<div><p class="overline">${s.name} &nbsp; / &nbsp; BigQuery</p><h2>${s.title}</h2><p>${s.body}</p>
    <div class="evidence">${links([['sql/'+s.sql+'.sql','View SQL'],['evidence/'+s.file+'.json','Saved results']])}</div></div>
    <aside>${s.stats.map(([n,label])=>`<div><span>${label}</span><strong>${format(n)}</strong></div>`).join('')}
    <p><b>St. Louis County</b> &nbsp; ${s.trace}</p></aside>`;
}
stepButtons('stages',stages.map(s=>[s.name,`<strong>${format(s.count)}</strong>${s.unit}`]),showStage);
showStage(0);
$('checkRows').innerHTML= [
  ['Raw and Serving totals',check.expected_reported_events+' / '+check.observed_reported_events],
  ['Monthly count differences',check.monthly_difference_rows],
  ['Annual count or rank differences',check.annual_count_or_rank_differences],
  ['Duplicate keys across both views',Number(check.duplicate_serving_key_groups)+Number(check.duplicate_annual_key_groups)]
].map(([label,val])=>`<div><span>${label}</span><b>${val} ${icon('tick')}</b></div>`).join('')+
  `<div class="evidence">${links([['sql/06_serving_check.sql','Independent query'],['evidence/p3_20261202_01/report-check.json','Check results']])}</div>`;
const sourceNote=document.createElement('p');
sourceNote.className='sourceNote';
sourceNote.innerHTML=sourceBQ ?
  'The map reads a validated export of this published BigQuery snapshot. The four replay phases are isolated test results.' :
  `<b>The map uses an independent NOAA extract.</b> Its nationwide file has 69,802 distinct IDs compared with 69,801 in the BigQuery capture. The Minnesota total, all 24 shortlisted rankings and the June example agree. The full grid has not been reconciled to BigQuery. <a href="${atlas.provenance.url}">NOAA source file ↗</a>`;
$('lineage').insertBefore(sourceNote,$('stages'));

const phaseNames = ['Baseline','Same input','Change state','Restore'];
const phaseDetails = [
  ['Start with a frozen copy','The selected event has one source row. It contributes once to the June count and once to the annual total.'],
  ['Repeat the same input','Every one of the 3,840 monthly rows and 320 annual rows matches the baseline. No row drifted on the second run.'],
  ['Move one event outside Minnesota','Changing the state code from 27 to 55 moves one event outside the filter. One monthly group changes. The source row is still present.'],
  ['Restore the original state code','Restoring code 27 brings the event back. The saved comparison found no differences in the nine source fields or in the monthly and annual results.']
];
let phaseIndex=0, timer=null;
function showPhase(i) {
  mark('phases',i);
  phaseIndex=i;
  const p=phases[i], start=phases[0];
  const metrics=[
    ['State code','raw_state_value'],['Annual Raw rows','annual_raw_rows'],['Eligible rows','eligible_raw_rows'],
    ['June flash floods','selected_month_events'],['Statewide events','observed_reported_events'],['Annual county rank','selected_annual_rank']];
  $('replayBody').innerHTML=`<p class="overline">Phase ${i+1} / 4 &nbsp; · &nbsp; ${p.observed_at.slice(11,19)} UTC</p>
     <h2>${phaseDetails[i][0]}</h2><p>${phaseDetails[i][1]}</p>
     <table><thead><tr><th>Measure</th><th>Baseline</th><th>This phase</th></tr></thead><tbody>${metrics.map(([name,k])=>
      `<tr class="${p[k]===start[k]?'':'changed'}"><th scope="row">${name}</th><td>${format(start[k])}</td><td>${format(p[k])} ${p[k]===start[k]?'':k==='raw_state_value'?'*':'(−1)'}</td></tr>`).join('')}</tbody></table>
     <div class="pass">${icon('tick')} Matches independent Raw check${i===2?' · * Simulated state change':''}</div>`;
  const c= counties.find(c=>c.fips==='27137');
  $('testMap').innerHTML=counties.map(x=>`<path class="county" d="${x.path}" fill="${x===c?(i===2?'#d34d21':'#0e7775'):'#cbdcdb'}"/>`).join('')+
     `<path d="M${c.x} ${c.y}L380 285v46" fill="none" stroke="#133e46" stroke-width="2"/>
     <circle cx="${c.x}" cy="${c.y}" r="6" stroke="#fff" stroke-width="3" fill="#193e47"/>
     <g transform="translate(288 325)"><rect width="198" height="99" fill="#102f3a" rx="8"/>
     <text x="99" y="32" fill="#fff" font-size="17" text-anchor="middle">St. Louis County</text>
     <text x="99" y="75" fill="#fff" font-weight="bold" font-size="33" text-anchor="middle">${p.selected_month_events} events</text></g>`;
  $('testMap').setAttribute('aria-label',`St. Louis County, ${p.selected_month_events} June flash floods`);
}
function pause() {
  clearInterval(timer);
  timer=null;
  $('play').innerHTML=icon('play')+(phaseIndex===3?'Play again':'Play replay');
}
stepButtons('phases',phaseNames.map((label,i)=>[label,`<strong>${phases[i].selected_month_events}</strong>June events`]),i=>{showPhase(i);pause();});
showPhase(0);
pause();
$('play').onclick=()=>{
  if(timer!==null) {pause();return;}
  if(phaseIndex===3)showPhase(0);
  $('play').innerHTML=icon('pause')+'Pause';
  timer=setInterval(()=>{showPhase(phaseIndex+1);if(phaseIndex===3)pause();},3500);
};
function navigate() {
  pause();
  const target=['lineage','replay'].includes(location.hash.slice(1))?location.hash.slice(1):'explore';
  document.querySelectorAll('.view').forEach(section=>section.hidden=section.id!==target);
  document.querySelectorAll('[data-view]').forEach(a=>{
    if (a.dataset.view===target) a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  });
  window.scrollTo(0,0);
}
$('skip').onclick=e=>{
  e.preventDefault();
  document.querySelector('.view:not([hidden]) h1').focus();
};
document.querySelectorAll('.view h1').forEach(el=>el.tabIndex=-1);
window.addEventListener('hashchange',navigate);
renderMap();
navigate();

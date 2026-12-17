// A fixed public case, kept separate from the warehouse aggregate download.
const {reports, flash_counties: flashCounties, checks: episodeChecks} = data.episode;
const two = n => String(n).padStart(2,'0');
const eventEnd = r => r.end + (r.end_date === r.start_date ? '' : ' (+1 day)');
const halfHour = r => {
  const [h,m] = r.start.split(':').map(Number);
  return Math.floor((h*60 + m - 810) / 30);
};
const bins = Array.from({length:14}, (_,i)=>reports.filter(r=>halfHour(r)===i));
let reportIndex = 0, eventTimer = null, monthTimer = null;

// Marker coordinates were projected with the same Albers fit as the county polygons.
const localPoints = data.points.map(([x,y])=>[2.58*x-495,2.58*y-304]);
const focusSvg = $('localMap');
const staticMap = `<g transform="translate(-495 -304) scale(2.58)">
  ${counties.map(c=>`<path class="district" d="${c.path}" fill="${c.fips==='27137'?'#bfdfd7':'#e5eee8'}"/>`).join('')}
  </g>
  <g class="chartPlace"><text x="22" y="138">ITASCA</text><text x="443" y="102">LAKE</text></g>
  <g transform="translate(537,25)" class="north"><path d="M0 6l-6 18 6-4 6 4z"/><text text-anchor="middle">N</text></g>`;
function drawReports() {
  const circles = reports.map((r,i)=>{
    const [x,y] = localPoints[i];
    return `<circle data-pin="${i}" cx="${x}" cy="${y}" r="5.5" class="${i<reportIndex?'prior':'later'}"><title>${r.start} · ${r.location}</title></circle>`;
  });
  const [x,y] = localPoints[reportIndex];
  const r = reports[reportIndex];
  const tipX=x<295?x-125:x+34;
  const tipY=Math.min(y-13,310);
  focusSvg.innerHTML = staticMap + circles.join('') + `
    <g pointer-events="none">
      <path d="M${x} ${y} L${tipX+46} ${tipY+13}" stroke="#163a46" stroke-width="1.4"/>
      <rect x="${tipX}" y="${tipY}" width="92" height="28" rx="5" fill="#11333e"/>
      <text x="${tipX+46}" y="${tipY+18}" fill="#fff" font-size="13" text-anchor="middle" font-weight="600">#${two(reportIndex+1)} · ${r.start}</text>
      <circle class="pulse" cx="${x}" cy="${y}" r="16" fill="#e96a32" opacity=".22"/>
      <circle cx="${x}" cy="${y}" r="8" fill="#de5319" stroke="white" stroke-width="2.6"/>
    </g>`;
  focusSvg.setAttribute('aria-label', `Selected report ${reportIndex+1} of 32, ${r.location}, ${r.start}. All coordinates are approximate.`);
}
function reportCard(index) {
  reportIndex=index;
  const r=reports[index];
  $('reportPick').value=String(index);
  $('eventBack').disabled = !index;
  $('eventNext').disabled = index===reports.length-1;
  drawReports();
  $('reportBody').innerHTML=`<h3>${r.location}</h3>
    <p>${r.detail}</p>
    <dl>
      <div><dt>Time · CST−6</dt><dd>${r.start} – ${eventEnd(r)}</dd></div>
      <div><dt>Source</dt><dd>${r.source}</dd></div>
      <div><dt>Event ID</dt><dd>${r.event_id}</dd></div>
    </dl>`;
  $('startCount').textContent=`${r.start} · ${r.lat}° N, ${-r.lon}° W`;
  document.querySelectorAll('#caseBins button').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===halfHour(r))));
  document.querySelectorAll('#allEvents button').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===index)));
}
function stopEvents() {
  clearInterval(eventTimer);
  eventTimer=null;
  $('eventPlay').innerHTML=icon('play')+(reportIndex===reports.length-1?'Restart sequence':'Play sequence');
}
function pickReport(index) {
  reportCard(index);
  stopEvents();
}
reports.forEach((r,i)=>$('reportPick').add(new Option(`Report ${two(i+1)} of 32 · ${r.start}`,String(i))));
$('reportPick').onchange=e=>pickReport(Number(e.target.value));
$('eventBack').onclick=()=>pickReport(reportIndex-1);
$('eventNext').onclick=()=>pickReport(reportIndex+1);
focusSvg.onclick=e=>{
  if (e.target.dataset.pin===undefined) return;
  const index=Number(e.target.dataset.pin);
  // Cycle through exact coordinate coincidences, retaining both event IDs.
  const matches=localPoints.flatMap(([x,y],i)=>x===localPoints[index][0]&&y===localPoints[index][1]?[i]:[]);
  pickReport(matches[(matches.indexOf(reportIndex)+1)%matches.length]);
};
$('eventPlay').onclick=()=>{
  if(eventTimer!==null) {stopEvents();return;}
  if(reportIndex===reports.length-1) reportCard(0);
  $('eventPlay').innerHTML=icon('pause')+'Pause sequence';
  eventTimer=setInterval(()=>{
    reportCard(reportIndex+1);
    if(reportIndex===reports.length-1)stopEvents();
  },1800);
};
const peakStarts=Math.max(...bins.map(b=>b.length));
bins.forEach((bin,i)=>{
  const button=document.createElement('button');
  const t=i*30+810;
  const summary=`${Math.floor(t/60)}:${two(t%60)} · ${bin.length} starts`;
  button.title=summary;
  button.setAttribute('aria-label',summary);
  button.disabled=bin.length===0;
  button.innerHTML=`<span style="height:${100*bin.length/peakStarts}%"><b>${bin.length}</b></span>`;
  button.onclick=()=>pickReport(reports.indexOf(bin[0]));
  $('caseBins').append(button);
});
$('allEvents').innerHTML=reports.map((r,i)=>`<tr>
  <th scope="row"><button data-jump="${i}">${r.location}</button></th><td>${r.start}</td>
  <td>${eventEnd(r)}</td><td>${r.source}</td><td>${r.event_id}</td></tr>`).join('');
$('allEvents').onclick=e=>{
  if (e.target.dataset.jump===undefined)return;
  pickReport(Number(e.target.dataset.jump));
  $('reportPick').focus({preventScroll:true});
  $('focusMap').scrollIntoView({block:'start'});
};
function compareUnit(episodes) {
  const key=episodes?'episodes':'events';
  const rows=flashCounties.slice().sort((a,b)=>b[key]-a[key] || a.county_fips.localeCompare(b.county_fips));
  const st=rows.find(r=>r.county_fips==='27137');
  const better=rows.filter(r=>r[key]>st[key]).length;
  const tied=rows.filter(r=>r[key]===st[key]).length;
  const shown=episodes?[...rows.filter(r=>r[key]>st[key]),st]:rows.filter(r=>r[key]>=rows[3][key]);
  $('countEvents').setAttribute('aria-pressed',String(!episodes));
  $('countEpisodes').setAttribute('aria-pressed',String(episodes));
  $('scoreChart').innerHTML=shown.map(r=>`<div class="score ${r===st?'featured':''}">
    <span>${1+rows.filter(s=>s[key]>r[key]).length}</span><b>${r.county_name}</b>
    <i><s style="width:${100*r[key]/rows[0][key]}%"></s></i><strong>${r[key]}</strong></div>`).join('')+
    `<p>${episodes?`St. Louis shares fourth place with ${tied-1} other counties.`:'Top three ranks, including all ties.'} ${rows.length} counties reported flash floods.</p>`;
  $('metricSource').textContent=episodes?'NOAA detail · Distinct episode IDs':'BigQuery · Distinct event IDs';
  $('metricTitle').textContent=`St. Louis ${tied>1?'ties for':'ranks'} ${better===0?'first':'fourth'}.`;
  $('metricNote').textContent=episodes?
    `One NOAA episode groups all 32 reports. Across Minnesota, ${episodeChecks.flash_episodes} distinct episodes included flash flooding. An episode can cross county lines, so adding the county counts would count some twice.`:
    `St. Louis accounts for ${st.events} of ${episodeChecks.flash_events} Minnesota flash flood reports. Each event ID counts once. Select Episodes to see how the ranking changes when related reports are grouped.`;
}
$('countEvents').onclick=()=>compareUnit(false);
$('countEpisodes').onclick=()=>compareUnit(true);
$('countyLink').onclick=()=>{
  Object.assign(state,{county:'27137',peer:null,expanded:false,zoom:1,hazard:'flash flood'});
  setMonth(0);
};

const tradeoffs=[
  ['Data lake','Which seasons or locations deserve a closer look?',
   'Parquet lets an analyst explore original event narratives and compare long periods without a cloud query. The weather join uses statewide daily averages. It cannot describe the weather at a particular street. Reporting practices also changed over time.',
   'Inspect the lake pipeline','https://github.com/DavidBraun777/WeatherForge/tree/935018f4c8c96c362072b0f8f8cb339cb60b3aaf/pipeline'],
  ['Data warehouse','Can someone reproduce the published count?',
   'A named capture, one fact per event, a full calendar and preserved ties make comparisons repeatable. The narrower model excludes narratives, and a new analytical field needs a reviewed schema and refresh.',
   'Follow the SQL and checks','#lineage'],
  ['Both systems','Why are there 32 reports on one date?',
   'The warehouse identifies the outlier. Event IDs link the local WeatherForge rows to a separate NOAA file with episode IDs. Matching every monthly count tests the transformation. The warehouse export alone cannot prove event identity.',
   'Inspect the 32 reports','#investigation'],
  ['Offline delivery','What happens when visitors use the dashboard?',
   'The browser reads a frozen export. No visitor action creates a BigQuery job. The local Shiny workbench reads the same snapshot as Parquet. Freshness depends on a maintainer validating and publishing a new export.',
   'Open the workbench guide','https://github.com/DavidBraun777/WeatherForge-Warehouse/tree/portfolio/warehouse-explorer/portfolio/workbench']
];
function decide(index) {
  mark('situations',index);
  const [kind,q,desc,urlLabel,url]=tradeoffs[index];
  $('choice').innerHTML=`<p class="overline">${kind}</p><h3>${q}</h3><p>${desc}</p><a class="next" href="${url}">${urlLabel} →</a>`;
}
[...$('situations').children].forEach((b,i)=>b.onclick=()=>decide(i));

function stopMonths() {
  clearInterval(monthTimer);
  monthTimer=null;
  $('monthPlay').innerHTML=icon('play');
  $('monthPlay').setAttribute('aria-label','Play months');
}
$('monthPlay').onclick=()=>{
  if (monthTimer!==null){stopMonths();return;}
  if(!state.month||state.month===12)setMonth(1);
  $('monthPlay').innerHTML=icon('pause');
  $('monthPlay').setAttribute('aria-label','Pause months');
  monthTimer=setInterval(()=>{
    setMonth(state.month+1);
    if(state.month===12)stopMonths();
  },1300);
};
$('month').addEventListener('change',stopMonths);
$('trend').addEventListener('click',stopMonths);
document.addEventListener('visibilitychange',()=>{if(document.hidden){stopMonths();stopEvents();pause();}});

document.querySelectorAll('[data-file]').forEach(b=>b.onclick=()=>{
  const file=b.dataset.file;
  const bytes=Uint8Array.from(atob(data.downloads[file]),c=>c.charCodeAt(0));
  save(file,bytes,file.endsWith('.json')?'application/json':'application/vnd.apache.parquet',true);
});
reportCard(0);
compareUnit(false);
decide(0);
renderMap();
navigate();
initOrbit();

let currentWeather = null;
let heroMap = null, heroLayer = null;
let tripMap = null, routeLayer = null;
let primaryTripId = null;

function toggleDemoDrawer() {
  document.getElementById('demoDrawer').classList.toggle('open');
  document.getElementById('demoToggleBtn').classList.toggle('on');
}

function showScreen(id) {
  document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
  document.getElementById(id)?.classList.add('active');
  document.querySelectorAll('.nav-link').forEach(n => n.classList.remove('active'));
  const mapNav = { 'scr-landing': 'nav-landing', 'scr-start': 'nav-start', 'scr-active': 'nav-active', 'scr-checkin': 'nav-checkin', 'scr-arch': 'nav-arch' };
  if (mapNav[id]) document.getElementById(mapNav[id])?.classList.add('active');
  if (id === 'scr-landing' && heroMap) setTimeout(() => heroMap.invalidateSize(), 120);
  if (id === 'scr-active' && tripMap) setTimeout(() => tripMap.invalidateSize(), 120);
}

function completeAuth() {
  const name = document.getElementById('authName').value || 'Organizer';
  const contact = document.getElementById('authContact').value || 'Verified';
  document.getElementById('authStatus').innerText = 'Verified: ' + name + ' (' + contact + '). Opening Start Trip...';
  setTimeout(() => showScreen('scr-start'), 600);
}

function setupMaps() {
  if (!window.L) return;
  const tileUrl = 'https://{s}about:sanitized{z}/{x}/{y}{r}.png';
  if (!heroMap && document.getElementById('heroMap')) {
    heroMap = L.map('heroMap', { zoomControl: false, attributionControl: false }).setView([13.0827, 80.2707], 12);
    L.tileLayer(tileUrl, { maxZoom: 18 }).addTo(heroMap);
    heroLayer = L.layerGroup().addTo(heroMap);
  }
  if (!tripMap && document.getElementById('tripMap')) {
    tripMap = L.map('tripMap').setView([13.0827, 80.2707], 12);
    L.tileLayer(tileUrl, { attribution: '&copy; OpenStreetMap &copy; CARTO', maxZoom: 18 }).addTo(tripMap);
    routeLayer = L.layerGroup().addTo(tripMap);
  }
}

function drawRoute(mapObj, layerObj, labelText) {
  if (!mapObj || !layerObj) return;
  layerObj.clearLayers();
  const s = [13.0827, 80.2707], e = [13.0524, 80.2508];
  L.circleMarker(s, { radius: 7, color: '#70B5DF', fillColor: '#70B5DF', fillOpacity: 1 }).addTo(layerObj).bindPopup('Origin');
  L.circleMarker(e, { radius: 8, color: '#2D9C95', fillColor: '#2D9C95', fillOpacity: 1 }).addTo(layerObj).bindPopup(labelText);
  L.polyline([s, [13.0680, 80.2620], e], { color: '#2D9C95', weight: 4 }).addTo(layerObj);
  mapObj.fitBounds([s, e], { padding: [26, 26] });
}


function syncDashboards(recs) {
  setupMaps();
  const active = recs.find(r => r.status !== 'SAFE');
  primaryTripId = active ? active.checkin_id : null;
  drawRoute(heroMap, heroLayer, 'Example Destination: Hostel Gate');
  drawRoute(tripMap, routeLayer, active ? active.location_note : 'No Active Destination');

  const dueStr = active ? new Date(active.due_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '';
  document.getElementById('dashStatusBadge').innerText = active ? active.status : 'ALL ARRIVED SAFE';
  document.getElementById('dashDestTitle').innerText = active ? active.location_note : 'No Active Trip';
  document.getElementById('mapCaption').innerText = active ? ('Traveller: ' + active.person_name + ' • Expected Arrival: ' + dueStr) : 'All check-ins safe — active location notes cleared for privacy.';
  const mainTimer = document.getElementById('dashMainTimer');
  if (active && active.status === 'ACTIVE') {
    mainTimer.setAttribute('data-due', new Date(active.due_at).getTime());
  } else {
    mainTimer.removeAttribute('data-due');
    mainTimer.innerText = active ? active.status : 'NO ACTIVE TIMER';
  }
}

function extendPrimaryTrip() { if (primaryTripId) sendAction(primaryTripId, 'SNOOZE_15'); }
function confirmPrimarySafe() { if (primaryTripId) sendAction(primaryTripId, 'IM_OKAY', 'scr-done'); }

async function loadWeather() {
  const city = document.getElementById('cCity').value || 'Chennai';
  const age = document.getElementById('cAge').value;
  const demo = document.getElementById('cDemo').checked;
  const res = await fetch('/api/weather?city=' + encodeURIComponent(city) + '&age=' + encodeURIComponent(age) + '&demo=' + demo);
  currentWeather = await res.json();
  document.getElementById('cLoc').value = currentWeather.place;
  document.getElementById('weatherMeta').innerText = currentWeather.source_note + ' • Updated ' + currentWeather.updated_at;
  renderWeatherBox();
}

function renderWeatherBox() {
  if (!currentWeather) return;
  const lang = document.getElementById('cLang').value;
  document.getElementById('weatherBox').innerText = currentWeather.translations[lang] || currentWeather.advisory;
}

function speakWeather() {
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(new SpeechSynthesisUtterance(document.getElementById('weatherBox').innerText));
}

async function createSession(type) {
  const isJ = type === 'JOURNEY';
  const payload = {
    checkin_type: type,
    person_name: document.getElementById(isJ ? 'jName' : 'cName').value,
    location_note: document.getElementById(isJ ? 'jLoc' : 'cLoc').value,
    minutes: document.getElementById(isJ ? 'jMins' : 'cMins').value,
    contact1_email: document.getElementById(isJ ? 'jC1' : 'cC1').value,
    contact2_email: document.getElementById(isJ ? 'jC2' : 'cC2').value,
    age_group: isJ ? 'Adult (13-59)' : document.getElementById('cAge').value,
    weather_summary: isJ ? '' : document.getElementById('weatherBox').innerText
  };
  if (!payload.person_name || !payload.contact1_email || !payload.contact2_email) return alert('Please fill name and both contact emails.');
  await fetch('/api/create', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
  await loadState();
  showScreen(isJ ? 'scr-active' : 'scr-checkin');
}

async function sendAction(id, action, nextScreen) {
  const note = document.getElementById('note_' + id)?.value || '';
  const grace = document.getElementById('graceSec').value || 15;
  await fetch('/api/action', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ checkin_id: id, action: action, custom_note: note, grace: grace }) });
  await loadState();
  if (nextScreen) showScreen(nextScreen);
}

async function askGuide() {
  const q = document.getElementById('aiQuestion').value;
  if (!q.trim()) return;
  const res = await fetch('/api/explain', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question: q }) });
  const data = await res.json();
  const box = document.getElementById('aiAnswer');
  box.style.display = 'block';
  box.innerText = data.answer + ' (Reminder: For urgent emergencies in India, Call 112.)';
}

function cardHtml(r) {
  const dueMs = new Date(r.due_at).getTime();
  const timer = r.status === 'ACTIVE' ? '<div class="timer-pill" data-due="' + dueMs + '">Calculating...</div>' : '';
  const claimedBanner = r.claimed_by ? '<div style="background:rgba(112,181,223,0.16);border:1px solid var(--highlight);padding:8px 12px;border-radius:10px;font-size:13px;font-weight:700;color:var(--highlight);margin-bottom:10px;">Responsibility Accepted By: ' + r.claimed_by + '</div>' : '';
  return '<div class="card" style="background:var(--card-elev);margin-bottom:14px;">' +
    '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;gap:8px;flex-wrap:wrap;">' +
    '<span class="badge badge-' + r.status + '">' + r.status + '</span>' +
    '<span style="font-size:12px;color:var(--text-sec);font-weight:700;">ID: ' + r.checkin_id + ' &bull; ' + r.age_group + '</span></div>' +
    '<h3 style="margin:4px 0;">' + r.person_name + '</h3>' +
    '<div style="font-size:13px;color:var(--text-sec);margin-bottom:10px;"><strong>Location Note:</strong> ' + r.location_note + ' (' + r.location_recorded_at + ')</div>' +
    claimedBanner + timer +
    '<input id="note_' + r.checkin_id + '" placeholder="Optional note (leave blank for one-tap reply)..." />' +
    '<div style="display:flex;gap:8px;flex-wrap:wrap;">' +
    '<button class="btn-primary" style="flex:1;" onclick="sendAction(\'' + r.checkin_id + '\',\'REACHED\',\'scr-done\')">Reached</button>' +
    '<button class="btn-wait" onclick="sendAction(\'' + r.checkin_id + '\',\'SNOOZE_15\')">Running Late (+15m)</button>' +
    '<button class="btn-alert" onclick="sendAction(\'' + r.checkin_id + '\',\'NEED_HELP\',\'scr-alert\')">Need Help</button>' +
    '<button class="btn-sec" onclick="sendAction(\'' + r.checkin_id + '\',\'CLAIM_C1\',\'scr-claim\')">I\'m On It</button></div>' +
    '<details style="margin-top:10px;font-size:12px;color:var(--text-sec);"><summary style="cursor:pointer;">Event Log (' + r.audit_log.length + ')</summary><div style="margin-top:6px;">' + r.audit_log.join('<br>') + '</div></details></div>';
}

async function loadState() {
  const grace = document.getElementById('graceSec').value || 15;
  const res = await fetch('/api/state?grace=' + grace);
  const data = await res.json();
  document.getElementById('awsStatusDot').innerText = data.aws_status.includes('LocalStack') ? 'AWS LocalStack' : 'Local Session Store';
  const recs = data.records || [];
  syncDashboards(recs);

  const faqDiv = document.getElementById('faqButtons');
  if (!faqDiv.innerHTML) {
    Object.entries(data.faqs).forEach(([q, a]) => {
      const btn = document.createElement('button');
      btn.className = 'btn-sec'; btn.style.textAlign = 'left'; btn.innerText = q;
      btn.onclick = () => { const box = document.getElementById('faqAnswer'); box.style.display = 'block'; box.innerText = a; };
      faqDiv.appendChild(btn);
    });
  }

  const openRecs = recs.filter(r => r.status !== 'SAFE');
  const primaryOpen = openRecs[0];
  const seniorBox = document.getElementById('seniorQuickActions');
  if (primaryOpen) {
    seniorBox.innerHTML = '<div style="background:var(--bg);border:1px solid var(--border);border-radius:16px;padding:18px;">' +
      '<div style="font-size:13px;color:var(--text-sec);margin-bottom:10px;">Active Check-In for <strong>' + primaryOpen.person_name + '</strong> (' + primaryOpen.location_note + ')</div>' +
      '<div class="grid-2" style="gap:12px;">' +
      '<button class="btn-senior-ok" onclick="sendAction(\'' + primaryOpen.checkin_id + '\',\'IM_OKAY\',\'scr-done\')">I\'m Okay</button>' +
      '<button class="btn-senior-help" onclick="sendAction(\'' + primaryOpen.checkin_id + '\',\'NEED_HELP\',\'scr-alert\')">Need Help</button>' +
      '</div></div>';
  } else {
    seniorBox.innerHTML = '<div style="background:var(--bg);border:1px solid var(--border);border-radius:14px;padding:16px;font-size:14px;color:var(--text-sec);">No pending family check-in right now. Open <strong>Set Up New Family Cold-Wave Check-In</strong> below to create one.</div>';
  }

  const activeRecs = recs.filter(r => r.status === 'ACTIVE');
  const alertRecs = recs.filter(r => r.status.includes('ESCALATED') || r.status === 'SOS_NEED_HELP');
  const claimRecs = recs.filter(r => r.status === 'CLAIMED_C1' || r.status.includes('ESCALATED'));
  const doneRecs = recs.filter(r => r.status === 'SAFE');

  document.getElementById('activeList').innerHTML = activeRecs.length ? activeRecs.map(cardHtml).join('') : '<div class="card">No active trips right now. Click Start Winter Trip to begin!</div>';
  document.getElementById('alertCards').innerHTML = alertRecs.length ? alertRecs.map(cardHtml).join('') : '<div class="card">No unanswered or SOS alerts right now.</div>';
  document.getElementById('claimCards').innerHTML = claimRecs.length ? claimRecs.map(cardHtml).join('') : '<div class="card">No pending guardian responsibility confirmations.</div>';
  document.getElementById('doneCards').innerHTML = doneRecs.length ? doneRecs.map(cardHtml).join('') : '<div class="card">No completed trips archived yet.</div>';
}

setInterval(() => {
  document.querySelectorAll('[data-due]').forEach(el => {
    const diff = Number(el.dataset.due) - Date.now();
    if (diff <= 0) { el.innerText = 'TIMER EXPIRED'; el.style.color = '#E26767'; el.style.borderColor = '#E26767'; }
    else { const m = Math.floor(diff / 60000), s = Math.floor((diff % 60000) / 1000); el.innerText = 'TIME REMAINING: ' + String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0'); }
  });
}, 1000);

loadWeather();
loadState();

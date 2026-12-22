const el = id => document.getElementById(id);
const recent = new Set();

async function updateStats() {
  try {
    const response = await fetch('/stats', {cache:'no-store'});
    if (!response.ok) throw Error();
    const s = await response.json();
    el('policy').textContent = s.policy.toUpperCase() + ' · Live';
    el('size').textContent = s.size + ' / ' + s.capacity;
    el('capacity').max = s.capacity;
    el('capacity').value = s.size;
    el('rate').textContent = (100*s.hit_ratio).toFixed(1) + '%';
    el('ratio').value = s.hit_ratio;
    el('reads').textContent = s.hits + ' / ' + s.misses;
    el('removed').textContent = s.evictions + ' / ' + s.expirations;
  } catch { el('policy').textContent = 'Offline'; }
}

function showKeys() {
  el('recent').replaceChildren();
  for (const key of [...recent].reverse().slice(0,6)) {
    const button = document.createElement('button');
    button.textContent = key;
    button.onclick = () => { el('key').value = key; run('GET'); };
    el('recent').append(button);
  }
}

async function run(method) {
  const key = el('key').value.trim();
  if (!/^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}$/.test(key)) {
    el('status').textContent = 'Enter a valid key such as user:101.';
    return;
  }
  try {
    const options = {method};
    if (method === 'PUT') {
      const data = {value:JSON.parse(el('value').value)};
      if (el('ttl').value) data.ttl_seconds = Number(el('ttl').value);
      options.headers = {'Content-Type':'application/json'};
      options.body = JSON.stringify(data);
    }
    const response = await fetch('/cache/' + encodeURIComponent(key), options);
    const data = response.status === 204 ? {deleted:key} : await response.json();
    const label = {PUT:'Value stored',GET:'Cache hit',DELETE:'Key deleted'};
    el('status').textContent = response.status + ' · ' + (response.ok ? label[method] :
      response.status === 404 ? 'Cache miss' : 'Request rejected');
    el('output').textContent = JSON.stringify(data,null,2);
    recent.delete(key);
    if (response.ok && method !== 'DELETE') recent.add(key);
    showKeys();
    updateStats();
  } catch (error) {
    el('status').textContent = error instanceof SyntaxError ? 'Invalid JSON. Wrap text in double quotes.' : error.message;
  }
}
el('editor').onsubmit = event => { event.preventDefault(); run('PUT'); };
el('read').onclick = () => run('GET');
el('delete').onclick = () => { if (confirm('Delete this cache key?')) run('DELETE'); };
el('copy').onclick = async () => {
  try { await navigator.clipboard.writeText(el('output').textContent); el('status').textContent = 'Copied'; }
  catch { el('status').textContent = 'Select the response to copy manually.'; }
};
updateStats();
setInterval(updateStats, 3000);

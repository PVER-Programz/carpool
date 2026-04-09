/* Main JavaScript for CarpoolGo */

// === Toast auto-dismiss ===
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.toast').forEach(toast => {
    setTimeout(() => toast.remove(), 5000);
  });

  // Mobile nav toggle
  const toggle = document.getElementById('navToggle');
  const links = document.getElementById('navLinks');
  if (toggle && links) {
    toggle.addEventListener('click', () => {
      links.classList.toggle('open');
    });
    document.addEventListener('click', (e) => {
      if (!toggle.contains(e.target) && !links.contains(e.target)) {
        links.classList.remove('open');
      }
    });
  }

  // Active nav link
  const currentPath = window.location.pathname;
  document.querySelectorAll('.nav-link').forEach(link => {
    if (link.getAttribute('href') === currentPath) {
      link.classList.add('active');
    }
  });
});

// === Utility: debounce ===
function debounce(fn, ms) {
  let timer;
  return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), ms); };
}

// === Geocoding search helper (used in passenger & rider forms) ===
async function geocodeSearch(query) {
  const res = await fetch(`/maps/geocode?q=${encodeURIComponent(query)}`);
  if (!res.ok) return null;
  return res.json();
}

async function nominatimSearch(query) {
  const url = `https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(query)}&format=json&limit=5`;
  const res = await fetch(url, { headers: { 'User-Agent': 'CarpoolGo/1.0' } });
  if (!res.ok) return [];
  return res.json();
}

function showACResults(results, container, onSelect) {
  container.innerHTML = '';
  container.style.display = results.length ? 'block' : 'none';
  results.forEach(r => {
    const item = document.createElement('div');
    item.className = 'geocode-result-item';
    item.textContent = r.display_name;
    item.addEventListener('click', () => {
      onSelect(parseFloat(r.lat), parseFloat(r.lon), r.display_name);
      container.style.display = 'none';
    });
    container.appendChild(item);
  });
}

// === GPS current location ===
function getCurrentLocation(onSuccess, onError) {
  if (!navigator.geolocation) { onError('Geolocation not supported'); return; }
  navigator.geolocation.getCurrentPosition(
    pos => onSuccess(pos.coords.latitude, pos.coords.longitude),
    err => onError(err.message)
  );
}

// === Loading helper ===
function setLoading(btn, state) {
  if (state) {
    btn.dataset.origText = btn.innerHTML;
    btn.innerHTML = '<span class="spinner">⏳</span> Loading...';
    btn.disabled = true;
  } else {
    btn.innerHTML = btn.dataset.origText || btn.innerHTML;
    btn.disabled = false;
  }
}

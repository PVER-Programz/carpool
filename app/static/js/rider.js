/* Rider publish route JS — geocoding, OSRM route fetch, fare preview */

let publishMap = null;
let routeLayer = null;
let startMarker = null;
let endMarker = null;

document.addEventListener('DOMContentLoaded', () => {
  initPublishMap();
  setupLocationInputs();
  document.getElementById('getRouteBtn')?.addEventListener('click', getRoute);
  document.getElementById('clearRouteBtn')?.addEventListener('click', clearRoute);
  setupFarePreview();
});

function initPublishMap() {
  publishMap = L.map('publishMap').setView([12.9716, 77.5946], 11);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors'
  }).addTo(publishMap);
}

function setupLocationInputs() {
  setupAutocomplete('startInput', 'startLat', 'startLng', 'startAddress', 'startResults', updateStartMarker);
  setupAutocomplete('endInput', 'endLat', 'endLng', 'endAddress', 'endResults', updateEndMarker);
}

function setupAutocomplete(inputId, latId, lngId, addrId, resultsId, onSelect) {
  const input = document.getElementById(inputId);
  const results = document.getElementById(resultsId);
  if (!input || !results) return;

  const parent = input.closest('.form-group');
  if (parent) parent.style.position = 'relative';

  input.addEventListener('input', debounce(async (e) => {
    const q = e.target.value.trim();
    if (q.length < 3) { results.style.display = 'none'; return; }
    const data = await nominatimSearch(q);
    showACResults(data, results, (lat, lng, addr) => {
      document.getElementById(latId).value = lat;
      document.getElementById(lngId).value = lng;
      document.getElementById(addrId).value = addr;
      input.value = addr.split(',').slice(0, 2).join(',').trim();
      onSelect(lat, lng);
    });
  }, 400));

  document.addEventListener('click', (e) => {
    if (!input.contains(e.target) && !results.contains(e.target)) {
      results.style.display = 'none';
    }
  });
}

function updateStartMarker(lat, lng) {
  if (startMarker) publishMap.removeLayer(startMarker);
  startMarker = L.circleMarker([lat, lng], { color: '#2ed573', radius: 9, fillOpacity: 1 })
    .addTo(publishMap).bindPopup('Start');
  fitMap();
}

function updateEndMarker(lat, lng) {
  if (endMarker) publishMap.removeLayer(endMarker);
  endMarker = L.circleMarker([lat, lng], { color: '#ff4757', radius: 9, fillOpacity: 1 })
    .addTo(publishMap).bindPopup('End');
  fitMap();
}

function fitMap() {
  const markers = [startMarker, endMarker].filter(Boolean);
  if (markers.length === 2) {
    publishMap.fitBounds(L.featureGroup(markers).getBounds().pad(0.2));
  } else if (markers.length === 1) {
    publishMap.setView(markers[0].getLatLng(), 13);
  }
}

async function getRoute() {
  const srcLat = document.getElementById('startLat').value;
  const srcLng = document.getElementById('startLng').value;
  const dstLat = document.getElementById('endLat').value;
  const dstLng = document.getElementById('endLng').value;

  if (!srcLat || !srcLng || !dstLat || !dstLng) {
    alert('Please select both start and end locations using the search boxes.');
    return;
  }

  const btn = document.getElementById('getRouteBtn');
  setLoading(btn, true);

  try {
    const res = await fetch(`/maps/route-geometry?src_lat=${srcLat}&src_lng=${srcLng}&dst_lat=${dstLat}&dst_lng=${dstLng}`);
    const data = await res.json();
    if (data.error) { alert('Could not fetch route: ' + data.error); return; }

    if (routeLayer) publishMap.removeLayer(routeLayer);
    const latLngs = data.polyline.map(p => [p[0], p[1]]);
    routeLayer = L.polyline(latLngs, { color: '#6c63ff', weight: 5, opacity: 0.85 }).addTo(publishMap);
    publishMap.fitBounds(routeLayer.getBounds().pad(0.15));

    document.getElementById('polylineJson').value = JSON.stringify(data.polyline);
    document.getElementById('distanceKm').value = data.distance_km;
    document.getElementById('routeDistance').textContent = data.distance_km;
    document.getElementById('routeInfo').classList.remove('hidden');
    document.getElementById('publishBtn').disabled = false;

    updateFarePreview();
  } catch (e) {
    alert('Network error: ' + e.message);
  } finally {
    setLoading(btn, false);
  }
}

function clearRoute() {
  if (routeLayer) { publishMap.removeLayer(routeLayer); routeLayer = null; }
  document.getElementById('polylineJson').value = '[]';
  document.getElementById('distanceKm').value = '0';
  document.getElementById('routeInfo').classList.add('hidden');
  document.getElementById('publishBtn').disabled = true;
  document.getElementById('farePreview').style.display = 'none';
}

function setupFarePreview() {
  ['price_per_km'].forEach(name => {
    const el = document.querySelector(`[name="${name}"]`);
    if (el) el.addEventListener('input', updateFarePreview);
  });
}

function updateFarePreview() {
  const distKm = parseFloat(document.getElementById('distanceKm').value) || 0;
  const pricePerKm = parseFloat(document.querySelector('[name="price_per_km"]')?.value) || 0;
  if (distKm > 0 && pricePerKm > 0) {
    const est = (distKm * pricePerKm).toFixed(0);
    document.getElementById('farePreviewVal').textContent = `₹${est} (full route)`;
    document.getElementById('farePreview').style.display = 'block';
  } else {
    document.getElementById('farePreview').style.display = 'none';
  }
}

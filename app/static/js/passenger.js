/* Passenger search page JS — geocoding, GPS, walk slider, map preview */

let previewMap = null;
let srcMarker = null;
let dstMarker = null;

document.addEventListener('DOMContentLoaded', () => {
  initPreviewMap();
  initSearchForm();
  initWalkSlider();
  setDefaultDepartureTime();
});

function setDefaultDepartureTime() {
  const dt = document.getElementById('departureTime');
  if (!dt) return;
  const now = new Date();
  now.setMinutes(now.getMinutes() + 30);
  now.setSeconds(0);
  dt.value = now.toISOString().slice(0, 16);
}

function initPreviewMap() {
  const el = document.getElementById('previewMap');
  if (!el) return;
  previewMap = L.map('previewMap', { zoomControl: true }).setView([12.9716, 77.5946], 11);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors'
  }).addTo(previewMap);

  let searchPlacingMode = 'src';
  previewMap.on('click', async (e) => {
    const { lat, lng } = e.latlng;
    try {
      const url = `https://nominatim.openstreetmap.org/reverse?lat=${lat}&lon=${lng}&format=json`;
      const res = await fetch(url, { headers: { 'User-Agent': 'CarpoolGo/1.0' } });
      const data = await res.json();
      const addr = data.display_name || `${lat.toFixed(5)}, ${lng.toFixed(5)}`;
      const shortAddr = addr.split(',').slice(0, 2).join(',').trim();
      
      if (searchPlacingMode === 'src') {
        document.getElementById('srcLat').value = lat;
        document.getElementById('srcLng').value = lng;
        document.getElementById('srcAddress').value = addr;
        document.getElementById('srcInput').value = shortAddr;
        updateSrcMarker(lat, lng);
        searchPlacingMode = 'dst';
        alert("Source set! Now click to set your destination.");
      } else {
        document.getElementById('dstLat').value = lat;
        document.getElementById('dstLng').value = lng;
        document.getElementById('dstAddress').value = addr;
        document.getElementById('dstInput').value = shortAddr;
        updateDstMarker(lat, lng);
        searchPlacingMode = 'src';
      }
    } catch (err) {
      console.error(err);
    }
  });
}

function initSearchForm() {
  setupLocationInput('srcInput', 'srcLat', 'srcLng', 'srcAddress', 'srcResults', 'src');
  setupLocationInput('dstInput', 'dstLat', 'dstLng', 'dstAddress', 'dstResults', 'dst');

  const gpsBtn = document.getElementById('gpsBtn');
  if (gpsBtn) {
    gpsBtn.addEventListener('click', () => {
      setLoading(gpsBtn, true);
      getCurrentLocation((lat, lng) => {
        document.getElementById('srcLat').value = lat;
        document.getElementById('srcLng').value = lng;
        document.getElementById('srcInput').value = `${lat.toFixed(5)}, ${lng.toFixed(5)}`;
        document.getElementById('srcAddress').value = `${lat.toFixed(5)}, ${lng.toFixed(5)}`;
        updateSrcMarker(lat, lng);
        setLoading(gpsBtn, false);
      }, (err) => {
        alert('GPS error: ' + err);
        setLoading(gpsBtn, false);
      });
    });
  }

  // Saved places chips
  document.querySelectorAll('.saved-chip').forEach(chip => {
    chip.addEventListener('click', () => {
      const lat = parseFloat(chip.dataset.lat);
      const lng = parseFloat(chip.dataset.lng);
      const label = chip.dataset.label;
      // Fill source by default
      document.getElementById('srcLat').value = lat;
      document.getElementById('srcLng').value = lng;
      document.getElementById('srcInput').value = label;
      document.getElementById('srcAddress').value = label;
      updateSrcMarker(lat, lng);
    });
  });

  // Form validation
  const form = document.getElementById('searchForm');
  if (form) {
    form.addEventListener('submit', (e) => {
      const srcLat = document.getElementById('srcLat').value;
      const dstLat = document.getElementById('dstLat').value;
      if (!srcLat || !dstLat) {
        e.preventDefault();
        alert('Please select a source and destination from the dropdown suggestions.');
      }
    });
  }
}

function setupLocationInput(inputId, latId, lngId, addrId, resultsId, prefix) {
  const input = document.getElementById(inputId);
  const resultsEl = document.getElementById(resultsId);
  if (!input || !resultsEl) return;

  const wrapper = input.closest('.form-group');
  if (wrapper) wrapper.style.position = 'relative';

  const search = debounce(async (q) => {
    if (q.length < 3) { resultsEl.style.display = 'none'; return; }
    const results = await nominatimSearch(q);
    showACResults(results, resultsEl, (lat, lng, addr) => {
      document.getElementById(latId).value = lat;
      document.getElementById(lngId).value = lng;
      document.getElementById(addrId).value = addr;
      input.value = addr.split(',').slice(0, 2).join(',').trim();
      if (prefix === 'src') updateSrcMarker(lat, lng);
      else updateDstMarker(lat, lng);
    });
  }, 400);

  input.addEventListener('input', (e) => search(e.target.value));
  document.addEventListener('click', (e) => {
    if (!input.contains(e.target) && !resultsEl.contains(e.target)) {
      resultsEl.style.display = 'none';
    }
  });
}

function updateSrcMarker(lat, lng) {
  if (!previewMap) return;
  if (srcMarker) previewMap.removeLayer(srcMarker);
  srcMarker = L.circleMarker([lat, lng], { color: '#2ed573', radius: 8, fillOpacity: 0.9 })
    .addTo(previewMap).bindPopup('Your location');
  fitMapToMarkers();
}

function updateDstMarker(lat, lng) {
  if (!previewMap) return;
  if (dstMarker) previewMap.removeLayer(dstMarker);
  dstMarker = L.circleMarker([lat, lng], { color: '#ff4757', radius: 8, fillOpacity: 0.9 })
    .addTo(previewMap).bindPopup('Destination');
  fitMapToMarkers();
}

function fitMapToMarkers() {
  if (!previewMap) return;
  const markers = [srcMarker, dstMarker].filter(Boolean);
  if (markers.length === 2) {
    const group = L.featureGroup(markers);
    previewMap.fitBounds(group.getBounds().pad(0.2));
  } else if (markers.length === 1) {
    previewMap.setView(markers[0].getLatLng(), 13);
  }
}

function initWalkSlider() {
  const slider = document.getElementById('walkSlider');
  const label = document.getElementById('walkLabel');
  if (!slider || !label) return;
  slider.addEventListener('input', () => {
    label.textContent = parseFloat(slider.value).toFixed(1) + ' km';
  });
}

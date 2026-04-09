/* Map JS — Leaflet shared utilities for pickup/drop and summary maps */

// ===== PICKUP/DROP PAGE =====
let pickupDropMap = null;
let routePolyline = null;
let pickupMarker = null;
let dropMarker = null;
let placingMode = 'pickup'; // 'pickup' or 'drop'
let currentPolyline = [];
let pickupIndex = -1;
let dropIndex = -1;

function haversineSimple(lat1, lon1, lat2, lon2) {
  const R = 6371;
  const dLat = (lat2 - lat1) * Math.PI / 180;
  const dLon = (lon2 - lon1) * Math.PI / 180;
  const a = Math.sin(dLat/2)*Math.sin(dLat/2) +
            Math.cos(lat1*Math.PI/180)*Math.cos(lat2*Math.PI/180)*
            Math.sin(dLon/2)*Math.sin(dLon/2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
  return R * c;
}

function initPickupDropMap() {
  if (!document.getElementById('pickupMap')) return;

  currentPolyline = (typeof ROUTE_DATA !== 'undefined') ? ROUTE_DATA : [];
  if (currentPolyline.length < 2) return;

  const center = currentPolyline[Math.floor(currentPolyline.length / 2)];
  pickupDropMap = L.map('pickupMap').setView(center, 13);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors'
  }).addTo(pickupDropMap);

  // Draw route
  const latLngs = currentPolyline.map(p => [p[0], p[1]]);
  routePolyline = L.polyline(latLngs, { color: '#6c63ff', weight: 5, opacity: 0.8 })
    .addTo(pickupDropMap);
  pickupDropMap.fitBounds(routePolyline.getBounds().pad(0.15));

  // Passenger origin/dest markers (faint)
  if (SRC_LAT && SRC_LNG) {
    L.circleMarker([SRC_LAT, SRC_LNG], { color: '#2ed573', radius: 6, opacity: 0.5, fillOpacity: 0.3 })
      .addTo(pickupDropMap).bindPopup('Your origin');
  }
  if (DST_LAT && DST_LNG) {
    L.circleMarker([DST_LAT, DST_LNG], { color: '#ff4757', radius: 6, opacity: 0.5, fillOpacity: 0.3 })
      .addTo(pickupDropMap).bindPopup('Your destination');
  }

  // Click on map to snap to route
  pickupDropMap.on('click', async (e) => {
    const { lat, lng } = e.latlng;
    const snapped = await snapToRoute(lat, lng);
    if (!snapped) return;

    if (placingMode === 'pickup') {
      pickupIndex = snapped.point_index;
      placePickup(snapped.lat, snapped.lng, snapped.distance_km);
      if (!dropMarker) {
        placingMode = 'drop';
        updateModeIndicator('drop');
      } else {
        checkContinueReady();
      }
    } else {
      dropIndex = snapped.point_index;
      placeDrop(snapped.lat, snapped.lng, snapped.distance_km);
      if (!pickupMarker) {
        placingMode = 'pickup';
        updateModeIndicator('pickup');
      } else {
        checkContinueReady();
      }
    }
  });
}

async function snapToRoute(lat, lng) {
  try {
    const res = await fetch(SNAP_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lat, lng, polyline: currentPolyline })
    });
    return res.ok ? res.json() : null;
  } catch { return null; }
}

async function reverseGeocode(lat, lng) {
  try {
    const res = await fetch(`${REVERSE_GEOCODE_URL}?lat=${lat}&lng=${lng}`);
    const data = await res.json();
    return data.address || `${lat.toFixed(5)}, ${lng.toFixed(5)}`;
  } catch { return `${lat.toFixed(5)}, ${lng.toFixed(5)}`; }
}

function placePickup(lat, lng, walkKm) {
  if (pickupMarker) pickupDropMap.removeLayer(pickupMarker);
  pickupMarker = L.marker([lat, lng], {
    icon: L.divIcon({ className: 'custom-pin pin-green', html: '📍', iconSize: [28, 28], iconAnchor: [14, 28] })
  }).addTo(pickupDropMap);
  document.getElementById('pickupLat').value = lat;
  document.getElementById('pickupLng').value = lng;
  document.getElementById('pickupWalk').style.display = 'flex';
  document.getElementById('pickupWalkDist').textContent = walkKm.toFixed(2);
  reverseGeocode(lat, lng).then(addr => {
    document.getElementById('pickupAddress').textContent = addr;
  });
}

function placeDrop(lat, lng, walkKm) {
  if (dropMarker) pickupDropMap.removeLayer(dropMarker);
  dropMarker = L.marker([lat, lng], {
    icon: L.divIcon({ className: 'custom-pin pin-red', html: '🏁', iconSize: [28, 28], iconAnchor: [14, 28] })
  }).addTo(pickupDropMap);
  document.getElementById('dropLat').value = lat;
  document.getElementById('dropLng').value = lng;
  document.getElementById('dropWalk').style.display = 'flex';
  document.getElementById('dropWalkDist').textContent = walkKm.toFixed(2);
  reverseGeocode(lat, lng).then(addr => {
    document.getElementById('dropAddress').textContent = addr;
  });
}

function checkContinueReady() {
  const ready = document.getElementById('pickupLat').value &&
                document.getElementById('dropLat').value;
  document.getElementById('continueBtn').disabled = !ready || (pickupIndex >= dropIndex);
  
  const statsBox = document.getElementById('dynamicStats');
  if (ready && statsBox) {
    if (pickupIndex >= dropIndex) {
      statsBox.style.display = 'none';
      alert("Drop point must be after pickup point.");
    } else {
      let dist = 0;
      for (let i = pickupIndex; i < dropIndex; i++) {
        dist += haversineSimple(currentPolyline[i][0], currentPolyline[i][1], currentPolyline[i+1][0], currentPolyline[i+1][1]);
      }
      const fare = dist * (typeof PRICE_PER_KM !== 'undefined' ? PRICE_PER_KM : 0);
      document.getElementById('liveDistance').textContent = dist.toFixed(1) + ' km';
      document.getElementById('liveFare').textContent = '₹' + fare.toFixed(0);
      statsBox.style.display = 'block';
    }
  } else if (statsBox) {
    statsBox.style.display = 'none';
  }
}

function updateModeIndicator(mode) {
  const el = document.getElementById('mapModeIndicator');
  if (!el) return;
  if (mode === 'drop') {
    el.innerHTML = '<span class="mode-dot red"></span> Tap the <strong>route</strong> to place <strong>Drop</strong>';
  } else {
    el.innerHTML = '<span class="mode-dot green"></span> Tap the <strong>route</strong> to place <strong>Pickup</strong>';
  }
}

function resetPickupPin() {
  if (pickupMarker) { pickupDropMap.removeLayer(pickupMarker); pickupMarker = null; }
  placingMode = 'pickup';
  pickupIndex = -1;
  document.getElementById('pickupLat').value = '';
  document.getElementById('pickupLng').value = '';
  document.getElementById('pickupAddress').textContent = 'Not set — click the route';
  document.getElementById('pickupWalk').style.display = 'none';
  checkContinueReady();
  updateModeIndicator('pickup');
}

function resetDropPin() {
  if (dropMarker) { pickupDropMap.removeLayer(dropMarker); dropMarker = null; }
  placingMode = 'drop';
  dropIndex = -1;
  document.getElementById('dropLat').value = '';
  document.getElementById('dropLng').value = '';
  document.getElementById('dropAddress').textContent = 'Not set — set pickup first';
  document.getElementById('dropWalk').style.display = 'none';
  checkContinueReady();
  updateModeIndicator('drop');
}

// ===== SUMMARY PAGE =====
function initSummaryMap() {
  const el = document.getElementById('summaryMap');
  if (!el || typeof SUMMARY_POLYLINE === 'undefined') return;

  const center = SUMMARY_POLYLINE[Math.floor(SUMMARY_POLYLINE.length / 2)];
  const map = L.map('summaryMap').setView(center, 13);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '© OpenStreetMap contributors'
  }).addTo(map);

  const latLngs = SUMMARY_POLYLINE.map(p => [p[0], p[1]]);
  const pl = L.polyline(latLngs, { color: '#6c63ff', weight: 4, opacity: 0.7 }).addTo(map);

  if (typeof PICKUP_COORD !== 'undefined') {
    L.marker(PICKUP_COORD, {
      icon: L.divIcon({ className: '', html: '<div style="background:#2ed573;width:14px;height:14px;border-radius:50%;border:3px solid #fff"></div>', iconSize: [14, 14], iconAnchor: [7, 7] })
    }).addTo(map).bindPopup('Pickup');
  }
  if (typeof DROP_COORD !== 'undefined') {
    L.marker(DROP_COORD, {
      icon: L.divIcon({ className: '', html: '<div style="background:#ff4757;width:14px;height:14px;border-radius:50%;border:3px solid #fff"></div>', iconSize: [14, 14], iconAnchor: [7, 7] })
    }).addTo(map).bindPopup('Drop');
  }

  const allPoints = [...latLngs];
  if (typeof PICKUP_COORD !== 'undefined') allPoints.push(PICKUP_COORD);
  if (typeof DROP_COORD !== 'undefined') allPoints.push(DROP_COORD);
  map.fitBounds(L.latLngBounds(allPoints).pad(0.15));
}

// Auto-init on page load
document.addEventListener('DOMContentLoaded', () => {
  initPickupDropMap();
  initSummaryMap();
});

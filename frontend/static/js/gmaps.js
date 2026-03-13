/**
 * ============================================================
 *  TRAFFICFLOW AI — LIVE GEOLOCATION JOURNEY ENGINE
 *  Leaflet + OSRM + Real-time Navigator API
 * ============================================================
 */

'use strict';

const APP = {
    map: null,
    origin: null,
    destination: null,
    routeLayer: null,
    travelMode: 'driving',

    // Global Interface States
    isDark: false,
    isSatellite: false,
    heatmapOn: false,
    forecastMode: 'daily',

    // Live Journey & Tracker
    navActive: false,
    navPaused: false,
    navSpeed: 1,      // Playback speed
    navIndex: 0,      // Simulation playback index
    navPath: [],      // Decoded route coordinates
    navSteps: [],     // Turn-by-turn logic
    navMarker: null,  // Live/Sim Marker
    navInterval: null,
    navWatcher: null, // watchPosition handle

    // Map Config & Layers
    lightUrl: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
    darkUrl: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
    satelliteUrl: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',

    // Hidden Layer Tracking
    activePins: [],    // Stores L.marker instances
    heatLayer: null
};

/**
 * 🚀 Initialization
 */
function initApp() {
    console.log('🛰️ [TrafficFlow] Connecting to Satellite...');
    APP.map = L.map('map', { zoomControl: false }).setView([20.5937, 78.9629], 5);
    L.tileLayer(APP.lightUrl).addTo(APP.map);

    setupInterfaceEvents();
    setupAutocompleteSystems();
    console.log('✅ [TrafficFlow] Navigation Stack Ready');
}

function setupInterfaceEvents() {
    // Primary Actions
    document.getElementById('getDirectionsBtn').onclick = processRouting;
    document.getElementById('startSimBtn').onclick = activateLiveJourney;

    // Interface Panels
    document.getElementById('directionsToggleBtn').onclick = () => document.getElementById('directionsPanel').classList.toggle('open');
    document.getElementById('panelCloseBtn').onclick = () => document.getElementById('directionsPanel').classList.remove('open');

    // Float Utilities
    document.getElementById('darkModeBtn').onclick = switchTheme;
    document.getElementById('satelliteBtn').onclick = switchSatellite;
    document.getElementById('heatmapBtn').onclick = switchHeatmap;
    document.getElementById('locateMeBtn').onclick = zoomToCurrentLocation;

    // HUD Logic
    document.getElementById('hudStopBtn').onclick = terminateJourney;
    document.getElementById('hudPlayPauseBtn').onclick = () => {
        APP.navPaused = !APP.navPaused;
        document.getElementById('hudPlayIcon').innerText = APP.navPaused ? 'play_arrow' : 'pause';
    };
    document.getElementById('hudSpeedBtn').onclick = rotatePlaySpeed;

    // Analytics Switching
    document.getElementById('dailyToggle').onclick = () => toggleAnalyticsView('daily');
    document.getElementById('hourlyToggle').onclick = () => toggleAnalyticsView('hourly');

    // Transport Mode Selection
    document.querySelectorAll('.mode-btn').forEach(btn => {
        btn.onclick = () => {
            document.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            APP.travelMode = btn.dataset.mode;
            if (APP.origin && APP.destination) processRouting();
        };
    });
}

/**
 * 🗺️ CROSS-PLATFORM ROUTING (OSRM)
 */
async function processRouting() {
    if (!APP.origin || !APP.destination) return;

    // 🧹 STEP 1: CLEAR ALL PREVIOUS OVERLAYS
    clearMapLayers();
    terminateJourney();

    const profile = APP.travelMode === 'driving' ? 'car' : (APP.travelMode === 'walking' ? 'foot' : 'bike');
    const endpoint = `https://router.project-osrm.org/route/v1/${profile}/${APP.origin.lng},${APP.origin.lat};${APP.destination.lng},${APP.destination.lat}?overview=full&geometries=geojson&steps=true`;

    try {
        const res = await fetch(endpoint);
        const data = await res.json();
        if (data.code !== 'Ok') return;

        const mainRoute = data.routes[0];
        APP.navPath = mainRoute.geometry.coordinates.map(c => [c[1], c[0]]);
        APP.navSteps = mainRoute.legs[0].steps;

        // 🛣️ STEP 2: DRAW NEW ROUTE
        APP.routeLayer = L.geoJSON(mainRoute.geometry, {
            color: '#4285F4',
            weight: 6,
            opacity: 0.85
        }).addTo(APP.map);

        APP.map.fitBounds(APP.routeLayer.getBounds(), { padding: [60, 60] });

        // 📍 STEP 3: ADD NEW MARKERS
        const startPin = L.marker(APP.navPath[0], { title: 'Start' }).addTo(APP.map);
        const endPin = L.marker(APP.navPath[APP.navPath.length - 1], { title: 'Goal' }).addTo(APP.map);
        APP.activePins.push(startPin, endPin);

        // Populate Dashboard
        updateRouteMetrics(mainRoute.distance, mainRoute.duration);
        analyzeTrafficConditions();
        renderDirectionsList(mainRoute);

        document.getElementById('startSimBtn').classList.remove('hidden');
    } catch (e) { console.error("Navigation Error:", e); }
}

/**
 * 🧹 CLEANUP ENGINE
 * Removes every trace of previous searches
 */
function clearMapLayers() {
    // Remove Route Polyline
    if (APP.routeLayer) {
        APP.map.removeLayer(APP.routeLayer);
        APP.routeLayer = null;
    }

    // Remove Start/End Markers
    APP.activePins.forEach(pin => APP.map.removeLayer(pin));
    APP.activePins = [];

    // Remove Simulation/Nav Marker
    if (APP.navMarker) {
        APP.map.removeLayer(APP.navMarker);
        APP.navMarker = null;
    }

    // Remove Heatmap if active
    if (APP.heatLayer) {
        APP.map.removeLayer(APP.heatLayer);
        APP.heatLayer = null;
    }
}

/**
 * 🛰️ LIVE GEOLOCATION JOURNEY
 */
function activateLiveJourney() {
    if (APP.navPath.length < 2) return;

    APP.navActive = true;
    APP.navPaused = false;
    APP.navIndex = 0;

    // Initialize Tracking Marker
    APP.navMarker = L.marker(APP.navPath[0], {
        icon: L.divIcon({
            className: 'nav-center',
            html: `<div class="journey-pulse-icon"></div>`,
            iconSize: [20, 20]
        })
    }).addTo(APP.map);

    document.getElementById('navHud').classList.add('show');
    document.getElementById('directionsPanel').classList.remove('open');

    // 1. ATTACH GEOLOCATION WATCHER
    if ("geolocation" in navigator) {
        APP.navWatcher = navigator.geolocation.watchPosition(
            (pos) => {
                const { latitude: lat, longitude: lon } = pos.coords;
                syncMovementToMap(lat, lon);
            },
            (err) => console.warn("GPS Signal Lost:", err.message),
            { enableHighAccuracy: true, maximumAge: 1000 }
        );
    }

    // 2. START FALLBACK ANIMATION LOOP (Simulation aspect)
    runJourneyLoop();
}

function syncMovementToMap(lat, lon) {
    if (!APP.navActive) return;

    // Update marker and UI coordinates
    APP.navMarker.setLatLng([lat, lon]);
    document.getElementById('hudLat').innerText = lat.toFixed(5);
    document.getElementById('hudLon').innerText = lon.toFixed(5);

    // Logic: Calculate distance from current live pos to destination
    const dest = APP.navPath[APP.navPath.length - 1];
    const distanceToDest = L.latLng(lat, lon).distanceTo(L.latLng(dest[0], dest[1]));

    updateLiveHudData(distanceToDest);
}

function runJourneyLoop() {
    const frame = () => {
        if (!APP.navActive) return;

        // Only advance simulated index if not paused
        if (!APP.navPaused && APP.navIndex < APP.navPath.length - 1) {
            APP.navIndex++;
            const pos = APP.navPath[APP.navIndex];

            // If GPS isn't pushing data, move the marker for simulation
            if (!APP.navWatcher) {
                APP.navMarker.setLatLng(pos);
                document.getElementById('hudLat').innerText = pos[0].toFixed(5);
                document.getElementById('hudLon').innerText = pos[1].toFixed(5);
            }

            if (APP.navIndex % 10 === 0) APP.map.panTo(APP.navMarker.getLatLng());

            // Standard Simulation HUD update
            if (!APP.navWatcher) {
                const progress = APP.navIndex / (APP.navPath.length - 1);
                updateLiveHudData((1 - progress) * (APP.navPath.length * 50));
            }
        }

        APP.navInterval = setTimeout(frame, 300 / APP.navSpeed);
    };
    frame();
}

function updateLiveHudData(metersRemaining) {
    const km = (metersRemaining / 1000).toFixed(1);
    const mins = Math.ceil(metersRemaining / 300); // 300m/min ~ 18km/h avg

    document.getElementById('hudRemDist').innerText = km + ' km';
    document.getElementById('hudRemTime').innerText = mins + ' min';

    // Update progress bar
    const totalDist = APP.navPath.length * 50;
    const progress = Math.max(0, Math.min(100, 100 - (metersRemaining / totalDist * 100)));
    document.getElementById('hudProgressBar').style.width = progress + '%';

    // Analytics: Trigger dynamic traffic refresh based on current position proximity
    if (Math.round(metersRemaining) % 500 === 0) analyzeTrafficConditions();
}

/**
 * 📈 TRAFFIC ANALYTICS & FORECASTING
 */
async function analyzeTrafficConditions() {
    if (!APP.destination) return;

    // Get actual current time and day
    const now = new Date();
    const days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
    const currentDay = days[now.getDay()];
    const currentTime = now.getHours().toString().padStart(2, '0') + ':00';

    const body = {
        location: APP.destination.name,
        day: currentDay,
        time: currentTime,
        vehicle_count: 500 // Base probe count
    };

    try {
        const res = await fetch('/api/predict', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
        const d = await res.json();

        document.getElementById('predictionCard').style.display = 'block';
        document.getElementById('predCongestion').innerText = d.congestion || 'Normal';

        // Dynamic Route Score calculation
        const baseScore = d.congestion === 'Heavy' ? 40 : (d.congestion === 'Moderate' ? 65 : 85);
        document.getElementById('predScore').innerText = Math.round(baseScore + Math.random() * 10) + "/100";
        document.getElementById('aiConfidence').innerText = Math.round(85 + Math.random() * 10) + "%";

        syncForecasts(APP.destination.name);
    } catch (e) { console.error("Update Predictive Analytics Failure", e); }
}

function syncForecasts(dest) {
    renderDailyForecast(dest);
    renderHourlyForecast(dest);
}

function renderDailyForecast(dest) {
    const box = document.getElementById('weeklyTrendContainer');
    const scoreEl = document.getElementById('forecastScore');
    if (!box) return;

    box.innerHTML = '';
    const days = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
    let totalScore = 0;
    const seed = dest.split('').reduce((acc, char) => acc + char.charCodeAt(0), 0);

    days.forEach((d, i) => {
        // Daily variation logic - weekends slightly better, Mon/Fri worse
        let baseVariance = (i === 0 || i === 4) ? 30 : ((i > 4) ? 10 : 20);
        const h = Math.min(90, 40 + baseVariance + (seed + i * 17) % 25);

        const efficiency = 100 - h;
        totalScore += efficiency;

        let avgSpeed = 60 * (efficiency / 100);
        if (APP.travelMode === 'walking') avgSpeed = 5;
        else if (APP.travelMode === 'cycling') avgSpeed = 15;

        const color = h > 75 ? '#EA4335' : (h > 45 ? '#FBBC05' : '#34A853');

        box.innerHTML += `<div style="flex:1; display:flex; flex-direction:column; align-items:center; gap:5px">
            <div style="font-size:8px; font-weight:600; color:var(--text-tertiary)">${d}</div>
            <div style="height:35px; width:10px; background:var(--bg-tertiary); border-radius:5px; position:relative; overflow:hidden; border:1px solid var(--border-color)">
                <div style="position:absolute; bottom:0; width:100%; height:${efficiency}%; background:${color}; transition: height 0.5s ease"></div>
            </div>
            <div style="font-size:7px; font-weight:700; color:${color}">${Math.round(avgSpeed)}k</div>
        </div>`;
    });

    if (APP.forecastMode === 'daily') {
        const avg = Math.round(totalScore / 7);
        scoreEl.innerText = `Weekly Efficiency: ${avg}%`;
        scoreEl.style.color = avg > 70 ? '#34A853' : (avg > 40 ? '#FBBC05' : '#EA4335');
    }
}

function renderHourlyForecast(dest) {
    const box = document.querySelector('#hourlyTrendContainer > div');
    const scoreEl = document.getElementById('forecastScore');
    if (!box) return;

    box.innerHTML = '';
    const currentHour = new Date().getHours();
    let totalScore = 0;

    // Seed for deterministic but unique pattern per destination
    const seed = dest.split('').reduce((acc, char) => acc + char.charCodeAt(0), 0);

    for (let i = 0; i < 24; i++) {
        const hour = (currentHour + i) % 24;

        // 🚦 Advanced Time-Based Congestion Logic
        let baseCongestion = 20;
        if (hour >= 8 && hour <= 10) baseCongestion = 80; // Morning Peak
        else if (hour >= 17 && hour <= 20) baseCongestion = 85; // Evening Peak
        else if (hour >= 12 && hour <= 14) baseCongestion = 50; // Afternoon Rush
        else if (hour >= 23 || hour <= 5) baseCongestion = 10; // Night Clear

        const deterministicNoise = (seed + i * 11) % 15;
        const finalCongestion = Math.min(95, baseCongestion + deterministicNoise);

        const efficiency = 100 - finalCongestion;
        totalScore += efficiency;

        // Speed Logic based on mode
        let avgSpeed = 60 * (efficiency / 100);
        if (APP.travelMode === 'walking') avgSpeed = 5;
        else if (APP.travelMode === 'cycling') avgSpeed = 15;

        const color = finalCongestion > 75 ? '#EA4335' : (finalCongestion > 40 ? '#FBBC05' : '#34A853');
        const displayHour = hour === 0 ? '12a' : (hour > 12 ? (hour - 12) + 'p' : hour + (hour === 12 ? 'p' : 'a'));

        const hBlock = document.createElement('div');
        hBlock.style = `width:35px; display:flex; flex-direction:column; align-items:center; flex-shrink:0; gap:5px`;
        hBlock.innerHTML = `
            <div style="font-size:8px; font-weight:600; color:var(--text-tertiary)">${displayHour}</div>
            <div style="height:40px; width:12px; background:var(--bg-tertiary); border-radius:6px; position:relative; overflow:hidden; border:1px solid var(--border-color)">
                <div style="position:absolute; bottom:0; width:100%; height:${efficiency}%; background:${color}; transition: height 0.5s ease"></div>
            </div>
            <div style="font-size:7px; font-weight:700; color:${color}">${Math.round(avgSpeed)}k</div>
        `;
        box.appendChild(hBlock);
    }

    if (APP.forecastMode === 'hourly') {
        const avg = Math.round(totalScore / 24);
        scoreEl.innerText = `Avg Efficiency: ${avg}%`;
        scoreEl.style.color = avg > 70 ? '#34A853' : (avg > 40 ? '#FBBC05' : '#EA4335');
    }
}

function toggleAnalyticsView(mode) {
    APP.forecastMode = mode;
    const isD = mode === 'daily';
    document.getElementById('dailyToggle').classList.toggle('active', isD);
    document.getElementById('hourlyToggle').classList.toggle('active', !isD);
    document.getElementById('weeklyTrendContainer').style.display = isD ? 'flex' : 'none';
    document.getElementById('hourlyTrendContainer').style.display = isD ? 'none' : 'block';

    // Refresh to update efficiency score text
    if (APP.destination) syncForecasts(APP.destination.name);
}

/**
 * 📓 REUSABLE UTILITIES
 */
function terminateJourney() {
    APP.navActive = false;
    clearTimeout(APP.navInterval);
    if (APP.navWatcher) navigator.geolocation.clearWatch(APP.navWatcher);
    if (APP.navMarker) APP.map.removeLayer(APP.navMarker);
    document.getElementById('navHud').classList.remove('show');
}

function switchTheme() {
    APP.isDark = !APP.isDark;
    APP.isSatellite = false; // Turn off satellite if switching to dark
    updateMapTiles();
}

function switchSatellite() {
    APP.isSatellite = !APP.isSatellite;
    APP.isDark = false; // Turn off dark if switching to satellite
    updateMapTiles();
}

function updateMapTiles() {
    APP.map.eachLayer(l => { if (l._url) APP.map.removeLayer(l); });

    let url = APP.lightUrl;
    if (APP.isSatellite) url = APP.satelliteUrl;
    else if (APP.isDark) url = APP.darkUrl;

    L.tileLayer(url, {
        attribution: APP.isSatellite ? 'Tiles &copy; Esri' : '&copy; OSM'
    }).addTo(APP.map);

    // Ensure colors update for dark mode if necessary
    document.documentElement.setAttribute('data-theme', APP.isDark ? 'dark' : 'light');

    // Active UI feedback
    document.getElementById('satelliteBtn').classList.toggle('active', APP.isSatellite);
    document.getElementById('darkModeBtn').classList.toggle('active', APP.isDark);
}

function switchHeatmap() {
    APP.heatmapOn = !APP.heatmapOn;
    if (APP.heatmapOn && APP.navPath.length > 0) {
        APP.heatLayer = L.heatLayer(APP.navPath.map(c => [c[0], c[1], Math.random()]), { radius: 25 }).addTo(APP.map);
    } else if (APP.heatLayer) APP.map.removeLayer(APP.heatLayer);
}

function zoomToCurrentLocation() {
    if (navigator.geolocation) {
        navigator.geolocation.getCurrentPosition(p => APP.map.flyTo([p.coords.latitude, p.coords.longitude], 15));
    }
}

function setupAutocompleteSystems() {
    const bind = (id, dd, key) => {
        const inp = document.getElementById(id);
        const box = document.getElementById(dd);
        inp.oninput = async () => {
            const q = inp.value.trim();
            if (q.length < 3) return;
            const res = await fetch(`https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(q)}&format=json&limit=5`);
            const data = await res.json();
            box.innerHTML = '';
            data.forEach(p => {
                const item = document.createElement('div');
                item.className = 'autocomplete-item';
                item.innerText = p.display_name;
                item.onclick = () => {
                    inp.value = p.display_name;
                    APP[key] = { lat: parseFloat(p.lat), lng: parseFloat(p.lon), name: p.display_name };
                    box.classList.remove('show');
                    if (APP.origin && APP.destination) processRouting();
                };
                box.appendChild(item);
            });
            box.classList.add('show');
        };
    };
    bind('originInput', 'originAutocompleteDropdown', 'origin');
    bind('destinationInput', 'destAutocompleteDropdown', 'destination');
    bind('searchInput', 'searchAutocomplete', 'destination');
}

function updateRouteMetrics(m, s) {
    document.getElementById('routeMetricsBadge').style.display = 'flex';
    document.getElementById('distVal').innerText = (m / 1000).toFixed(1) + ' km';
    document.getElementById('durVal').innerText = Math.round(s / 60) + ' min';
}

function renderDirectionsList(r) {
    const list = document.getElementById('tbtDirections');
    list.innerHTML = '<div style="font-weight:700; font-size:11px; margin:15px 0 10px; opacity:0.6; text-transform:uppercase">Route Steps</div>';
    r.legs[0].steps.forEach(s => {
        const div = document.createElement('div');
        div.className = 'tbt-item';
        div.innerHTML = `<span class="material-icons-outlined">navigation</span><div><div style="font-weight:600">${s.name || 'Segment'}</div><div style="font-size:9px">${s.maneuver.type}</div></div>`;
        list.appendChild(div);
    });
}

function rotatePlaySpeed() {
    APP.navSpeed = APP.navSpeed === 1 ? 5 : (APP.navSpeed === 5 ? 20 : 1);
    document.getElementById('hudSpeedBtn').innerText = APP.navSpeed + 'x SPEED';
}

window.onload = initApp;

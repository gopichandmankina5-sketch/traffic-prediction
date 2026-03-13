/**
 * Production-Level Navigation Application
 * MapLibre GL JS with Traffic Prediction
 * Core Logic & Map Management
 */

// Debug Logger Utility
const logger = {
    info: (msg, data = '') => console.log(`%c[MapLibre Info] ${msg}`, 'color: #1a73e8; font-weight: bold', data),
    success: (msg, data = '') => console.log(`%c[MapLibre Success] ${msg}`, 'color: #34a853; font-weight: bold', data),
    error: (msg, error = '') => console.error(`%c[MapLibre Error] ${msg}`, 'color: #ea4335; font-weight: bold', error),
    warn: (msg, data = '') => console.warn(`%c[MapLibre Warning] ${msg}`, 'color: #fbbc04; font-weight: bold', data)
};

// Fallback Tile Provider (OpenStreetMap)
const FALLBACK_STYLE = {
    "version": 8,
    "sources": {
        "osm": {
            "type": "raster",
            "tiles": ["https://a.tile.openstreetmap.org/{z}/{x}/{y}.png"],
            "tileSize": 256,
            "attribution": "&copy; OpenStreetMap Contributors"
        }
    },
    "layers": [
        {
            "id": "osm-tiles",
            "type": "raster",
            "source": "osm",
            "minzoom": 0,
            "maxzoom": 19
        }
    ]
};

const DEFAULT_STYLE = 'https://demotiles.maplibre.org/style.json';

// Global State Management
const state = {
    map: null,
    isLoaded: false,
    markers: {
        origin: null,
        destination: null,
        current: null // Blue pulsing dot
    },
    watchId: null,
    accuracyCircleSourceId: 'user-accuracy-source',
    routes: [],
    selectedRouteIndex: 0,
    routeLayers: [], // Format: {sourceId, layerId}
    originData: null,
    destinationData: null,
    navigationActive: false,
    currentMapStyle: FALLBACK_STYLE,
    trafficLayerActive: false
};

// Initialize Application
document.addEventListener('DOMContentLoaded', () => {
    logger.info('Initializing Application...');
    showMapLoading(true);

    initializeMap();
    setupEventListeners();
    enableLiveLocationTracking(); // Part 1: Start tracking immediately
});

/**
 * Initialize MapLibre Map
 */
function initializeMap() {
    try {
        state.map = new maplibregl.Map({
            container: 'map',
            style: state.currentMapStyle,
            center: [78.9629, 20.5937],
            zoom: 5,
            pitch: 0,
            attributionControl: false
        });

        state.map.on('load', () => {
            state.isLoaded = true;
            logger.success('Map loaded successfully');
            showMapLoading(false);
            state.map.resize();

            // Add user accuracy source early
            if (!state.map.getSource(state.accuracyCircleSourceId)) {
                state.map.addSource(state.accuracyCircleSourceId, {
                    type: 'geojson',
                    data: { type: 'FeatureCollection', features: [] }
                });
                state.map.addLayer({
                    id: 'user-accuracy-layer',
                    type: 'fill',
                    source: state.accuracyCircleSourceId,
                    paint: {
                        'fill-color': '#1a73e8',
                        'fill-opacity': 0.1
                    }
                });
            }
        });

        state.map.on('style.load', () => {
            logger.info('Style reloaded.');
            if (state.routes.length > 0) renderRoutes(state.routes);
        });

        state.map.addControl(new maplibregl.NavigationControl({ showCompass: true }), 'bottom-right');

    } catch (err) {
        logger.error('Initialization Exception:', err);
        showErrorUI('Critical error during map initialization.');
    }
}

// -----------------------------
// PART 1: LIVE CURRENT LOCATION
// -----------------------------

function enableLiveLocationTracking() {
    if (!navigator.geolocation) {
        logger.error('Geolocation not supported');
        return;
    }

    state.watchId = navigator.geolocation.watchPosition(
        updateUserLocation,
        (err) => logger.error('Geolocation Error:', err.message),
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
    );
}

function updateUserLocation(position) {
    const { latitude, longitude, accuracy } = position.coords;
    const coords = [longitude, latitude];

    // 1. Update Pulsing Dot Marker
    if (!state.markers.current) {
        const el = document.createElement('div');
        el.className = 'user-location-marker';
        el.innerHTML = '<div class="pulse"></div><div class="dot"></div>';

        state.markers.current = new maplibregl.Marker({ element: el })
            .setLngLat(coords)
            .addTo(state.map);

        // Initial zoom to user
        state.map.flyTo({ center: coords, zoom: 15, duration: 2000 });
    } else {
        state.markers.current.setLngLat(coords);
    }

    // 2. Update Accuracy Circle
    if (state.isLoaded && state.map.getSource(state.accuracyCircleSourceId)) {
        const circleGeojson = createGeoJSONCircle(coords, accuracy / 1000); // meters to km
        state.map.getSource(state.accuracyCircleSourceId).setData(circleGeojson);
    }

    // 3. Smooth Camera Follow in Navigation Mode
    if (state.navigationActive) {
        state.map.easeTo({ center: coords, duration: 1000 });
    }

    // Auto-fill origin if empty
    if (!state.originData) {
        state.originData = { longitude, latitude, address: "Current Location" };
        document.getElementById('originInput').value = "My Location";
    }
}

function createGeoJSONCircle(center, radiusInKm, points = 64) {
    const coords = [];
    const distanceX = radiusInKm / (111.32 * Math.cos(center[1] * Math.PI / 180));
    const distanceY = radiusInKm / 110.574;

    for (let i = 0; i < points; i++) {
        const theta = (i / points) * (2 * Math.PI);
        const x = distanceX * Math.cos(theta);
        const y = distanceY * Math.sin(theta);
        coords.push([center[0] + x, center[1] + y]);
    }
    coords.push(coords[0]);

    return {
        type: 'Feature',
        geometry: { type: 'Polygon', coordinates: [coords] }
    };
}

// ---------------------------------
// PART 2: FIX ROUTE SEARCH SYSTEM
// ---------------------------------

// ---------------------------------
// PART 2: High-Fidelity Route Search
// ---------------------------------

/**
 * fetchRoutes: Uses Mapbox Directions API with full geometry parameters
 */
async function fetchRoutes() {
    const origin = document.getElementById('originInput').value;
    const destination = document.getElementById('destinationInput').value;

    if (!origin || !destination) {
        showToast('Please enter both origin and destination', 'warn');
        return;
    }

    logger.info(`Fetching road-aligned routes for: ${origin} to ${destination}`);
    document.getElementById('searchSection').style.display = 'none';
    document.getElementById('loadingSection').style.display = 'flex';

    clearRoutes();

    try {
        const response = await fetch('/api/route', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                start: origin,
                end: destination,
                vehicle: 'car',
                start_coords: state.originData ? [state.originData.latitude, state.originData.longitude] : null,
                end_coords: state.destinationData ? [state.destinationData.latitude, state.destinationData.longitude] : null
            })
        });

        const data = await response.json();
        if (data && data.routes && data.routes.length > 0) {
            state.routes = data.routes;
            renderRoutes(data.routes);
            displayRouteList(data.routes);
        } else {
            throw new Error('No road-following routes found');
        }
    } catch (err) {
        logger.error('Routing Error:', err);
        showToast('Failed to find real road paths.', 'error');
        backToSearch();
    } finally {
        document.getElementById('loadingSection').style.display = 'none';
    }
}

/**
 * renderRoutes: Renders multiple road paths using full coordinate arrays
 */
function renderRoutes(routes) {
    if (!state.isLoaded) return;
    clearRoutes();

    routes.forEach((route, index) => {
        const sourceId = `route-source-${index}`;
        const layerId = `route-layer-${index}`;

        // CRITICAL: Using the full road geometry from the API
        const routeGeometry = route.geometry;

        state.map.addSource(sourceId, {
            type: 'geojson',
            data: {
                type: 'Feature',
                properties: {},
                geometry: routeGeometry
            }
        });

        state.map.addLayer({
            id: layerId,
            type: 'line',
            source: sourceId,
            layout: { 'line-join': 'round', 'line-cap': 'round' },
            paint: {
                'line-color': index === 0 ? '#1a73e8' : '#9aa0a6',
                'line-width': index === 0 ? 7 : 4,
                'line-opacity': index === 0 ? 0.9 : 0.4
            }
        });

        state.routeLayers.push({ sourceId, layerId });
    });

    selectRouteByIndex(0);

    if (routes[0]) {
        const coords = routes[0].geometry.coordinates;
        const bounds = coords.reduce((acc, coord) => acc.extend(coord), new maplibregl.LngLatBounds(coords[0], coords[0]));
        state.map.fitBounds(bounds, { padding: 100 });
    }
}

function clearRoutes() {
    state.routeLayers.forEach(rl => {
        if (state.map.getLayer(rl.layerId)) state.map.removeLayer(rl.layerId);
        if (state.map.getSource(rl.sourceId)) state.map.removeSource(rl.sourceId);
    });
    state.routeLayers = [];
}

// ---------------------------------
// PART 3: MULTIPLE ROUTE SELECTION
// ---------------------------------

window.selectRouteByIndex = (index) => {
    state.selectedRouteIndex = index;
    logger.info(`Selecting route index ${index}`);

    state.routeLayers.forEach((rl, i) => {
        const isSelected = i === index;

        state.map.setPaintProperty(rl.layerId, 'line-color', isSelected ? '#1a73e8' : '#9aa0a6');
        state.map.setPaintProperty(rl.layerId, 'line-width', isSelected ? 8 : 4);
        state.map.setPaintProperty(rl.layerId, 'line-opacity', isSelected ? 0.9 : 0.4);

        // Move selected layer to top
        if (isSelected) {
            state.map.moveLayer(rl.layerId);
        }
    });

    // Update UI Stats in Sidebar
    const route = state.routes[index];
    if (route) {
        document.querySelectorAll('.route-card').forEach((card, i) => {
            card.classList.toggle('selected', i === index);
        });

        // Update global distance/time display if they exist
        const distEl = document.getElementById('navDistance');
        const etaEl = document.getElementById('navETA');
        if (distEl) distEl.innerText = `${route.distance.toFixed(1)} km`;
        if (etaEl) etaEl.innerText = `${route.duration.toFixed(0)} min`;
    }
};

// ---------------------------------
// UI HELPERS & SEARCH LOGIC
// ---------------------------------

function setupEventListeners() {
    document.getElementById('searchRoutesBtn')?.addEventListener('click', fetchRoutes);
    document.getElementById('currentLocationBtn')?.addEventListener('click', () => {
        if (state.markers.current) {
            state.map.flyTo({ center: state.markers.current.getLngLat(), zoom: 16 });
        }
    });

    // Autocomplete
    const originInput = document.getElementById('originInput');
    const destInput = document.getElementById('destinationInput');
    if (originInput) originInput.addEventListener('input', debounce((e) => handleAutocomplete(e, 'origin'), 400));
    if (destInput) destInput.addEventListener('input', debounce((e) => handleAutocomplete(e, 'destination'), 400));

    document.getElementById('backToSearch')?.addEventListener('click', backToSearch);
    document.getElementById('startNavigationBtn')?.addEventListener('click', simulateRoute);
    document.getElementById('stopNavigation')?.addEventListener('click', stopNavigation);
}

async function handleAutocomplete(event, type) {
    const query = event.target.value.trim();
    const dropdown = document.getElementById(`${type}Dropdown`);

    if (query.length < 3) {
        dropdown?.classList.remove('active');
        return;
    }

    try {
        const response = await fetch(`/api/suggest?q=${encodeURIComponent(query)}`);
        const data = await response.json();
        if (data && dropdown) {
            displayAutocomplete(data, dropdown, type);
        }
    } catch (error) {
        logger.error('Autocomplete Error:', error);
    }
}

function displayAutocomplete(features, dropdown, type) {
    dropdown.innerHTML = features.map(f => `
        <div class="autocomplete-item" onclick="selectLocation('${type}', ${f.lon}, ${f.lat}, '${f.display_name}')">
            <i class="fas fa-map-marker-alt"></i>
            <div class="autocomplete-item-content">
                <div class="autocomplete-item-name">${f.display_name.split(',')[0]}</div>
                <div class="autocomplete-item-address">${f.display_name}</div>
            </div>
        </div>
    `).join('');
    dropdown.classList.add('active');
}

window.selectLocation = (type, lng, lat, address) => {
    const data = { longitude: lng, latitude: lat, address };
    if (type === 'origin') state.originData = data;
    else state.destinationData = data;

    document.getElementById(`${type}Input`).value = address.split(',')[0];
    document.getElementById(`${type}Dropdown`).classList.remove('active');

    // Update markers
    if (state.markers[type]) state.markers[type].remove();
    state.markers[type] = new maplibregl.Marker({ color: type === 'origin' ? '#1a73e8' : '#ea4335' })
        .setLngLat([lng, lat])
        .addTo(state.map);

    state.map.flyTo({ center: [lng, lat], zoom: 14 });
};

function displayRouteList(routes) {
    const container = document.getElementById('routesList');
    if (!container) return;

    container.innerHTML = routes.map((r, i) => `
        <div class="route-card ${i === 0 ? 'selected' : ''}" onclick="selectRouteByIndex(${i})">
            <div class="route-card-header">
                <div class="route-title">
                    <h3>Option ${i + 1}</h3>
                    ${i === 0 ? '<span class="recommended-badge">Fastest</span>' : ''}
                </div>
            </div>
            <div class="route-stats">
                <div class="route-stat">
                    <span class="route-stat-label">Time</span>
                    <span class="route-stat-value">${r.duration.toFixed(0)}<span class="route-stat-unit">min</span></span>
                </div>
                <div class="route-stat">
                    <span class="route-stat-label">Distance</span>
                    <span class="route-stat-value">${r.distance.toFixed(1)}<span class="route-stat-unit">km</span></span>
                </div>
            </div>
            <div class="traffic-badge">
                <span class="traffic-dot ${r.congestion.toLowerCase()}"></span>
                <span>${r.congestion} Traffic</span>
            </div>
        </div>
    `).join('');
    document.getElementById('routesSection').style.display = 'flex';
}

/**
 * simulateRoute: Handles the professional road-following animation loop
 */
let animationFrameId = null;

function simulateRoute() {
    const route = state.routes[state.selectedRouteIndex];
    if (!route) return;

    const routeCoords = route.geometry.coordinates;
    state.navigationActive = true;
    document.getElementById('navigationModal').style.display = 'block';

    let i = 0;
    let progress = 0;
    const speed = 0.05; // Animation resolution

    // Initialize Marker
    if (state.markers.current) state.markers.current.remove();
    const el = document.createElement('div');
    el.className = 'user-location-marker';
    el.innerHTML = '<div class="pulse"></div><div class="dot" style="background: #1a73e8"></div>';

    state.markers.current = new maplibregl.Marker({ element: el, rotationAlignment: 'map' })
        .setLngLat(routeCoords[0])
        .addTo(state.map);

    function animate() {
        if (!state.navigationActive || i >= routeCoords.length - 1) {
            cancelAnimationFrame(animationFrameId);
            if (i >= routeCoords.length - 1) alert("Destination reached!");
            return;
        }

        const point1 = routeCoords[i];
        const point2 = routeCoords[i + 1];

        // Interpolation for smooth motion
        progress += speed;
        if (progress >= 1) {
            progress = 0;
            i++;
        }

        const currentPos = [
            point1[0] + (point2[0] - point1[0]) * progress,
            point1[1] + (point2[1] - point1[1]) * progress
        ];

        // Update Position
        state.markers.current.setLngLat(currentPos);

        // Dynamic Camera & Bearing
        const bearing = calculateBearing(point1, point2);
        state.map.easeTo({
            center: currentPos,
            bearing: bearing,
            pitch: 60,
            zoom: 16,
            duration: 100
        });

        // Update UI Stats
        const pct = (i + progress) / routeCoords.length;
        document.getElementById('navDistance').innerText = `${((1 - pct) * route.distance).toFixed(1)} km`;
        document.getElementById('navETA').innerText = `${((1 - pct) * route.duration).toFixed(0)} min`;

        animationFrameId = requestAnimationFrame(animate);
    }

    animationFrameId = requestAnimationFrame(animate);
}

function stopNavigation() {
    state.navigationActive = false;
    if (animationFrameId) cancelAnimationFrame(animationFrameId);
    document.getElementById('navigationModal').style.display = 'none';
    state.map.easeTo({ pitch: 0, bearing: 0, zoom: 14, duration: 1000 });
}

// Math Utility for Bearing
function calculateBearing(p1, p2) {
    const lon1 = p1[0] * Math.PI / 180;
    const lat1 = p1[1] * Math.PI / 180;
    const lon2 = p2[0] * Math.PI / 180;
    const lat2 = p2[1] * Math.PI / 180;
    const y = Math.sin(lon2 - lon1) * Math.cos(lat2);
    const x = Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(lon2 - lon1);
    return (Math.atan2(y, x) * 180 / Math.PI + 360) % 360;
}

function backToSearch() {
    document.getElementById('routesSection').style.display = 'none';
    document.getElementById('searchSection').style.display = 'block';
    clearRoutes();
}

function showMapLoading(show) {
    const loader = document.getElementById('mapLoading');
    if (loader) loader.style.display = show ? 'flex' : 'none';
}

function showErrorUI(msg) {
    const mapEl = document.getElementById('map');
    if (mapEl) mapEl.innerHTML = `<div style="padding:20px;text-align:center;color:#ea4335;"><h2>Critical Error</h2><p>${msg}</p></div>`;
}

function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    if (!container) return;
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerText = message;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 4000);
}

function debounce(func, wait) {
    let timeout;
    return (...args) => {
        clearTimeout(timeout);
        timeout = setTimeout(() => func.apply(this, args), wait);
    };
}

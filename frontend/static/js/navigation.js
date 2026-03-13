/**
 * GOOGLE MAPS NAVIGATION ENGINE
 * Core simulation logic for smooth road-following movement
 */

window.NavEngine = (function () {
    let state = {
        map: null,
        marker: null,
        path: [],
        currentIndex: 0,
        progress: 0,
        animationId: null,
        isPaused: false,
        speed: 0.0005, // Base step size
        onUpdate: null,
        onFinish: null
    };

    /**
     * Start simulation along a specific path
     */
    function start(map, coordinates, callbacks = {}) {
        stop(); // Clean up existing

        state.map = map;
        state.path = coordinates;
        state.currentIndex = 0;
        state.progress = 0;
        state.isPaused = false;
        state.onUpdate = callbacks.onUpdate;
        state.onFinish = callbacks.onFinish;

        // Initialize user marker
        const el = document.createElement('div');
        el.className = 'user-marker';

        state.marker = new maplibregl.Marker({
            element: el,
            rotationAlignment: 'map'
        })
            .setLngLat(state.path[0])
            .addTo(map);

        // Tilt camera for navigation
        map.easeTo({
            center: state.path[0],
            pitch: 60,
            zoom: 18,
            duration: 1500
        });

        requestAnimationFrame(animate);
    }

    function animate(time) {
        if (!state.marker || state.isPaused) return;

        if (state.currentIndex >= state.path.length - 1) {
            if (state.onFinish) state.onFinish();
            return;
        }

        const point1 = state.path[state.currentIndex];
        const point2 = state.path[state.currentIndex + 1];

        // Dynamic Speed Variation: Move faster on long straight segments, slower on turns/short segments
        const dx = point2[0] - point1[0];
        const dy = point2[1] - point1[1];
        const dist = Math.sqrt(dx * dx + dy * dy);

        // Base speed factor adjusted by segment length
        const speedFactor = Math.max(0.0002, Math.min(0.005, 0.00001 / dist));
        state.progress += speedFactor;

        if (state.progress >= 1) {
            state.progress = 0;
            state.currentIndex++;
            if (state.onUpdate) state.onUpdate(state.currentIndex);

            // Re-calculate speed based on segment duration/length if available
            // For now use a consistent smooth speed
        }

        const lng = point1[0] + (point2[0] - point1[0]) * state.progress;
        const lat = point1[1] + (point2[1] - point1[1]) * state.progress;
        const currentPos = [lng, lat];

        // Update Marker
        state.marker.setLngLat(currentPos);

        // Update Camera Tracking
        const bearing = calculateBearing(point1, point2);
        state.map.setCenter(currentPos);
        state.map.setBearing(bearing);

        state.animationId = requestAnimationFrame(animate);
    }

    function stop() {
        if (state.animationId) cancelAnimationFrame(state.animationId);
        if (state.marker) state.marker.remove();
        state.marker = null;
        state.animationId = null;
    }

    function togglePause() {
        state.isPaused = !state.isPaused;
        if (!state.isPaused) requestAnimationFrame(animate);
        return state.isPaused;
    }

    /**
     * Math helper for rotation
     */
    function calculateBearing(p1, p2) {
        const rad = Math.PI / 180;
        const lat1 = p1[1] * rad;
        const lat2 = p2[1] * rad;
        const lon1 = p1[0] * rad;
        const lon2 = p2[0] * rad;

        const y = Math.sin(lon2 - lon1) * Math.cos(lat2);
        const x = Math.cos(lat1) * Math.sin(lat2) -
            Math.sin(lat1) * Math.cos(lat2) * Math.cos(lon2 - lon1);

        const bearing = Math.atan2(y, x) * 180 / Math.PI;
        return (bearing + 360) % 360;
    }

    return {
        start,
        stop,
        togglePause
    };
})();

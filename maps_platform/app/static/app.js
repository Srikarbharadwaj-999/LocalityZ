let map;
let searchMarker = null;
let savedPlaceMarkers = {};
let routeStartMarker = null;
let routeEndMarker = null;
let routePolyline = null;
let activeUserMarkers = {};
let activeUserTrails = {};

let mapPickerMode = null; // 'start' or 'end' or null

// Setup socket properties
let socket = null;
let watchId = null;
let mockInterval = null;

// Premium custom Leaflet div icons using FontAwesome
const searchIcon = L.divIcon({
    html: '<div style="color: #6366f1; font-size: 24px; filter: drop-shadow(0px 2px 4px rgba(0,0,0,0.5));"><i class="fa-solid fa-location-dot"></i></div>',
    className: 'custom-map-icon',
    iconSize: [24, 24],
    iconAnchor: [12, 24],
    popupAnchor: [0, -24]
});

const startIcon = L.divIcon({
    html: '<div style="color: #10b981; font-size: 20px; filter: drop-shadow(0px 2px 4px rgba(0,0,0,0.5));"><i class="fa-solid fa-circle-play"></i></div>',
    className: 'custom-map-icon',
    iconSize: [20, 20],
    iconAnchor: [10, 20]
});

const endIcon = L.divIcon({
    html: '<div style="color: #ef4444; font-size: 20px; filter: drop-shadow(0px 2px 4px rgba(0,0,0,0.5));"><i class="fa-solid fa-flag-checkered"></i></div>',
    className: 'custom-map-icon',
    iconSize: [20, 20],
    iconAnchor: [10, 20]
});

const savedIcon = L.divIcon({
    html: '<div style="color: #eab308; font-size: 18px; filter: drop-shadow(0px 2px 4px rgba(0,0,0,0.5));"><i class="fa-solid fa-star"></i></div>',
    className: 'custom-map-icon',
    iconSize: [18, 18],
    iconAnchor: [9, 18],
    popupAnchor: [0, -18]
});

function getUserIcon(color = "#06b6d4") {
    return L.divIcon({
        html: `<div style="color: ${color}; font-size: 20px; filter: drop-shadow(0px 2px 4px rgba(0,0,0,0.5));"><i class="fa-solid fa-location-arrow"></i></div>`,
        className: 'custom-map-icon',
        iconSize: [20, 20],
        iconAnchor: [10, 10],
        popupAnchor: [0, -10]
    });
}

// 1. Initialise Map and client bindings
document.addEventListener("DOMContentLoaded", () => {
    map = L.map('map', { zoomControl: false }).setView([40.7128, -74.0060], 12);

    // Dark Matter tiles
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>',
        subdomains: 'abcd',
        maxZoom: 20
    }).addTo(map);

    L.control.zoom({ position: 'bottomright' }).addTo(map);

    // Click picker handler
    map.on('click', (e) => {
        if (mapPickerMode === 'start') {
            setRoutePoint('start', e.latlng.lat, e.latlng.lng);
        } else if (mapPickerMode === 'end') {
            setRoutePoint('end', e.latlng.lat, e.latlng.lng);
        }
    });

    // Populate data
    loadSavedPlaces();
    loadSearchHistory();
    connectWebSocket();

    // Attach listeners
    document.getElementById('search-submit').addEventListener('click', executeSearch);
    document.getElementById('search-input').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') executeSearch();
    });
    document.getElementById('calculate-route-btn').addEventListener('click', calculateRoute);
    document.getElementById('logout-btn').addEventListener('click', logout);
    
    // Tracking switch listener
    const trackingSwitch = document.getElementById('tracking-switch');
    if (trackingSwitch) {
        trackingSwitch.addEventListener('change', (e) => {
            if (e.target.checked) {
                startTracking();
            } else {
                stopTracking();
            }
        });
    }
});


// 2. Place search and logging
async function executeSearch() {
    const query = document.getElementById('search-input').value.trim();
    if (!query) return;

    try {
        const res = await fetch(`/locations/search?query=${encodeURIComponent(query)}`);
        const data = await res.json();
        
        const resultsBox = document.getElementById('search-results');
        resultsBox.innerHTML = "";
        
        if (data.length === 0) {
            resultsBox.innerHTML = '<div style="padding:10px; font-size:0.75rem; color:var(--text-muted);">No results found.</div>';
            resultsBox.style.display = "block";
            return;
        }

        data.forEach(place => {
            const item = document.createElement('div');
            item.className = 'search-result-item';
            item.innerHTML = `
                <span class="place-title">${place.name}</span>
                <span class="place-coords">${place.latitude.toFixed(5)}, ${place.longitude.toFixed(5)}</span>
            `;
            item.addEventListener('click', () => selectSearchResult(place));
            resultsBox.appendChild(item);
        });
        resultsBox.style.display = "block";
    } catch (e) {
        showToast("Search failed.", "danger");
    }
}

function selectSearchResult(place) {
    document.getElementById('search-results').style.display = "none";
    document.getElementById('search-input').value = place.name;

    if (searchMarker) map.removeLayer(searchMarker);

    searchMarker = L.marker([place.latitude, place.longitude], { icon: searchIcon }).addTo(map);
    searchMarker.bindPopup(`<b>${place.name}</b>`).openPopup();
    map.setView([place.latitude, place.longitude], 14);

    document.getElementById('selected-place-name').textContent = place.name;
    document.getElementById('selected-place-coords').textContent = `${place.latitude.toFixed(5)}, ${place.longitude.toFixed(5)}`;
    
    const saveBtn = document.getElementById('save-selected-btn');
    saveBtn.onclick = () => openSaveModal(place.name, place.latitude, place.longitude);

    document.getElementById('selected-marker-panel').style.display = "block";
    loadSearchHistory();
}

function clearSelectedMarker() {
    if (searchMarker) {
        map.removeLayer(searchMarker);
        searchMarker = null;
    }
    document.getElementById('selected-marker-panel').style.display = "none";
}


// 3. Bookmarks CRUD
let currentModalData = null;
let editingPlaceId = null;

function openSaveModal(defaultName, lat, lon, id = null) {
    currentModalData = { lat, lon };
    editingPlaceId = id;
    
    const modal = document.getElementById('save-place-modal');
    const input = document.getElementById('bookmark-name');
    const title = document.getElementById('modal-title-text');
    const submitBtn = document.getElementById('modal-submit-btn');

    modal.style.display = "flex";
    input.value = defaultName;

    if (id) {
        title.textContent = "Rename Bookmark";
        submitBtn.onclick = submitEditPlace;
    } else {
        title.textContent = "Save Bookmark";
        submitBtn.onclick = submitSavePlace;
    }
}

function closeSaveModal() {
    document.getElementById('save-place-modal').style.display = "none";
    currentModalData = null;
    editingPlaceId = null;
}

async function submitSavePlace() {
    const name = document.getElementById('bookmark-name').value.trim();
    if (!name || !currentModalData) return;

    try {
        const res = await fetch("/locations/save", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                place_name: name,
                latitude: currentModalData.lat,
                longitude: currentModalData.lon
            })
        });

        if (res.ok) {
            showToast("Bookmark saved!", "success");
            closeSaveModal();
            clearSelectedMarker();
            loadSavedPlaces();
        } else {
            showToast("Failed to save location.", "danger");
        }
    } catch (e) {
        showToast("Error reaching server.", "danger");
    }
}

async function submitEditPlace() {
    const name = document.getElementById('bookmark-name').value.trim();
    if (!name || !editingPlaceId || !currentModalData) return;

    try {
        const res = await fetch(`/locations/saved/${editingPlaceId}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                place_name: name,
                latitude: currentModalData.lat,
                longitude: currentModalData.lon
            })
        });

        if (res.ok) {
            showToast("Bookmark updated!", "success");
            closeSaveModal();
            loadSavedPlaces();
        } else {
            showToast("Failed to update bookmark.", "danger");
        }
    } catch (e) {
        showToast("Error reaching server.", "danger");
    }
}

async function loadSavedPlaces() {
    try {
        const res = await fetch("/locations/saved");
        const places = await res.json();
        
        Object.values(savedPlaceMarkers).forEach(m => map.removeLayer(m));
        savedPlaceMarkers = {};

        const listDiv = document.getElementById('saved-places-list');
        listDiv.innerHTML = "";

        if (places.length === 0) {
            listDiv.innerHTML = '<p style="text-align: center; font-size: 0.75rem; color: var(--text-muted); padding: 16px;">No saved bookmarks yet.</p>';
            return;
        }

        places.forEach(place => {
            // Draw bookmarks marker
            const m = L.marker([place.latitude, place.longitude], { icon: savedIcon }).addTo(map);
            m.bindPopup(`<b>${place.place_name}</b>`);
            savedPlaceMarkers[place.id] = m;

            // Render list card
            const card = document.createElement("div");
            card.className = "saved-place-card";
            card.innerHTML = `
                <div class="saved-place-info">
                    <div class="saved-place-name">${place.place_name}</div>
                    <div class="saved-place-coords">${place.latitude.toFixed(4)}, ${place.longitude.toFixed(4)}</div>
                </div>
                <div class="saved-place-actions">
                    <button class="action-btn" onclick="openSaveModal('${place.place_name}', ${place.latitude}, ${place.longitude}, ${place.id})" title="Edit"><i class="fa-solid fa-pen"></i></button>
                    <button class="action-btn btn-delete" onclick="deleteSavedPlace(${place.id})" title="Delete"><i class="fa-solid fa-trash-can"></i></button>
                </div>
            `;
            
            card.querySelector(".saved-place-info").addEventListener('click', () => {
                map.setView([place.latitude, place.longitude], 15);
                m.openPopup();
            });

            listDiv.appendChild(card);
        });
    } catch (e) {
        console.error("Error loading saved places:", e);
    }
}

async function deleteSavedPlace(id) {
    if (!confirm("Delete this bookmark?")) return;
    try {
        const res = await fetch(`/locations/saved/${id}`, { method: "DELETE" });
        if (res.ok) {
            showToast("Bookmark deleted.", "success");
            loadSavedPlaces();
        } else {
            showToast("Failed to delete bookmark.", "danger");
        }
    } catch (e) {
        showToast("Error connecting to server.", "danger");
    }
}


// 4. Routing
function enableMapPicker(pointType) {
    window.disableAllMapPickers();
    mapPickerMode = pointType;
    document.getElementById(`picker-${pointType}-btn`).style.backgroundColor = 'var(--accent-secondary)';
    document.getElementById(`picker-${pointType}-btn`).style.color = 'var(--text-inverse)';
    showToast(`Click on the map to set the ${pointType} coordinate.`, "info");
}

window.disableAllMapPickers = function() {
    mapPickerMode = null;
    ['start', 'end'].forEach(pt => {
        const btn = document.getElementById(`picker-${pt}-btn`);
        if (btn) {
            btn.style.backgroundColor = '';
            btn.style.color = '';
        }
    });
}

function setRoutePoint(type, lat, lon) {
    window.disableAllMapPickers();
    
    const input = document.getElementById(`route-${type}`);
    input.value = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
    input.dataset.lat = lat;
    input.dataset.lon = lon;

    if (type === 'start') {
        if (routeStartMarker) map.removeLayer(routeStartMarker);
        routeStartMarker = L.marker([lat, lon], { icon: startIcon, draggable: true }).addTo(map);
        routeStartMarker.on('dragend', () => {
            const pos = routeStartMarker.getLatLng();
            setRoutePoint('start', pos.lat, pos.lng);
        });
    } else {
        if (routeEndMarker) map.removeLayer(routeEndMarker);
        routeEndMarker = L.marker([lat, lon], { icon: endIcon, draggable: true }).addTo(map);
        routeEndMarker.on('dragend', () => {
            const pos = routeEndMarker.getLatLng();
            setRoutePoint('end', pos.lat, pos.lng);
        });
    }
}

async function calculateRoute() {
    const startInput = document.getElementById('route-start');
    const endInput = document.getElementById('route-end');

    const startLat = startInput.dataset.lat;
    const startLon = startInput.dataset.lon;
    const endLat = endInput.dataset.lat;
    const endLon = endInput.dataset.lon;

    if (!startLat || !endLat) {
        showToast("Please pick start and destination points.", "danger");
        return;
    }

    try {
        const res = await fetch(`/locations/route?start_lat=${startLat}&start_lon=${startLon}&end_lat=${endLat}&end_lon=${endLon}`);
        const data = await res.json();

        if (routePolyline) map.removeLayer(routePolyline);

        const latlngs = data.coordinates.map(c => [c[1], c[0]]);
        routePolyline = L.polyline(latlngs, {
            color: 'var(--accent-secondary)',
            weight: 4,
            opacity: 0.8,
            dashArray: '2, 6'
        }).addTo(map);

        map.fitBounds(routePolyline.getBounds(), { padding: [50, 50] });

        document.getElementById('route-distance').textContent = `${data.distance_km} km`;
        document.getElementById('route-duration').textContent = `${data.duration_mins} mins`;
        document.getElementById('route-engine').textContent = data.source;
        document.getElementById('route-info-panel').style.display = "block";

        showToast("Route calculation completed.", "success");
    } catch (e) {
        showToast("Failed to compute route.", "danger");
    }
}

function clearRoute() {
    if (routePolyline) {
        map.removeLayer(routePolyline);
        routePolyline = null;
    }
    if (routeStartMarker) {
        map.removeLayer(routeStartMarker);
        routeStartMarker = null;
    }
    if (routeEndMarker) {
        map.removeLayer(routeEndMarker);
        routeEndMarker = null;
    }

    document.getElementById('route-start').value = "";
    document.getElementById('route-start').removeAttribute('data-lat');
    document.getElementById('route-end').value = "";
    document.getElementById('route-end').removeAttribute('data-lat');
    document.getElementById('route-info-panel').style.display = "none";
}


// 5. Search History Logger
async function loadSearchHistory() {
    try {
        const res = await fetch("/tracking/history?limit=10");
        const logs = await res.json();
        
        const historyDiv = document.getElementById("search-history-list");
        historyDiv.innerHTML = "";

        // Filter out automatic updates to show only search logs
        const searchLogs = logs.filter(l => l.address !== "Live Tracking Update");

        if (searchLogs.length === 0) {
            historyDiv.innerHTML = '<span style="font-size:0.75rem; color:var(--text-muted); padding: 4px;">No history logged.</span>';
            return;
        }

        searchLogs.slice(0, 5).forEach(log => {
            const row = document.createElement("div");
            row.style.cssText = "padding:8px; font-size:0.75rem; border-radius:6px; background:rgba(255,255,255,0.01); border:1px solid var(--border-glass); cursor:pointer; display:flex; flex-direction:column;";
            const label = log.address || `${log.latitude.toFixed(4)}, ${log.longitude.toFixed(4)}`;
            row.innerHTML = `
                <span style="font-weight:600; text-overflow:ellipsis; overflow:hidden; white-space:nowrap;">${label}</span>
                <span style="color:var(--text-muted); font-size:0.65rem; margin-top:2px;">${new Date(log.timestamp).toLocaleTimeString()}</span>
            `;
            row.addEventListener("click", () => {
                document.getElementById("search-input").value = label;
                selectSearchResult({
                    name: label,
                    latitude: log.latitude,
                    longitude: log.longitude
                });
            });
            historyDiv.appendChild(row);
        });
    } catch (e) {
        console.error("Failed to load search history logs:", e);
    }
}


// 6. WebSockets Telemetry Broadcasts
function connectWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/location`;

    console.log("Connecting WS to URL: " + wsUrl);
    socket = new WebSocket(wsUrl);

    socket.onopen = () => {
        console.log("Telemetry WebSocket connected.");
        document.getElementById('tracking-status').innerHTML = '<span class="status-dot"></span> Online (Idle)';
        
        // Fetch active track points
        fetchActiveTrackers();
    };

    socket.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            if (data.type === 'location_update') {
                updateTrackerMarker(data);
            }
        } catch (e) {
            console.error("Error parsing WS updates:", e);
        }
    };

    socket.onclose = () => {
        console.log("WebSocket disconnected.");
        document.getElementById('tracking-status').textContent = 'Offline (Disconnected)';
        stopTracking();
        document.getElementById('tracking-switch').checked = false;
        
        // Try reconnecting in 5 seconds
        setTimeout(() => connectWebSocket(), 5000);
    };
}

async function fetchActiveTrackers() {
    try {
        const res = await fetch("/tracking/active");
        if (res.ok) {
            const users = await res.json();
            users.forEach(updateTrackerMarker);
        }
    } catch (e) {
        console.error("Error fetching active telemetry:", e);
    }
}

function updateTrackerMarker(data) {
    const { user_id, full_name, latitude, longitude } = data;

    // 1. Move Marker
    if (activeUserMarkers[user_id]) {
        activeUserMarkers[user_id].setLatLng([latitude, longitude]);
    } else {
        const marker = L.marker([latitude, longitude], { icon: getUserIcon() }).addTo(map);
        marker.bindPopup(`<b>${full_name}</b><br><span style="font-size:0.75rem; color:var(--accent-secondary);"><i class="fa-solid fa-satellite-dish"></i> Telemetry Live</span>`);
        activeUserMarkers[user_id] = marker;
    }

    // 2. Draw movement breadcrumb trail
    if (!activeUserTrails[user_id]) {
        activeUserTrails[user_id] = L.polyline([], { color: '#06b6d4', weight: 2, opacity: 0.4 }).addTo(map);
    }
    activeUserTrails[user_id].addLatLng([latitude, longitude]);

    // 3. Update Sidebar List
    const usersList = document.getElementById("tracking-users-list");
    let card = document.getElementById(`user-card-${user_id}`);
    if (!card) {
        card = document.createElement("div");
        card.className = "tracking-user-card";
        card.id = `user-card-${user_id}`;
        usersList.appendChild(card);
    }

    card.innerHTML = `
        <div class="tracking-user-avatar">${full_name.charAt(0).toUpperCase()}</div>
        <div class="tracking-user-info">
            <div class="tracking-user-name">${full_name}</div>
            <div class="tracking-user-status">
                <span class="status-dot"></span> Online
                <span style="font-size:0.65rem; color:var(--text-muted); margin-left:8px;">${latitude.toFixed(4)}, ${longitude.toFixed(4)}</span>
            </div>
        </div>
    `;

    card.onclick = () => {
        map.setView([latitude, longitude], 15);
        activeUserMarkers[user_id].openPopup();
    };
}

function startTracking() {
    if (socket.readyState !== WebSocket.OPEN) {
        showToast("WebSocket disconnected. Reconnecting...", "danger");
        return;
    }

    if (!navigator.geolocation) {
        showToast("Geolocation is not supported by your browser.", "danger");
        return;
    }

    document.getElementById('tracking-status').innerHTML = '<span class="status-dot"></span> Online (Broadcasting)';
    showToast("Broadcasting live telemetry.", "success");

    // Watch position
    watchId = navigator.geolocation.watchPosition(
        (pos) => {
            const payload = {
                latitude: pos.coords.latitude,
                longitude: pos.coords.longitude
            };
            if (socket.readyState === WebSocket.OPEN) {
                socket.send(JSON.stringify(payload));
            }
        },
        (err) => {
            console.warn("GPS access blocked/unavailable. Simulating movements.");
            startSimulatedTracking();
        },
        { enableHighAccuracy: true, timeout: 5000 }
    );
}

function startSimulatedTracking() {
    // Simulated coordinate drift starting at default coordinates
    let lat = 40.7128 + (Math.random() - 0.5) * 0.005;
    let lon = -74.0060 + (Math.random() - 0.5) * 0.005;
    
    mockInterval = setInterval(() => {
        lat += (Math.random() - 0.5) * 0.0004;
        lon += (Math.random() - 0.5) * 0.0004;
        const payload = { latitude: lat, longitude: lon };
        if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify(payload));
        }
    }, 4000);
}

function stopTracking() {
    if (watchId !== null) {
        navigator.geolocation.clearWatch(watchId);
        watchId = null;
    }
    if (mockInterval !== null) {
        clearInterval(mockInterval);
        mockInterval = null;
    }
    if (socket && socket.readyState === WebSocket.OPEN) {
        document.getElementById('tracking-status').innerHTML = '<span class="status-dot"></span> Online (Idle)';
    } else {
        document.getElementById('tracking-status').textContent = 'Offline (Disconnected)';
    }
}


// 7. Session operations
async function logout() {
    try {
        await fetch('/logout', { method: 'POST' });
        showToast("Session disconnected.", "success");
        setTimeout(() => window.location.reload(), 1000);
    } catch (e) {
        window.location.reload();
    }
}

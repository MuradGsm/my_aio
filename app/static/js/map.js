/* Карта (Leaflet): выбор точки в форме и показ на странице объявления. Адрес тайлов приходит с сервера. */
(() => {
'use strict';
const { state: S } = App;
const BAKU = [40.3953, 49.8822];
let current = null; // панель перерисовывается целиком, старую карту убираем

/* point: {lat, lon} или null. onPick задан: карту можно нажимать, чтобы поставить точку */
App.mountMap = (el, point, onPick) => {
  if (current) { current.remove(); current = null; }
  const cfg = S.places.map;
  if (!el || !cfg || !window.L) return;
  const map = L.map(el, { scrollWheelZoom: false }).setView(point ? [point.lat, point.lon] : BAKU, point ? 15 : 11);
  L.tileLayer(cfg.url, { attribution: cfg.attribution, maxZoom: 19 }).addTo(map);
  const style = { radius: 9, weight: 3, color: '#fff', fillColor: '#d9480f', fillOpacity: 1 };
  let marker = point ? L.circleMarker([point.lat, point.lon], style).addTo(map) : null;
  if (onPick) map.on('click', (e) => {
    const lat = +e.latlng.lat.toFixed(6), lon = +e.latlng.wrap().lng.toFixed(6);
    if (marker) marker.setLatLng([lat, lon]); else marker = L.circleMarker([lat, lon], style).addTo(map);
    onPick(lat, lon);
  });
  current = map;
};
})();

/* Карта (Leaflet): точка в форме и на странице объявления, карта результатов поиска. Адрес тайлов приходит с сервера. */
(() => {
'use strict';
const { state: S } = App;
const BAKU = [40.3953, 49.8822];
const STYLE = { radius: 9, weight: 3, color: '#fff', fillColor: '#d9480f', fillOpacity: 1 };
// без анимации масштаба: панель перерисовывается целиком, и Leaflet падал, убирая карту посреди анимации
const OPTIONS = { scrollWheelZoom: false, zoomAnimation: false };
let current = null; // панель перерисовывается целиком, старую карту убираем

/* point: {lat, lon} или null. onPick задан: карту можно нажимать, чтобы поставить точку */
App.mountResults = (el, points, bbox) => {
  if (current) { current.remove(); current = null; }
  const cfg = S.places.map;
  if (!el || !cfg || !window.L) return null;
  const map = L.map(el, OPTIONS).setView(BAKU, 11);
  L.tileLayer(cfg.url, { attribution: cfg.attribution, maxZoom: 19 }).addTo(map);
  const groups = new Map(); // объявления одного комплекса стоят в одной точке: один маркер со списком
  for (const p of points) {
    const key = `${p.lat},${p.lon}`;
    (groups.get(key) || groups.set(key, []).get(key)).push(p);
  }
  for (const list of groups.values()) {
    const box = document.createElement('div');
    box.className = 'map-pop';
    for (const p of list) {
      const b = document.createElement('button'); // только textContent: названия пишут пользователи
      b.type = 'button';
      b.textContent = [App.priceText(p), p.title].filter(Boolean).join(' · ');
      b.onclick = () => App.openDetail(p.id);
      box.append(b);
    }
    const marker = L.circleMarker([list[0].lat, list[0].lon], { ...STYLE, radius: list.length > 1 ? 12 : 9 }).addTo(map).bindPopup(box, { maxHeight: 220 });
    if (list.length > 1) marker.bindTooltip(String(list.length), { permanent: true, direction: 'center', className: 'map-n' });
  }
  if (bbox) { const [s, w, n, e] = bbox.split(',').map(Number); map.fitBounds([[s, w], [n, e]]); }
  else if (points.length) map.fitBounds(points.map((p) => [p.lat, p.lon]), { padding: [24, 24], maxZoom: 15 });
  current = map;
  return map;
};
/* видимая область в виде "юг,запад,север,восток" */
App.mapArea = () => {
  if (!current) return '';
  const b = current.getBounds();
  return [b.getSouth(), b.getWest(), b.getNorth(), b.getEast()].map((x) => x.toFixed(5)).join(',');
};

App.mountMap = (el, point, onPick) => {
  if (current) { current.remove(); current = null; }
  const cfg = S.places.map;
  if (!el || !cfg || !window.L) return;
  const map = L.map(el, OPTIONS).setView(point ? [point.lat, point.lon] : BAKU, point ? 15 : 11);
  L.tileLayer(cfg.url, { attribution: cfg.attribution, maxZoom: 19 }).addTo(map);
  let marker = point ? L.circleMarker([point.lat, point.lon], STYLE).addTo(map) : null;
  if (onPick) map.on('click', (e) => {
    const lat = +e.latlng.lat.toFixed(6), lon = +e.latlng.wrap().lng.toFixed(6);
    if (marker) marker.setLatLng([lat, lon]); else marker = L.circleMarker([lat, lon], STYLE).addTo(map);
    onPick(lat, lon);
  });
  current = map;
};
})();

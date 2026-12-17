/* global L */
const $ = id => document.getElementById(id);
const number = new Intl.NumberFormat('id-ID');
const panelButtons = document.querySelectorAll('.panel-bar button');
const layerInputs = document.querySelectorAll('[data-concession-type]');
let map, selectedLayer;

function openPanel(active) {
  for (const button of panelButtons) {
    button.setAttribute('aria-expanded', String(button === active));
    $(button.getAttribute('aria-controls')).classList.toggle('open', button === active);
  }
  document.querySelector('.panel-body').scrollTop = 0;
}

for (const button of panelButtons) {
  button.addEventListener('click', () => openPanel(button.matches('[aria-expanded="true"]') ? null : button));
}

document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  if (selectedLayer) {
    clearInfo();
    $('map').focus();
    return;
  }
  const active = document.querySelector('.panel-bar [aria-expanded="true"]');
  if (active?.offsetWidth) {
    openPanel(null);
    active.focus();
  }
});

const FixedDotLayer = window.L && L.Layer.extend({
  initialize(points) {
    this.points = points;
  },
  onAdd(mapInstance) {
    this.map = mapInstance;
    this.canvas = L.DomUtil.create('canvas', 'fixed-hotspot-dots leaflet-zoom-hide');
    this.map.getPane('hotspotsPane').appendChild(this.canvas);
    this.map.on('moveend', this.redraw, this);
    this.redraw();
  },
  onRemove(mapInstance) {
    mapInstance.off('moveend', this.redraw, this);
    this.canvas?.remove();
  },
  redraw() {
    const size = this.map.getSize();
    const pixelRatio = window.devicePixelRatio || 1;
    const origin = this.map.containerPointToLayerPoint([0, 0]);
    const canvas = this.canvas;
    canvas.width = Math.round(size.x * pixelRatio);
    canvas.height = Math.round(size.y * pixelRatio);
    canvas.style.width = `${size.x}px`;
    canvas.style.height = `${size.y}px`;
    L.DomUtil.setPosition(canvas, origin);
    const context = canvas.getContext('2d');
    context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
    context.clearRect(0, 0, size.x, size.y);
    context.fillStyle = getComputedStyle(canvas).getPropertyValue('--high').trim();
    context.globalAlpha = 0.82;
    context.beginPath();
    for (const [lon, lat] of this.points) {
      const point = this.map.latLngToLayerPoint([lat, lon]);
      const x = point.x - origin.x;
      const y = point.y - origin.y;
      if (x < -3 || y < -3 || x > size.x + 3 || y > size.y + 3) continue;
      context.moveTo(x + 2.25, y);
      context.arc(x, y, 2.25, 0, Math.PI * 2);
    }
    context.fill();
  }
});

function initMap() {
  map = L.map('map', {zoomControl: false, trackResize: false, zoomSnap: 0.1});
  map.createPane('concessionsPane').style.zIndex = 420;
  map.createPane('hotspotsPane').style.zIndex = 650;
  map.getPane('hotspotsPane').style.pointerEvents = 'none';

  L.control.zoom({position: 'topright', zoomInTitle: 'Perbesar', zoomOutTitle: 'Perkecil'}).addTo(map);
  const reset = L.control({position: 'topright'});
  reset.onAdd = () => {
    const button = $('resetView');
    button.hidden = false;
    button.classList.add('leaflet-bar');
    L.DomEvent.disableClickPropagation(button);
    button.addEventListener('click', fitKalimantan);
    return button;
  };
  reset.addTo(map);

  // Frame all four concession types and the hotspot extent, not the page behind the panels.
  let overview = true;
  function fitKalimantan() {
    const {x, y} = map.getSize();
    // The reference shows 13.25° of longitude, centered north-east of the
    // hotspots. Preserve that center and scale on phones of different widths.
    if (x <= 900 && y >= .9 * x) {
      const zoom = Math.log2(360 * x / (256 * 13.25));
      map.setView([1.48, 114.68], zoom, {animate: false});
      overview = true;
      return;
    }
    const controls = $('resetView').parentElement;
    const bounds = L.latLngBounds([[-4.25, 108.55], [4.45, 119.30]]);
    const right = y > x + controls.offsetHeight ? 12 : controls.offsetWidth + 22;
    // Keep northern Borneo visible above the data, as in the reference. Only use
    // spare height so opening a panel never pushes the southern tip out of frame.
    const bottom = y < 400 ? 24 : 14;
    const zoom = map.getBoundsZoom(bounds, false, [12 + right, 14 + bottom]);
    const regionHeight = map.project(bounds.getSouthWest(), zoom).y - map.project(bounds.getNorthEast(), zoom).y;
    const top = Math.max(14, Math.min(y / 4, y - regionHeight - bottom - 1));
    map.fitBounds(bounds, {
      paddingTopLeft: [12, top], paddingBottomRight: [right, bottom], animate: false
    });
    overview = true;
  }
  fitKalimantan();
  map.on('movestart', () => {
    overview = false;
    clearInfo();
  });
  // Opening a disclosure changes the map cell without a window resize. Keep manual views intact.
  new ResizeObserver(() => {
    map.invalidateSize({animate: false});
    if (overview) fitKalimantan();
  }).observe($('map'));

  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 18,
    updateWhenIdle: true,
    keepBuffer: 1,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
  }).addTo(map);
  map.on('click', clearInfo);
  $('dismissInfo').addEventListener('click', clearInfo);
}

function updateStats(summary) {
  $('totalHigh').textContent = number.format(summary.totalHigh);
  $('insideConcession').textContent = number.format(summary.insideConcession);
  $('concessionPercent').textContent = `${summary.insideConcessionPct.toLocaleString('id-ID', {maximumFractionDigits: 1})}%`;
}

function clearInfo() {
  if (!selectedLayer) return;
  selectedLayer.setStyle({weight: 1, fillOpacity: .20});
  selectedLayer = null;
  $('featureInfo').hidden = true;
}

function bindConcession(feature, input) {
  const label = input.closest('label');
  const color = getComputedStyle(label.querySelector('.swatch')).getPropertyValue('--layer').trim();
  const layer = L.geoJSON(feature, {
    pane: 'concessionsPane',
    bubblingMouseEvents: false,
    style: {color, weight: 1, fillColor: color, fillOpacity: .20}
  });

  // Keep details inside the map, clear of the zoom buttons even on an edge tap.
  function showInfo(pinned) {
    clearInfo();
    selectedLayer = layer;
    layer.setStyle({weight: 2, fillOpacity: .24});
    $('featureName').textContent = 'Konsesi: ' + label.textContent.trim();
    $('dismissInfo').hidden = !pinned;
    $('featureInfo').hidden = false;
  }
  layer.on({
    mouseover: () => {
      if (!selectedLayer && matchMedia('(hover: hover)').matches) showInfo(false);
    },
    mouseout: () => {
      if (selectedLayer === layer && $('dismissInfo').hidden) clearInfo();
    },
    click: () => showInfo(true)
  });
  function sync() {
    if (input.checked) layer.addTo(map);
    else {
      if (selectedLayer === layer) clearInfo();
      layer.remove();
    }
  }
  input.addEventListener('change', sync);
  sync();
}

async function loadConcessions() {
  $('retryLayers').hidden = true;
  $('layerStatus').textContent = 'Memuat lapisan konsesi…';
  try {
    const response = await fetch('data/mobile/concessions-lite.geojson', {cache: 'force-cache'});
    if (!response.ok) throw new Error('HTTP ' + response.status);
    const {features} = await response.json();
    const inputs = new Map(Array.from(layerInputs, input => [input.dataset.concessionType, input]));
    const types = new Set(features.map(feature => feature.properties.concession_type));
    if (![...inputs.keys()].every(type => types.has(type))) throw new Error('Data konsesi tidak lengkap');
    // Draw in the original dataset order so overlapping concessions retain their stacking order.
    for (const feature of features) {
      const input = inputs.get(feature.properties.concession_type);
      if (input) bindConcession(feature, input);
    }
    $('concessionTypeControls').disabled = false;
    $('layerStatus').hidden = true;
  } catch (error) {
    console.error(error);
    $('layerStatus').textContent = 'Lapisan konsesi gagal dimuat.';
    $('retryLayers').hidden = false;
  }
}

async function boot() {
  try {
    const [summaryResponse, hotspotResponse] = await Promise.all([
      fetch('data/mobile/high-summary.json', {cache: 'force-cache'}),
      fetch('data/mobile/hotspots-high-2026-08-01_2026-08-28.json', {cache: 'force-cache'})
    ]);
    if (!summaryResponse.ok || !hotspotResponse.ok) throw new Error('Data titik panas tidak tersedia');
    const [summary, hotspots] = await Promise.all([summaryResponse.json(), hotspotResponse.json()]);
    if (hotspots.points.length !== summary.totalHigh) throw new Error('Jumlah titik tidak konsisten');
    initMap();
    updateStats(summary);
    const highLayer = new FixedDotLayer(hotspots.points);
    const toggle = $('hotspotToggle');
    if (toggle.checked) highLayer.addTo(map);
    toggle.addEventListener('change', () => toggle.checked ? highLayer.addTo(map) : highLayer.remove());
    toggle.disabled = false;
    $('loading').hidden = true;
    await loadConcessions();
  } catch (error) {
    console.error(error);
    $('mapStatus').textContent = 'Peta gagal dimuat. Periksa koneksi internet Anda.';
    $('layerStatus').hidden = true;
    $('retryMap').hidden = false;
  }
}

$('retryMap').addEventListener('click', () => location.reload());
$('retryLayers').addEventListener('click', loadConcessions);
boot();

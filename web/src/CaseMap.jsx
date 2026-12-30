import L from "leaflet";
import { useEffect } from "react";
import { Circle, MapContainer, Marker, TileLayer, useMap, useMapEvents } from "react-leaflet";

// Shape as well as colour, so the map works for colour-blind people too.
function icon({ outcome, close }, selected) {
  return L.divIcon({
    className: `pin ${outcome}${close ? "" : " faint"}${selected ? " selected" : ""}`,
    html: { refused: "×", split: "÷" }[outcome] ?? "",
    iconSize: selected ? [26, 26] : [16, 16],
  });
}

// Keep the whole search circle in view whenever the search changes.
function FitToSearch({ lat, lng, km }) {
  const map = useMap();
  useEffect(() => {
    map.fitBounds(L.latLng(lat, lng).toBounds(km * 2000), { animate: false });
  }, [map, lat, lng, km]);
  return null;
}

function PanToSelected({ item }) {
  const map = useMap();
  useEffect(() => {
    if (item) map.panInside([item.lat, item.lng], { padding: [60, 60] });
  }, [map, item]);
  return null;
}

function MoveOnClick({ onMove }) {
  useMapEvents({ click: (event) => onMove(event.latlng) });
  return null;
}

export default function CaseMap({ query, cases, selected, onSelect, onMove }) {
  const { lat, lng, km } = query;

  return (
    <section className="map" aria-label="Map of similar cases">
      <MapContainer center={[lat, lng]} zoom={13}>
        <TileLayer
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          maxZoom={19}
        />
        <FitToSearch lat={lat} lng={lng} km={km} />
        <PanToSelected item={cases.find((c) => c.id === selected)} />
        <MoveOnClick onMove={onMove} />
        <Circle
          center={[lat, lng]}
          radius={km * 1000}
          interactive={false}
          pathOptions={{ color: "#102a43", weight: 2, fillOpacity: 0.04 }}
        />
        {cases.map((item) => (
          <Marker
            key={item.id}
            position={[item.lat, item.lng]}
            icon={icon(item, item.id === selected)}
            // Refusals are rarer, so keep them on top of the grants.
            zIndexOffset={
              item.id === selected ? 2000 : item.outcome === "granted" ? 0 : 1000
            }
            title={`${item.outcome}: ${item.address ?? item.app_number}`}
            eventHandlers={{ click: () => onSelect(item.id) }}
          />
        ))}
      </MapContainer>
      <p className="map-key">
        <span className="pin granted" /> Granted
        <span className="pin refused">×</span> Refused
        <span className="pin split">÷</span> Split
        <span className="map-tip">Click the map to search from there</span>
      </p>
    </section>
  );
}

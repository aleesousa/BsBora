// web/dist/geolocation.mjs

// 1. Coordenadas aproximadas do centro de cada RA (preencha as que faltarem)
export const REGION_CENTROIDS = {
  'Plano Piloto': [-15.793889, -47.882778],
  'Taguatinga': [-15.833611, -48.056667],
  'Ceilândia': [-15.819444, -48.108333],
  'Águas Claras': [-15.840278, -48.026389],
  'Gama': [-16.016667, -48.066667],
  // Adicione aqui as outras 32 RAs que estão no seu model.mjs
};

// 2. Fórmula de Haversine (calcula distância em km entre dois pontos)
export function distanceKm(lat1, lon1, lat2, lon2) {
  const R = 6371; // Raio da Terra em km
  const dLat = (lat2 - lat1) * Math.PI / 180;
  const dLon = (lon2 - lon1) * Math.PI / 180;
  const a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
            Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
            Math.sin(dLon / 2) * Math.sin(dLon / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return R * c;
}

// 3. Encontra a RA mais próxima (raio máximo de 40km)
export function nearestRegion(lat, lng, maxKm = 40) {
  let closest = null;
  let minDistance = Infinity;

  for (const [region, coords] of Object.entries(REGION_CENTROIDS)) {
    const dist = distanceKm(lat, lng, coords[0], coords[1]);
    if (dist < minDistance) {
      minDistance = dist;
      closest = region;
    }
  }

  if (minDistance > maxKm) return null; // Fora do DF
  return { region: closest, km: minDistance };
}

// 4. Verifica se o navegador suporta e se está em localhost/HTTPS
export function canUseGeolocation() {
  return 'geolocation' in navigator && window.isSecureContext;
}

// 5. Pede a localização ao navegador
export function requestCoordinates({ timeout = 10000, enableHighAccuracy = true, maximumAge = 0 } = {}) {
  return new Promise((resolve, reject) => {
    if (!canUseGeolocation()) {
      return reject('unavailable');
    }

    navigator.geolocation.getCurrentPosition(
      ({ coords: { latitude, longitude } }) => resolve([latitude, longitude]),
      (error) => {
        if (error.code === 1) reject('denied');
        else if (error.code === 3) reject('timeout');
        else reject('unavailable');
      },
      { enableHighAccuracy, timeout, maximumAge }
    );
  });
}

export async function requestRegion({ timeout = 10000 } = {}) {
  const coordinates = await requestCoordinates({ timeout, enableHighAccuracy: false, maximumAge: 300000 });
  const result = nearestRegion(...coordinates);
  if (!result) throw 'outside';
  return result.region;
}

// 6. Mensagens de erro amigáveis
export function geolocationMessage(code) {
  const messages = {
    denied: "Permissão negada. Escolha a região manualmente ou libere a localização nas configurações do navegador.",
    outside: "Você parece estar fora do DF; escolha a região de partida manualmente.",
    timeout: "Tempo esgotado. Escolha a região manualmente.",
    unavailable: "Localização indisponível. Escolha a região manualmente."
  };
  return messages[code] || messages.unavailable;
}

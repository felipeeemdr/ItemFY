(() => {
  const center = [-8.0476, -34.8770];
  const pickerMaps = [];

  const setStatus = (picker, message, valid = false) => {
    const status = picker.querySelector('[data-map-state]');
    if (status) status.textContent = message;
    picker.classList.toggle('map-is-confirmed', valid);
  };

  const requestJson = async (url) => {
    const response = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || 'Não foi possível consultar o endereço.');
    return payload;
  };

  document.querySelectorAll('[data-location-picker]').forEach((picker) => {
    const mapElement = picker.querySelector('[data-map]');
    const address = document.getElementById(picker.dataset.addressField);
    const latInput = document.getElementById(picker.dataset.latField);
    const lonInput = document.getElementById(picker.dataset.lonField);
    const searchButton = picker.querySelector('[data-map-search]');
    const resultsBox = picker.querySelector('[data-map-results]');
    if (!mapElement || !address || !latInput || !lonInput || !window.L) return;

    const map = L.map(mapElement, { scrollWheelZoom: false }).setView(center, 13);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>',
    }).addTo(map);
    let marker = null;
    let confirmed = false;

    const selectPoint = async (lat, lon, label = '') => {
      latInput.value = Number(lat).toFixed(7);
      lonInput.value = Number(lon).toFixed(7);
      confirmed = true;
      if (marker) marker.setLatLng([lat, lon]);
      else marker = L.marker([lat, lon]).addTo(map);
      map.setView([lat, lon], 16);
      if (label) address.value = label;
      setStatus(picker, 'Ponto confirmado no mapa.', true);
      const params = new URLSearchParams({ lat: String(lat), lon: String(lon) });
      try {
        const reverse = await requestJson(`/api/reverse-geocode?${params}`);
        if (reverse.display_name) address.value = reverse.display_name;
      } catch (_) {
        // O ponto continua confirmado; o endereço pode ser ajustado manualmente.
      }
      picker.dispatchEvent(new CustomEvent('location-confirmed', { bubbles: true }));
    };

    map.on('click', (event) => selectPoint(event.latlng.lat, event.latlng.lng));
    searchButton?.addEventListener('click', async () => {
      const query = address.value.trim();
      if (query.length < 5) {
        setStatus(picker, 'Digite um endereço mais completo.', false);
        return;
      }
      searchButton.disabled = true;
      const original = searchButton.innerHTML;
      searchButton.innerHTML = '<i data-lucide="loader-circle"></i>';
      try {
        const payload = await requestJson(`/api/geocode?q=${encodeURIComponent(query)}`);
        resultsBox.replaceChildren();
        if (!payload.results?.length) {
          resultsBox.textContent = 'Endereço não encontrado. Marque o ponto diretamente no mapa.';
          resultsBox.hidden = false;
          return;
        }
        payload.results.forEach((result) => {
          const button = document.createElement('button');
          button.type = 'button';
          button.className = 'map-result-option';
          button.textContent = result.display_name;
          button.addEventListener('click', () => {
            resultsBox.hidden = true;
            selectPoint(result.lat, result.lon, result.display_name);
          });
          resultsBox.append(button);
        });
        resultsBox.hidden = false;
        if (payload.results.length === 1) {
          const result = payload.results[0];
          resultsBox.hidden = true;
          selectPoint(result.lat, result.lon, result.display_name);
        }
      } catch (error) {
        setStatus(picker, error.message || 'Falha na busca.', false);
      } finally {
        searchButton.disabled = false;
        searchButton.innerHTML = original;
        if (window.lucide) window.lucide.createIcons();
      }
    });

    address.addEventListener('input', () => {
      if (confirmed) {
        confirmed = false;
        latInput.value = '';
        lonInput.value = '';
        setStatus(picker, 'Confirme o endereço novamente no mapa.', false);
      }
    });
    pickerMaps.push(map);
  });

  document.querySelectorAll('input[name="modo"]').forEach((radio) => {
    radio.addEventListener('change', () => {
      const selected = document.querySelector('input[name="modo"]:checked')?.value;
      document.querySelectorAll('[data-method-panel]').forEach((panel) => {
        panel.hidden = panel.dataset.methodPanel !== selected;
      });
      window.setTimeout(() => pickerMaps.forEach((map) => map.invalidateSize()), 80);
    });
  });
})();
